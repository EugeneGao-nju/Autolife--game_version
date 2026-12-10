import { defineConfig } from 'vite'
import { fileURLToPath } from 'node:url'

const fromHere = (path: string) => fileURLToPath(new URL(path,import.meta.url))
export default defineConfig({
  root: fromHere('./'),
  server: { fs: { allow: [fromHere('../'),fromHere('../../assets/scene-preview/')] } },
  build: { outDir: fromHere('../../.work/scene-preview/dist'), emptyOutDir: true }
})
