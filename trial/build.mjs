import {build} from '../mochi_zh/collector/node_modules/esbuild/lib/main.js'
import {fileURLToPath} from 'node:url'
await build({
  absWorkingDir: fileURLToPath(new URL('.',import.meta.url)),
  entryPoints:['main.mjs'],bundle:true,format:'iife',target:'es2022',minify:true,outfile:'app.js'
})
