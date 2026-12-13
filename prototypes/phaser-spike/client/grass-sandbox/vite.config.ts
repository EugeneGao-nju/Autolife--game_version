import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

const fromHere = (path: string) => fileURLToPath(new URL(path, import.meta.url))
export default defineConfig({
  root: fromHere('./'),
  build: {outDir: fromHere('../../.work/grass-sandbox/dist'), emptyOutDir: true},
})
