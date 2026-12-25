import { build } from '../../mochi_zh/collector/node_modules/esbuild/lib/main.js'
import { readFileSync as read, writeFileSync as write } from 'node:fs'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
process.chdir(fileURLToPath(new URL('.',import.meta.url)))
const text=p=>read(p,'utf8')
const cut=(s,a,b)=>{const i=s.indexOf(a),j=s.indexOf(b,i+1);assert(i>=0&&j>i,a);return s.slice(i,j)}
const replace=(s,a,b,v)=>s.replace(cut(s,a,b),()=>v)
const assets='../../mochi_zh/collector/node_modules/'
const wasm=assets+'@mediapipe/tasks-vision/wasm/vision_wasm_internal.'
const files=[wasm+'js',wasm+'wasm',process.argv[2] || '../../mochi_zh/models/face_landmarker.task']
const bins=files.map((p,i)=>'<script id="bin'+i+'" type="application/octet-stream">'+read(p).toString('base64')+'</script>').join('')
let crop=text('../capture.mjs')
crop=replace(crop,'    const res = await fetch','    check(signal)',"    const modelAssetBuffer = embedded(2)\n")
crop=crop.replace("'/vision.js'", "asset(0, 'text/javascript')").replace("'/vision.wasm'", "asset(1, 'application/wasm')")
crop+=`
function embedded(i){return Uint8Array.from(atob(document.getElementById('bin'+i).textContent), c=>c.charCodeAt(0))}
const assets=[]
function asset(i,mime){return assets[i]??=URL.createObjectURL(new Blob([embedded(i)],{type:mime}))}
`
const orig=text('../main.mjs')
const source = crop+
"\nimport { initCameras, cameraControls, connectCamera, releaseStream, openingError } from './cameras.mjs'\n"+
"\nimport {zipSync,strToU8} from '../mochi_zh/collector/node_modules/fflate/esm/browser.js'\n"+
cut(orig,'const $ = id','function updateCopy()').replace("let raw, example=false, config=null, answer=null","let raw")+
text('controls.js')+
cut(orig,'function closeCamera()','async function settings()').replace('  example=false','').replace('  answer=null','')+
cut(orig,'async function openCamera()','async function send()')+
cut(orig,'primary.onclick=','$(\'words\').oninput').replace("else if(phase==='review')send()","else if(phase==='review')saveClip()")+
cut(orig,"$('playAgain').onclick=", "settings().catch(")
assert(!source.includes("fetch("))
const js=(await build({stdin:{contents:source,resolveDir:fileURLToPath(new URL('..',import.meta.url))},bundle:true,format:'iife',target:'es2022',minify:true,write:false})).outputFiles[0].text
let html=text('../index.html')
html=html.replace('默词 Mochi · 中文唇语识别','默词 Mochi · 离线录制嘴部片段')
html=replace(html,'<link rel="stylesheet"','</head>',`<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'wasm-unsafe-eval' blob:; connect-src blob: data:; media-src blob:; img-src data: blob:; style-src 'unsafe-inline'; worker-src blob:; base-uri 'none'; form-action 'none'">
<style>${text('../style.css')}
.output{gap:12px}.output h2{font-size:20px}.step{display:flex;gap:12px;align-items:flex-start;margin:5px 0}.step b{flex:none;width:28px;height:28px;border-radius:10px;background:var(--pale);color:var(--violet);text-align:center;line-height:28px}.step p,.output p{font-size:14px;color:var(--muted);margin-top:5px}.step strong{font-size:16px}.stamp{background:#edebff;font-weight:600;color:var(--violet);padding:5px 11px;border-radius:12px;font-size:13px}details pre{font:12px/1.5 monospace;white-space:pre-wrap;overflow-wrap:anywhere;max-height:230px;overflow:auto}
@media(max-width:750px){.stamp{grid-column:2;grid-row:1}.intro h1{font-size:22px}}
</style>`)
html=replace(html,'<div><h1>','<div class="workspace">',`<div><h1>录一句无声口型</h1><p>在电脑上裁剪嘴部画面，导出文件后可在本机识别。</p></div><span class="stamp">离线采集</span></div>`)
html=html.replace('浏览器先裁剪画面。确认后，仅发送嘴部灰度片段到本机服务识别。','仅在浏览器内处理。不会自动上传，不采集音频。')
const license=(text('../../mochi_zh/Apache-2.0.txt')+'\n'+text(assets+'fflate/LICENSE')).replaceAll('&','&amp;').replaceAll('<','&lt;')
html=html.slice(0,html.indexOf('<section class="output"'))+text('instructions.html').replace('LICENSE_TEXT',()=>license)+bins+'<script>'+js.replaceAll('</script','<\\/script')+'</script></body></html>'
assert(!html.includes('href="/notice"')&&!html.includes('发送并识别')&&!html.includes('src="/'))
write('Mochi-Capture.html',html)
console.log('Offline page created',html.length)
