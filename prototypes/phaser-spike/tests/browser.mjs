import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { mkdir, mkdtemp } from 'node:fs/promises';
import { resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from '../client/node_modules/playwright/index.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const python = process.env.SPIKE_PYTHON ?? resolve(root, '.venv/bin/python');
const apiOrigin = 'http://127.0.0.1:18009';
const webOrigin = 'http://127.0.0.1:14173';
const work = resolve(root, '.work');
await mkdir(work, { recursive: true });
const folder = await mkdtemp(resolve(work, 'browser-'));
const database = resolve(folder, 'world.sqlite3');

async function stop(process) {
  if (!process || process.exitCode !== null || process.signalCode !== null) return;
  await new Promise((done) => {
    process.once('exit', done);
    process.kill('SIGTERM');
  });
}

function start(command, args, cwd, extraEnv) {
  const child = spawn(command, args, { cwd, env: { ...process.env, ...extraEnv }, stdio: 'inherit' });
  child.on('error', (error) => console.error(error));
  return child;
}

async function ready(url, child) {
  const deadline = Date.now() + 10_000;
  do {
    if (!child.pid || child.exitCode !== null) throw new Error(`Service exited before readiness: ${url}`);
    const status = await fetch(url).catch(() => undefined);
    if (status?.ok) return;
    await delay(100);
  } while (Date.now() < deadline);
  throw new Error(`Service not ready: ${url}`);
}

async function getWorld() {
  const response = await fetch(apiOrigin + '/api/v1/world');
  assert.equal(response.status, 200);
  return response.json();
}

async function cognition(kind, id) {
  const response = await fetch(apiOrigin + '/api/v1/cognition', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ event_id: id, kind }),
  });
  assert.equal(response.status, 200);
  return response.json();
}

function startApi(interval) {
  return start(python, ['-m', 'uvicorn', 'server.main:app', '--port', '18009', '--no-access-log'],
    root, { SPIKE_DB: database, SPIKE_TICK_SECONDS: String(interval) });
}

let api;
let web;
let browser;
try {
  api = startApi(0);
  await ready(apiOrigin + '/api/v1/world', api);
  web = start(process.execPath, ['node_modules/vite/bin/vite.js', 'preview', '--host', '127.0.0.1',
    '--port', '14173', '--strictPort'], resolve(root, 'client'), { SPIKE_API_TARGET: apiOrigin });
  await ready(webOrigin, web);
  browser = await chromium.launch({ executablePath: process.env.SPIKE_CHROMIUM || undefined });
  console.log(`Browser version: ${browser.version()}`);
  const page = await browser.newPage({ viewport: { width: 1000, height: 800 } });
  page.on('pageerror', (error) => console.error(error));
  await page.goto(webOrigin);
  const canvas = page.locator('canvas');
  const at = (text) => page.waitForFunction((expected) =>
    document.querySelector('#position')?.textContent === expected, text);
  const text = (selector, expected) => page.waitForFunction(([selector, expected]) =>
    document.querySelector(selector)?.textContent === expected, [selector, expected]);
  const click = async (x, y) => {
    await canvas.click({ position: { x: 360 + (x - y) * 32, y: 54 + (x + y) * 16 } });
  };
  const walk = async (x, y) => {
    await click(x, y);
    await at(`study (${x}, ${y})`);
  };
  const pixel = (x, y) => canvas.evaluate((element, [sx, sy]) =>
    Array.from(element.getContext('2d').getImageData(sx, sy, 1, 1).data), [x, y]);

  await at('study (2, 2)');
  assert.equal(await page.locator('#game').getAttribute('data-map'), 'json');
  await walk(2, 3);
  await walk(3, 3);
  await walk(4, 3);
  await page.waitForFunction(() => {
    const color = document.querySelector('canvas').getContext('2d').getImageData(392, 156, 1, 1).data;
    return color[0] === 140;
  });
  assert.deepEqual(await pixel(382, 150), [140, 99, 62, 255]);
  await click(4, 4);
  await text('#message', 'Error: Blocked or non-adjacent tile');
  await at('study (4, 3)');
  await walk(3, 3);
  await walk(3, 4);
  await walk(3, 5);
  await walk(4, 5);
  await page.waitForFunction(() => {
    const color = document.querySelector('canvas').getContext('2d').getImageData(338, 174, 1, 1).data;
    return color[0] === 247;
  });
  assert.deepEqual(await pixel(338, 174), [247, 207, 101, 255]);
  await walk(3, 5);
  await walk(3, 4);
  await walk(3, 3);
  await page.selectOption('#format', 'tiled');
  await page.waitForFunction(() => document.querySelector('#game').dataset.map === 'tiled');
  assert.equal(await page.locator('#game').getAttribute('data-orientation'), '1');
  assert.deepEqual(await pixel(360, 54), [95, 110, 125, 255]);
  await walk(4, 3);
  await click(4, 4);
  await text('#message', 'Error: Blocked or non-adjacent tile');
  await walk(3, 3);
  await click(3, 2);
  await at('hall (2, 2)');
  await click(1, 2);
  await at('study (2, 2)');
  console.log('PASS: JSON/Tiled maps, pointer movement, wall rejection, two occlusion pixels, round-trip portals');

  await cognition('BROWSE', 'spike-browse');
  await text('#book', 'Synthetic field notes (unread)');
  await cognition('APPRAISE', 'spike-appraise');
  await text('#activity', 'Zero: reading');
  await text('#book', 'Synthetic field notes (read)');
  await cognition('CONSOLIDATE', 'spike-sleep');
  await text('#activity', 'Zero: sleeping');
  await click(3, 2);
  await at('hall (2, 2)');
  const previous = await getWorld();
  await browser.close();
  await stop(api);
  api = startApi(0);
  await ready(apiOrigin + '/api/v1/world', api);
  assert.deepEqual(await getWorld(), previous);
  assert.deepEqual(await cognition('BROWSE', 'spike-browse'), { applied: false, world: previous });
  console.log(`PASS: cognition UI, persisted restart and event deduplication (revision ${previous.revision})`);

  await stop(api);
  api = startApi(0.25);
  await ready(apiOrigin + '/api/v1/world', api);
  browser = await chromium.launch({ executablePath: process.env.SPIKE_CHROMIUM || undefined });
  const touch = await browser.newPage({ viewport: { width: 1000, height: 800 }, hasTouch: true });
  await touch.goto(webOrigin);
  await touch.waitForFunction(() => document.querySelector('#position')?.textContent === 'hall (2, 2)');
  await touch.locator('canvas').tap({ position: { x: 328, y: 102 } });
  await touch.waitForFunction(() => document.querySelector('#position')?.textContent === 'study (2, 2)');
  const beforeClose = await getWorld();
  await browser.close();

  const deadline = Date.now() + 5000;
  let current = await getWorld();
  while (current.tick < beforeClose.tick + 3 && Date.now() < deadline) {
    await delay(75);
    current = await getWorld();
  }
  assert.ok(current.tick >= beforeClose.tick + 3);
  assert.equal(current.revision - beforeClose.revision, current.tick - beforeClose.tick);
  assert.notEqual(current.book.event_id, beforeClose.book?.event_id);
  console.log(`PASS: touch portal, then browser closed; same server advanced from tick ${beforeClose.tick} to ${current.tick}, revision ${current.revision}`);
} finally {
  await browser?.close();
  await Promise.all([stop(web), stop(api)]);
}
