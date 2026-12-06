import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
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

const cgroup = (name) => readFileSync(`/sys/fs/cgroup/${name}`, 'utf8').trim();
const memoryBaseline = Number(cgroup('memory.current'));
let memoryPeak = memoryBaseline;
const sampleMemory = () => { memoryPeak = Math.max(memoryPeak, Number(cgroup('memory.current'))); };
const sampler = setInterval(sampleMemory, 200);
const cpuBefore = cgroup('cpu.stat');
const profiles = [
  { label: 'desktop', viewport: { width: 1000, height: 800 }, deviceScaleFactor: 1 },
  { label: 'touch', viewport: { width: 640, height: 600 }, deviceScaleFactor: 1,
    isMobile: true, hasTouch: true },
];
const secondsPerRoom = 10;
const repeats = 3;
const warmSwitches = 20;
const minimumFps = 30;
const maximumP95Ms = 1000;
const nearestP95 = (values) => [...values].sort((a, b) => a - b)[Math.ceil(values.length * 0.95) - 1];
const round = (value) => Number(value.toFixed(2));

async function openPage(options) {
  const page = await browser.newPage(options);
  page.setDefaultTimeout(5000);
  // Count full clears of the game's visible Canvas. Phaser CanvasRenderer.preRender
  // clears it once per render pass, independently of display refresh/presentation.
  await page.addInitScript(() => {
    const clear = CanvasRenderingContext2D.prototype.clearRect;
    window.renderProbe = { count: 0, times: null };
    CanvasRenderingContext2D.prototype.clearRect = function (x, y, width, height) {
      if (this.canvas.parentElement?.id === 'game' && x === 0 && y === 0
        && width === this.canvas.width && height === this.canvas.height) {
        window.renderProbe.count++;
        window.renderProbe.times?.push(performance.now());
      }
      return clear.call(this, x, y, width, height);
    };
  });
  const errors = [];
  const offOrigin = new Set();
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('request', (request) => {
    if (new URL(request.url()).origin !== web) offOrigin.add(request.url());
  });
  await page.route('**/*', (route) =>
    new URL(route.request().url()).origin === web ? route.continue() : route.abort());
  await page.goto(web);
  return { page, errors, offOrigin };
}

async function roomReady(page, study) {
  await page.waitForFunction(([position, map]) =>
    document.querySelector('#position')?.textContent === position
      && document.querySelector('#game')?.dataset.map === map,
  study ? ['study (2, 2)', 'tiled'] : ['hall (2, 2)', 'json']);
  // Require a render pass after both the authoritative UI and map marker changed.
  await page.evaluate(() => new Promise((done) => {
    const before = window.renderProbe.count;
    function next() {
      if (window.renderProbe.count > before) done();
      else requestAnimationFrame(next);
    }
    requestAnimationFrame(next);
  }));
}

async function sampleRoom(page) {
  return page.evaluate(async (seconds) => {
    const probe = window.renderProbe;
    probe.times = [];
    const start = performance.now();
    await new Promise((done) => setTimeout(done, seconds * 1000));
    const buckets = Array(seconds).fill(0);
    for (const time of probe.times) {
      const bucket = Math.floor((time - start) / 1000);
      if (bucket >= 0 && bucket < seconds) buckets[bucket]++;
    }
    probe.times = null;
    return { seconds, buckets, averageFps: buckets.reduce((a, b) => a + b, 0) / seconds,
      minWindowFps: Math.min(...buckets) };
  }, secondsPerRoom);
}

