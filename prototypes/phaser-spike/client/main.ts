import Phaser from 'phaser';
import map from '../assets/world.json';
import diamondUrl from '../assets/diamond.png?url';
import tiledUrl from '../assets/study.tiled.json?url';

type Room = keyof typeof map.scenes;
type World = {
  scene: Room;
  generation: string;
  position: [number, number];
  revision: number;
  activity: string;
  book: { title: string; assessment: string } | null;
};

const width = 720;
const height = 385;
const originX = width / 2;
const originY = 54;
const halfWidth = map.tileWidth / 2;
const halfHeight = map.tileHeight / 2;
const format = document.querySelector<HTMLSelectElement>('#format')!;
const message = document.querySelector('#message')!;
const connection = document.querySelector('#connection')!;
const position = document.querySelector('#position')!;
const activity = document.querySelector('#activity')!;
const book = document.querySelector('#book')!;

let world: World | undefined;
let game: Phaser.Game;
let moving = false;
let refreshing = false;
let synchronized = false;
let movementSequence = 0;
const retiredGenerations = new Set<string>();

function project(x: number, y: number) {
  return [originX + (x - y) * halfWidth, originY + (x + y) * halfHeight] as const;
}

function tileAt(screenX: number, screenY: number) {
  const horizontal = (screenX - originX) / halfWidth;
  const vertical = (screenY - originY) / halfHeight;
  return { x: Math.round((vertical + horizontal) / 2), y: Math.round((vertical - horizontal) / 2) };
}

class ActionRejected extends Error {}

function isWorld(value: unknown): value is World {
  if (!value || typeof value !== 'object') return false;
  const snapshot = value as Partial<World>;
  const coordinates = snapshot.position;
  return typeof snapshot.generation === 'string' && /^[a-f0-9]{32}$/.test(snapshot.generation)
    && (snapshot.scene === 'study' || snapshot.scene === 'hall')
    && typeof snapshot.revision === 'number' && Number.isSafeInteger(snapshot.revision) && snapshot.revision >= 0
    && Array.isArray(coordinates) && coordinates.length === 2 && coordinates.every(Number.isInteger)
    && coordinates[0] >= 0 && coordinates[0] < map.width && coordinates[1] >= 0 && coordinates[1] < map.height
    && typeof snapshot.activity === 'string'
    && (snapshot.book === null || (typeof snapshot.book?.title === 'string'
      && typeof snapshot.book.assessment === 'string'));
}

async function request(path: string, init?: RequestInit): Promise<World> {
  const response = await fetch('/api/v1/' + path, { ...init, cache: 'no-store', signal: AbortSignal.timeout(4000) });
  if (!response.ok) {
    if (path === 'move' && response.status === 409) {
      const { detail } = await response.json();
      if (detail === 'Blocked or non-adjacent tile') throw new ActionRejected(detail);
    }
    throw new Error(`World request failed (${response.status})`);
  }
  const snapshot: unknown = await response.json();
  if (!isWorld(snapshot)) throw new Error('Invalid world snapshot');
  return snapshot;
}

function applySnapshot(next: World, fullSync: boolean): boolean {
  if (world) {
    if (next.generation !== world.generation) {
      if (!fullSync || retiredGenerations.has(next.generation)) return false;
      retiredGenerations.add(world.generation);
    } else {
      if (next.revision < world.revision) return false;
      if (next.revision === world.revision) return true;
    }
  } else if (!fullSync) {
    return false;
  }

  show(next);
  return true;
}

function awaitingSync() {
  synchronized = false;
  connection.textContent = 'World state not synchronized. Retrying…';
}

async function refresh() {
  if (refreshing || moving) return;
  refreshing = true;
  const sequence = movementSequence;
  try {
    const next = await request('world');
    if (sequence !== movementSequence) return;
    if (!applySnapshot(next, true)) {
      awaitingSync();
      return;
    }
    synchronized = true;
    connection.textContent = '';
  } catch {
    if (sequence === movementSequence) awaitingSync();
  } finally {
    refreshing = false;
  }
}

function show(next: World) {
  const previous = world;
  world = next;
  position.textContent = `${next.scene} (${next.position.join(', ')})`;
  activity.textContent = `Zero: ${next.activity}`;
  book.textContent = next.book ? `${next.book.title} (${next.book.assessment})` : 'Bookshelf empty';
  if (!previous || previous.scene !== next.scene) {
    if (previous) game.scene.stop(previous.scene);
    game.scene.start(next.scene);
  } else {
    (game.scene.getScene(next.scene) as RoomScene).placeActor();
  }
}

