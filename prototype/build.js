import { build } from 'esbuild'
import { readFileSync as read, writeFileSync, mkdirSync } from 'node:fs'
import { createHash } from 'node:crypto'
const dir = 'node_modules/@mediapipe/tasks-vision/wasm/vision_wasm_internal.'
const model = read('assets/face_landmarker.task')
if (
  createHash('sha256').update(model).digest('hex') !==
  '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'
)
  throw Error('Model checksum')
const code = (
  await build({
    entryPoints: ['web/app.js'],
    bundle: true,
    minify: true,
    write: false,
    format: 'iife',
    target: 'es2022',
  })
).outputFiles[0].text
const html = read('web/index.html', 'utf8')
  .replace('/*styles*/', () => read('web/style.css', 'utf8'))
  .replace('/*code*/', () => code.replaceAll('</script', '<\\/script'))
  .replace('<!--assets-->', () =>
    [read(dir + 'js'), read(dir + 'wasm'), model]
      .map(
        (b, i) =>
          '<script type="application/octet-stream" id="bin' +
          i +
          '">' +
          b.toString('base64') +
          '</script>',
      )
      .join(''),
  )
  .replace('<!--license-->', () =>
    ['Apache-2.0', 'lucide']
      .map((n) =>
        read('assets/' + n + '.txt', 'utf8')
          .replaceAll('&', '&amp;')
          .replaceAll('<', '&lt;'),
      )
      .join('\n'),
  )
mkdirSync('dist', { recursive: true })
writeFileSync('dist/Mochi.html', html)
