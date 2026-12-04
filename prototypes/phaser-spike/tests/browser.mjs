import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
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
const backup = resolve(folder, 'backup.sqlite3');

async function stop(process) {
  if (!process?.pid || process.exitCode !== null || process.signalCode !== null) return;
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
    if (status?.ok && child.exitCode === null) return;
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

function startApi(interval, db = database) {
  return start(python, ['-m', 'uvicorn', 'server.main:app', '--port', '18009', '--no-access-log'],
    root, { SPIKE_DB: db, SPIKE_TICK_SECONDS: String(interval) });
}

let api;
let web;
let browser;
const expectedRequestFailures = new WeakSet();
const intentionalClosures = new WeakSet();
const expectedMoveConflicts = new WeakSet();
let rejectBrowserFailure;
const browserFailure = new Promise((_, reject) => { rejectBrowserFailure = reject; });

async function launchBrowser() {
  const instance = await chromium.launch({ executablePath: process.env.SPIKE_CHROMIUM || undefined });
  instance.on('disconnected', () => {
    if (!intentionalClosures.has(instance)) rejectBrowserFailure(new Error('Browser disconnected unexpectedly'));
  });
  return instance;
}

async function closeBrowser() {
  if (!browser) return;
  intentionalClosures.add(browser);
  await browser.close();
}

async function monitoredPage(options) {
  const page = await browser.newPage(options);
  const instance = browser;
  page.setDefaultTimeout(10_000);
  const fail = (message) => {
    if (!intentionalClosures.has(instance)) rejectBrowserFailure(new Error(message));
  };
  const critical = (request) => new URL(request.url()).origin === webOrigin
    && /^\/(?:$|assets\/|api\/v1\/)/.test(new URL(request.url()).pathname);
  page.on('pageerror', (error) => fail(`Page error: ${error.message}`));
  page.on('crash', () => fail('Browser page crashed'));
  page.on('close', () => fail('Browser page closed unexpectedly'));
  page.on('requestfailed', (request) => {
    if (critical(request) && !expectedRequestFailures.has(request)) {
      fail(`Critical request failed: ${request.url()} (${request.failure()?.errorText})`);
    }
  });
  page.on('response', (response) => {
    const path = new URL(response.url()).pathname;
    if (path === '/api/v1/move' && response.status() === 409 && expectedMoveConflicts.has(page)) return;
    if (critical(response.request()) && response.status() >= 400) {
      fail(`Critical response failed: ${response.url()} (${response.status()})`);
    }
  });
  return page;
}

let phase = "startup";

async function run() {
  api = startApi(0);
  await ready(apiOrigin + '/api/v1/world', api);
  execFileSync(python, ['-c', [
    'import sqlite3, sys',
    'with sqlite3.connect(sys.argv[1]) as source, sqlite3.connect(sys.argv[2]) as target:',
    '    source.backup(target)',
  ].join('\n'), database, backup]);
  web = start(process.execPath, ['node_modules/vite/bin/vite.js', 'preview', '--host', '127.0.0.1',
    '--port', '14173', '--strictPort'], resolve(root, 'client'), { SPIKE_API_TARGET: apiOrigin });
  await ready(webOrigin, web);
  browser = await launchBrowser();
  console.log(`Browser version: ${browser.version()}`);
  const page = await monitoredPage({ viewport: { width: 1000, height: 800 } });
  await page.goto(webOrigin);
  if (process.env.SPIKE_INJECT_BROWSER_FAILURE === 'pageerror') {
    await page.evaluate(() => setTimeout(() => { throw new Error('ACCEPTANCE_SYNTHETIC_PAGE_ERROR'); }, 0));
    // The guard must abort; a timeout means the injection was not observed.
    await delay(5000);
    throw new Error('Injected page error did not trigger the browser guard');
  }
  if (process.env.SPIKE_INJECT_BROWSER_FAILURE === 'request') {
    await page.route('**/api/v1/world', (route) => route.abort());
    await delay(5000);
    throw new Error('Injected request failure did not trigger the browser guard');
  }
  if (process.env.SPIKE_INJECT_BROWSER_FAILURE === 'rejection') {
    await page.evaluate(() => { Promise.reject(new Error('ACCEPTANCE_SYNTHETIC_REJECTION')); });
    await delay(5000);
    throw new Error('Injected rejection did not trigger the browser guard');
  }
  if (process.env.SPIKE_INJECT_BROWSER_FAILURE === 'crash') {
    const session = await page.context().newCDPSession(page);
    void session.send('Page.crash').catch(() => {});
    await delay(5000);
    throw new Error('Injected crash did not trigger the browser guard');
  }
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

  phase = 'JSON/Tiled movement and portals';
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
  expectedMoveConflicts.add(page);
  await click(4, 4);
  await text('#message', 'Error: Blocked or non-adjacent tile');
  expectedMoveConflicts.delete(page);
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
  expectedMoveConflicts.add(page);
  await click(4, 4);
  await text('#message', 'Error: Blocked or non-adjacent tile');
  expectedMoveConflicts.delete(page);
  await walk(3, 3);
  await click(3, 2);
  await at('hall (2, 2)');
  await click(1, 2);
  await at('study (2, 2)');
  console.log('PASS: JSON/Tiled maps, pointer movement, wall rejection, two occlusion pixels, round-trip portals');

  phase = 'cognition and persisted restart';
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
  await closeBrowser();
  await stop(api);
  api = startApi(0);
  await ready(apiOrigin + '/api/v1/world', api);
  const restored = await getWorld();
  assert.notEqual(restored.generation, previous.generation);
  assert.deepEqual({ ...restored, generation: previous.generation }, previous);
  assert.deepEqual(await cognition('BROWSE', 'spike-browse'), { applied: false, world: restored });
  console.log(`PASS: cognition UI, persisted restart and event deduplication (revision ${previous.revision})`);

  await stop(api);
  phase = 'touch and closed browser';
  api = startApi(0.25);
  await ready(apiOrigin + '/api/v1/world', api);
  browser = await launchBrowser();
  const touch = await monitoredPage({ viewport: { width: 1000, height: 800 }, hasTouch: true });
  await touch.goto(webOrigin);
  await touch.waitForFunction(() => document.querySelector('#position')?.textContent === 'hall (2, 2)');
  expectedMoveConflicts.add(touch);
  for (let attempt = 0; attempt < 5; attempt++) {
    await touch.waitForFunction(() => document.querySelector('#connection')?.textContent === '');
    const response = touch.waitForResponse((response) =>
      new URL(response.url()).pathname === '/api/v1/move');
    await touch.locator('canvas').tap({ position: { x: 328, y: 102 } });
    const moved = await response;
    if (moved.ok()) break;
    assert.equal(moved.status(), 409);
    assert.deepEqual(await moved.json(), { detail: 'World revision changed' });
    await touch.waitForFunction(() => document.querySelector('#connection')?.textContent.includes('Retrying'));
  }
  expectedMoveConflicts.delete(touch);
  await touch.waitForFunction(() => document.querySelector('#position')?.textContent === 'study (2, 2)');
  const beforeClose = await getWorld();
  await closeBrowser();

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

  await stop(api);
  api = startApi(0);
  await ready(apiOrigin + '/api/v1/world', api);
  phase = 'disconnect and backup recovery';
  const old = await getWorld();
  browser = await launchBrowser();
  const reconnect = await monitoredPage();
  const connection = reconnect.locator('#connection');
  const reconnectPosition = reconnect.locator('#position');
  let reply;
  let handled = 0;
  await reconnect.route('**/api/v1/world', async (route) => {
    if (reply === 'offline') {
      expectedRequestFailures.add(route.request());
      await route.abort();
    }
    else if (reply) await route.fulfill({ json: reply });
    else await route.continue();
    handled++;
  });
  const reconnectState = (selector, value) => reconnect.waitForFunction(([selector, value]) =>
    document.querySelector(selector)?.textContent === value, [selector, value]);
  const waitForPolls = async () => {
    const target = handled + 2;
    const until = Date.now() + 5000;
    while (handled < target && Date.now() < until) await delay(50);
    assert.ok(handled >= target);
  };

  await reconnect.goto(webOrigin);
  await reconnectState('#connection', '');
  assert.equal(await reconnectPosition.textContent(), 'study (2, 2)');
  reply = 'offline';
  await reconnectState('#connection', 'World state not synchronized. Retrying…');
  reply = { ...old, revision: old.revision - 1, position: [1, 1] };
  await waitForPolls();
  assert.match(await connection.textContent(), /Retrying/);
  assert.equal(await reconnectPosition.textContent(), 'study (2, 2)');
  reply = undefined;
  await reconnectState('#connection', ''); // Same generation and revision can confirm reconnection.

  reply = 'offline';
  await reconnectState('#connection', 'World state not synchronized. Retrying…');
  await stop(api);
  api = startApi(0, backup);
  await ready(apiOrigin + '/api/v1/world', api);
  reply = undefined;
  const lower = await getWorld();
  assert.notEqual(lower.generation, old.generation);
  assert.ok(lower.revision < old.revision);
  await reconnectState('#activity', 'Zero: idle');
  await reconnectState('#book', 'Bookshelf empty');
  await reconnectState('#connection', '');

  reply = old; // A late snapshot from a retired generation must not roll the client back.
  await waitForPolls();
  assert.match(await connection.textContent(), /Retrying/);
  assert.equal(await reconnect.locator('#book').textContent(), 'Bookshelf empty');
  reply = { generation: lower.generation, revision: lower.revision };
  await waitForPolls();
  assert.match(await connection.textContent(), /Retrying/);
  reply = undefined;
  await reconnectState('#connection', '');
  await waitForPolls(); // Repeated snapshots are idempotent.
  assert.equal(await reconnect.locator('#book').textContent(), 'Bookshelf empty');
  await reconnect.locator('canvas').click({ position: { x: 392, y: 134 } });
  await reconnectState('#position', 'hall (2, 2)');
  const moved = await getWorld();
  assert.equal(moved.generation, lower.generation);
  assert.equal(moved.revision, lower.revision + 1);
  assert.equal(moved.scene, 'hall');
  const health = await fetch(apiOrigin + '/api/v1/health');
  assert.equal(health.status, 200);
  assert.equal((await health.json()).state, 'disabled');
  console.log('PASS: reconnect, lower-revision backup, stale and duplicate responses, invalid snapshot retry');

}

try {
  await Promise.race([browserFailure, run()]);
} catch (error) {
  if (process.env.GITHUB_ACTIONS === 'true') {
    const details = `${phase}: ${error.stack ?? error}`.replaceAll('%', '%25').replaceAll('\r', '%0D').replaceAll('\n', '%0A');
    console.error(`::error::${details}`);
  }
  throw error;
} finally {
  await closeBrowser();
  await Promise.all([stop(web), stop(api)]);
}
