declare function require(name: string): any;
declare const process: { argv: string[] };
type Point = [number, number];

const fs = require('node:fs');
const assert = require('node:assert/strict');
const min = -2147483648;
const max = 2147483647;

function tile(t: number): number | null {
  if (!Number.isFinite(t) || t < min - 0.5 || t >= max + 0.5) return null;
  const base = Math.floor(t);
  const result = t >= base + 0.5 ? base + 1 : base;
  return result === 0 ? 0 : result;
}

type View = {
  pointer: Point; zoom: number; A: Point; C: Point; origin: Point;
  css: Point; viewport: Point; scene: [number, number, number, number];
};
function pick(v: View): Point | null {
  if ([v.zoom, ...v.css, ...v.viewport].some(n => !Number.isFinite(n) || n <= 0)) return null;
  const world = v.pointer.map((p, i) =>
    v.C[i] + (((p - v.origin[i]) * v.viewport[i] / v.css[i]) - v.A[i]) / v.zoom);
  const u = (world[0] - 100) / 32;
  const w = (world[1] - 50) / 16;
  const x = tile((u + w) / 2);
  const y = tile((w - u) / 2);
  const [left, top, width, height] = v.scene;
  if (x === null || y === null || x < left || x >= left + width || y < top || y >= top + height) return null;
  return [x, y];
}

const fixture = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const axes = fixture.axes.map((v: {value: number | string; expected: number | null}) => {
  const actual = tile(Number(v.value));
  assert.equal(actual, v.expected);
  return actual;
});
const views = fixture.views.map((v: View & {expected: Point | null}) => {
  const actual = pick(v);
  assert.deepEqual(actual, v.expected);
  return actual;
});
console.log(JSON.stringify({axes, views}));