function moveRequestId(): string {
  // randomUUID is restricted to secure contexts; getRandomValues also works on local HTTP.
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-');
}

async function move(scene: Room, x: number, y: number) {
  if (moving || !synchronized || !world) return;
  moving = true;
  movementSequence += 1;
  try {
    const next = await request('move', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        scene, x, y, generation: world.generation,
        request_id: moveRequestId(), expected_revision: world.revision,
      }),
    });
    if (!applySnapshot(next, false)) awaitingSync();
    message.textContent = '';
  } catch (error) {
    if (error instanceof ActionRejected) message.textContent = `Error: ${error.message}`;
    else awaitingSync();
  } finally {
    moving = false;
  }
}

class RoomScene extends Phaser.Scene {
  private actor?: Phaser.GameObjects.Rectangle;

  constructor(private room: Room) {
    super(room);
  }

  create() {
    this.actor = undefined;
    const scene = map.scenes[this.room];
    const tiled = this.room === 'study' && format.value === 'tiled'
      ? this.make.tilemap({ key: 'study-tiled' })
      : undefined;
    const tileset = tiled?.addTilesetImage('diamond', 'diamond');
    const floor = tiled?.getLayer('floor');
    const walls = tiled?.getLayer('walls');
    const graphics = this.add.graphics();
    for (let y = 0; y < map.height; y++) {
      for (let x = 0; x < map.width; x++) {
        const [sx, sy] = project(x, y);
        const portal = x === scene.portal[0] && y === scene.portal[1];
        if (floor && tileset && floor.data[y][x].index === tileset.firstgid && !portal) {
          this.add.image(sx, sy, 'diamond').setDepth(-1);
        } else if (!floor || portal) {
          const shade = this.room === 'study' ? 0x465b73 : 0x60546e;
          graphics.fillStyle(portal ? 0x398f60 : shade);
          graphics.lineStyle(1, 0x101923);
          graphics.fillPoints([
            new Phaser.Math.Vector2(sx - halfWidth, sy),
            new Phaser.Math.Vector2(sx, sy - halfHeight),
            new Phaser.Math.Vector2(sx + halfWidth, sy),
            new Phaser.Math.Vector2(sx, sy + halfHeight),
          ], true);
          graphics.strokePoints([
            new Phaser.Math.Vector2(sx - halfWidth, sy),
            new Phaser.Math.Vector2(sx, sy - halfHeight),
            new Phaser.Math.Vector2(sx + halfWidth, sy),
            new Phaser.Math.Vector2(sx, sy + halfHeight),
          ], true);
        }
        const blocked = walls ? walls.data[y][x].index > 0
          : scene.walls.some(([wx, wy]) => wx === x && wy === y);
        if (blocked) {
          this.add.rectangle(sx, sy, 46, 60, 0x8c633e).setOrigin(0.5, 1).setDepth(sy);
        }
      }
    }

    this.actor = this.add.rectangle(0, 0, 22, 36, 0xf7cf65).setOrigin(0.5, 1);
    this.placeActor();
    const onPointer = ({ x, y }: Phaser.Input.Pointer) => {
      const tile = tileAt(x, y);
      void move(this.room, tile.x, tile.y);
    };
    this.input.on('pointerdown', onPointer);
    this.events.once('shutdown', () => this.input.off('pointerdown', onPointer));

    document.querySelector('#game')!.setAttribute('data-map', tiled ? 'tiled' : 'json');
    document.querySelector('#game')!.setAttribute('data-orientation', tiled ? String(tiled.orientation) : 'direct');
  }

  placeActor() {
    if (!world || world.scene !== this.room) return;
    const [sx, sy] = project(...world.position);
    this.actor?.setPosition(sx, sy).setDepth(sy + 0.1);
  }
}

class Boot extends Phaser.Scene {
  preload() {
    this.load.image('diamond', diamondUrl);
    this.load.tilemapTiledJSON('study-tiled', tiledUrl);
  }

  create() {
    format.addEventListener('change', () => {
      if (world?.scene === 'study') game.scene.getScene('study').scene.restart();
    });
    void refresh();
    this.time.addEvent({ delay: 500, loop: true, callback: refresh });
  }
}

game = new Phaser.Game({
  type: Phaser.CANVAS,
  width,
  height,
  parent: 'game',
  backgroundColor: '#182431',
  scene: [Boot, new RoomScene('study'), new RoomScene('hall')],
});
