import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const runner = fileURLToPath(new URL('./browser.mjs', import.meta.url));
const scenarios = {
  pageerror: /Page error: ACCEPTANCE_SYNTHETIC_PAGE_ERROR/,
  rejection: /Page error: ACCEPTANCE_SYNTHETIC_REJECTION/,
  crash: /Browser page crashed/,
  request: /Critical request failed: .*\/api\/v1\/world/,
};

for (const [mode, diagnostic] of Object.entries(scenarios)) {
  const result = spawnSync(process.execPath, [runner], {
    env: { ...process.env, SPIKE_INJECT_BROWSER_FAILURE: mode },
    encoding: 'utf8',
    timeout: 30_000,
  });
  assert.ifError(result.error);
  assert.equal(result.status, 1, `Expected nonzero runner exit for ${mode}: ${result.stderr}`);
  assert.match(result.stderr, diagnostic);
  console.log(`PASS: ${mode} aborted E2E runner with exit 1`);
}
