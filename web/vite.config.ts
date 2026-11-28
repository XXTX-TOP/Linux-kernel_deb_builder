import {defineConfig} from 'vite'
import vue from '@vitejs/plugin-vue'
import {readdirSync,readFileSync,writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'

// Fingerprint the actual shell so a new deployment never mixes old HTML and new chunks.
export default defineConfig({
  base: './', plugins: [vue(), {
    name: 'kernel-center-offline',
    closeBundle() {
      const files = ['index.html','manifest.webmanifest','mark.png','mark-512.png','kernel-silicon.webp',
        ...readdirSync('dist/assets').map(name=>'assets/'+name)]
      const hash = createHash('sha256')
      for (const path of files) hash.update(readFileSync('dist/'+path))
      const template = readFileSync('offline-worker.js','utf8')
      hash.update(template)
      const worker = template
        .replace('__REVISION__',hash.digest('hex').slice(0,16)).replace('__SHELL_FILES__',JSON.stringify(files))
      writeFileSync('dist/sw.js',worker)
    }
  }]
})
