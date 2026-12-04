import Phaser from 'phaser';
import map from '../assets/world.json';
import diamondUrl from '../assets/diamond.png?url';
import tiledUrl from '../assets/study.tiled.json?url';

type Room = keyof typeof map.scenes;
type World = {
  scene: Room;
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
const position = document.querySelector('#position')!;
const activity = document.querySelector('#activity')!;
const book = document.querySelector('#book')!;

let world: World | undefined;
let game: Phaser.Game;
let moving = false;

function project(x: number, y: number) {
  return [originX + (x - y) * halfWidth, originY + (x + y) * halfHeight] as const;
}

function tileAt(screenX: number, screenY: number) {
  const horizontal = (screenX - originX) / halfWidth;
  const vertical = (screenY - originY) / halfHeight;
  return { x: Math.round((vertical + horizontal) / 2), y: Math.round((vertical - horizontal) / 2) };
}

async function request(path: string, init?: RequestInit): Promise<World> {
  const response = await fetch('/api/v1/' + path, init);
  if (!response.ok) throw new Error((await response.json()).detail ?? response.statusText);
  return response.json();
}

function show(next: World) {
  if (world && next.revision < world.revision) return;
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

async function move(scene: Room, x: number, y: number) {
  if (moving) return;
  moving = true;
  try {
    show(await request('move', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scene, x, y }),
    }));
    message.textContent = '';
  } catch (error) {
    message.textContent = String(error);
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
    const refresh = async () => {
      try {
        show(await request('world'));
        if (message.textContent === 'World API unavailable. Retrying…') message.textContent = '';
      } catch {
        message.textContent = 'World API unavailable. Retrying…';
      }
    };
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
