import { defineConfig, searchForWorkspaceRoot } from 'vite';
import { fileURLToPath } from 'node:url';

const proxy = {
  '/api': process.env.SPIKE_API_TARGET ?? 'http://127.0.0.1:8009',
};

export default defineConfig({
  server: {
    proxy,
    fs: { allow: [searchForWorkspaceRoot(process.cwd()), fileURLToPath(new URL('../assets', import.meta.url))] },
  },
  preview: { proxy },
  build: { assetsInlineLimit: 0 },
});