async function runProfile({ label, ...options }, repeat) {
  const { page, errors, offOrigin } = await openPage(options);
  try {
    await page.waitForFunction(() => document.querySelector('#position')?.textContent === 'study (2, 2)');
    await page.selectOption('#format', 'tiled');
    await roomReady(page, true);
    const canvas = page.locator('#game canvas');
    const box = await canvas.boundingBox();
    assert.ok(box);
    const canvasSize = await canvas.evaluate(({ width, height }) => ({ width, height }));
    const touchPoints = await page.evaluate(() => navigator.maxTouchPoints);
    assert.equal(touchPoints > 0, options.hasTouch === true);

    async function move(toHall) {
      const start = performance.now();
      const position = { x: (toHall ? 392 : 328) * box.width / canvasSize.width,
        y: (toHall ? 134 : 102) * box.height / canvasSize.height };
      const response = page.waitForResponse((response) =>
        new URL(response.url()).pathname === '/api/v1/move' && response.request().method() === 'POST');
      if (options.hasTouch) await canvas.tap({ position });
      else await canvas.click({ position });
      assert.equal((await response).status(), 200);
      await roomReady(page, !toHall);
      return performance.now() - start;
    }

    await move(true);
    await move(false);
    const study = await sampleRoom(page);
    await move(true);
    const hall = await sampleRoom(page);
    await move(false);
    const switches = [];
    for (let i = 0; i < warmSwitches; i++) switches.push(await move(i % 2 === 0));
    assert.deepEqual(errors, []);
    assert.deepEqual([...offOrigin], []);
    const p95 = nearestP95(switches);
    const pass = Math.min(study.minWindowFps, hall.minWindowFps) >= minimumFps && p95 <= maximumP95Ms;
    console.log(JSON.stringify({ label, repeat, ...options, touchPoints, canvasSize,
      canvasCssSize: { width: round(box.width), height: round(box.height) }, study, hall,
      warmSwitchMs: switches.map(round), warmP95Ms: round(p95), pass }));
    return { label, switches, pass };
  } finally {
    await page.context().close();
  }
}

try {
  console.log(JSON.stringify({ cpuMax: cgroup('cpu.max'), memoryMaxBytes: Number(cgroup('memory.max')),
    affinity: readFileSync('/proc/self/status', 'utf8').match(/^Cpus_allowed_list:\s*(.+)$/m)?.[1],
    memoryBaseline, secondsPerRoom, repeats, warmSwitches, minimumFps, maximumP95Ms }));
  await start(resolve(root, '.venv/bin/python'),
    ['-m', 'uvicorn', 'server.main:app', '--port', '18019', '--no-access-log'], root,
    { SPIKE_DB: resolve(folder, 'world.sqlite3'), SPIKE_TICK_SECONDS: '0' }, api + '/api/v1/world');
  await start(process.execPath, ['node_modules/vite/bin/vite.js', 'preview', '--port', '14183',
    '--host', '127.0.0.1', '--strictPort'], resolve(root, 'client'),
  { SPIKE_API_TARGET: api }, web);
  browser = await chromium.launch({ executablePath: process.env.SPIKE_CHROMIUM || undefined,
    args: ['--disable-gpu'] });
  console.log(JSON.stringify({ browser: browser.version(), renderer: 'Canvas 2D; GPU disabled' }));
  const results = [];
  for (const profile of profiles) {
    for (let repeat = 1; repeat <= repeats; repeat++) results.push(await runProfile(profile, repeat));
  }
  sampleMemory();
  const pooled = Object.fromEntries(profiles.map(({ label }) => [
    label, round(nearestP95(results.filter((result) => result.label === label)
      .flatMap((result) => result.switches))),
  ]));
  console.log(JSON.stringify({ pooledP95Ms: pooled, sampledCgroupPeakBytes: memoryPeak,
    intervalMs: 200, cpuBefore, cpuAfter: cgroup('cpu.stat') }));
  assert.ok(results.every((result) => result.pass), 'A repetition failed the reference thresholds');
} finally {
  clearInterval(sampler);
  if (browser) await browser.close();
  await Promise.all(children.map((child) => {
    if (!child.pid || child.exitCode !== null || child.signalCode !== null) return undefined;
    return new Promise((done) => {
      child.once('exit', done);
      child.kill('SIGTERM');
    });
  }));
}
