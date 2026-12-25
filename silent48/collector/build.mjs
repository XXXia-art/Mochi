import { build } from 'esbuild'
import { readFileSync as read, writeFileSync as write } from 'node:fs'
import { createHash } from 'node:crypto'
const base = 'node_modules/@mediapipe/tasks-vision/wasm/vision_wasm_internal.'
const model = read(process.argv[2] || '../models/face_landmarker.task')
if (
  createHash('sha256').update(model).digest('hex') !==
  '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'
)
  throw Error('Face Landmarker checksum mismatch')
const code = (
  await build({
    entryPoints: ['app.mjs'],
    bundle: true,
    format: 'iife',
    write: false,
    minify: true,
    target: 'es2022',
  })
).outputFiles[0].text
const html = read('index.html', 'utf8')
  .replace('/*CSS*/', () => read('style.css', 'utf8'))
  .replace('<!--LICENSE-->', () =>
    ['../Apache-2.0.txt', 'node_modules/fflate/LICENSE']
      .map((p) => read(p, 'utf8').replaceAll('&', '&amp;').replaceAll('<', '&lt;'))
      .join('\n\n'),
  )
  .replace('<!--BINARY-->', () =>
    [read(base + 'js'), read(base + 'wasm'), model]
      .map(
        (b, i) =>
          '<script id="bin' +
          i +
          '" type="application/octet-stream">' +
          b.toString('base64') +
          '</script>',
      )
      .join(''),
  )
  .replace('/*JS*/', () => code.replaceAll('</script', '<\\/script'))
write(process.argv[3] || '../Mochi-Silent-48.html', html)
