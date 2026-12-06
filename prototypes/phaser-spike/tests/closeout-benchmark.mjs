import { spawn } from 'node:child_process';
import { mkdir, mkdtemp } from 'node:fs/promises';
import { performance } from 'node:perf_hooks';
import { resolve } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from '../client/node_modules/playwright/index.mjs';

const root = fileURLToPath(new URL('../', import.meta.url));
const work = resolve(root, '.work');
const api = 'http://127.0.0.1:18019';
const web = 'http://127.0.0.1:14183';
await mkdir(work, { recursive: true });
const folder = await mkdtemp(resolve(work, 'closeout-benchmark-'));
const children = [];
let browser;

async function start(command, args, cwd, env, readyUrl) {
  const child = spawn(command, args, { cwd, env: { ...process.env, ...env }, stdio: 'inherit' });
  children.push(child);
  const started = new Promise((ok, reject) => {
    child.once('spawn', ok);
    child.once('error', reject);
  });
  await started;
  const deadline = performance.now() + 10_000;
  do {
    if (child.exitCode !== null) throw new Error(`Exited: ${readyUrl}`);
    const response = await fetch(readyUrl).catch(() => undefined);
    if (response?.ok) return;
    await delay(50);
  } while (performance.now() < deadline);
  throw new Error(`Readiness timeout: ${readyUrl}`);
}

try {
  await start(resolve(root, '.venv/bin/python'),
    ['-m', 'uvicorn', 'server.main:app', '--port', '18019', '--no-access-log'], root,
    { SPIKE_DB: resolve(folder, 'world.sqlite3'), SPIKE_TICK_SECONDS: '0' }, api + '/api/v1/world');
  await start(process.execPath, ['node_modules/vite/bin/vite.js', 'preview', '--port', '14183',
    '--host', '127.0.0.1', '--strictPort'], resolve(root, 'client'),
  { SPIKE_API_TARGET: api }, web);
  browser = await chromium.launch({ executablePath: process.env.SPIKE_CHROMIUM || undefined });
  const page = await browser.newPage({ viewport: { width: 1000, height: 800 } });
  page.setDefaultTimeout(5000);
  await page.goto(web);
  const at = (text) => page.waitForFunction(
    (expected) => document.querySelector('#position')?.textContent === expected, text);
  await at('study (2, 2)');
  const fps = await page.evaluate(() => new Promise((done) => {
    let start;
    let frames = 0;
    function frame(time) {
      start ??= time;
      if (time - start >= 3000) done(frames * 1000 / (time - start));
      else {
        frames++;
        requestAnimationFrame(frame);
      }
    }
    requestAnimationFrame(frame);
  }));
  const switches = [];
  for (let i = 0; i < 22; i++) {
    const toHall = i % 2 === 0;
    const start = performance.now();
    await page.locator('canvas').click({ position: { x: toHall ? 392 : 328, y: toHall ? 134 : 102 } });
    await at(toHall ? 'hall (2, 2)' : 'study (2, 2)');
    if (i >= 2) switches.push(performance.now() - start);
  }
  switches.sort((a, b) => a - b);
  const p95 = switches[Math.ceil(switches.length * 0.95) - 1];
  console.log(JSON.stringify({ browser: browser.version(), rafFps: +fps.toFixed(1),
    warmTransitions: switches.length, warmP95Ms: +p95.toFixed(1) }));
} finally {
  if (browser) await browser.close();
  await Promise.all(children.map((child) => {
    if (!child.pid || child.exitCode !== null || child.signalCode !== null) return undefined;
    return new Promise((done) => {
      child.once('exit', done);
      child.kill('SIGTERM');
    });
  }));
}
