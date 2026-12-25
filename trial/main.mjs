import { initCameras, cameraControls, connectCamera, releaseStream, openingError } from './cameras.mjs'
import {record, fromFile} from './capture.mjs'

const $ = id => document.getElementById(id)
const video = $('video'), canvas = $('review'), primary = $('primary'), second = $('second')
const viewer = document.querySelector('.viewer')
const ctx = canvas.getContext('2d', {alpha:false})
const pix = ctx.createImageData(96,96)
let phase='idle', mode='free', camera, control, idleTimer, replay, generation=0
let raw, example=false, config=null, answer=null

// Contours of the two lips, rendered once. No idle animation.
function drawMark() {
  for (let i=0;i<=28;i++) {
    const k = i/28
    const upper = [15,86, 64,83-7*k, 116,67-61*k, 158,79-55*k, 173,82-55*k, 180,88-53*k, 190,88-53*k, 200,88-53*k, 207,82-55*k, 222,79-55*k, 264,67-61*k, 316,83-7*k,365,86]
    const lower = [15,86, 84,94+12*k, 110,85+74*k, 190,96+63*k,270,85+74*k,296,94+12*k,365,86]
    for (let line of [upper,lower]) {
      const p=document.createElementNS('http://www.w3.org/2000/svg','path')
      p.setAttribute('d','M'+line.slice(0,2).join(' ')+' C'+line.slice(2).join(' '))
      p.setAttribute('stroke-width',i===0 || i===28 ? 1.7 : 1)
      p.setAttribute('opacity',.34+Math.pow(Math.cos(k*Math.PI),2)*.52)
      $('lipLines').append(p)
    }
  }
}
drawMark()
function button(node, label, icon) {
  node.textContent=label
  if (!icon) return
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
  const use=document.createElementNS(svg.namespaceURI,'use')
  use.setAttribute('href','#'+icon)
  svg.append(use)
  node.prepend(svg)
}
function error(text='') {
  $('error').hidden=!text
  $('error').textContent=text
}
function updateCopy() {
  $('copy').disabled=!$('words').value.trim()
  for (const option of $('choices').children)
    option.setAttribute('aria-pressed',option.textContent===$('words').value)
  button($('copy'),'复制','copyIcon')
}
function setOutput() {
  const loading=phase==='sending'
  $('empty').hidden=!!answer
  $('result').hidden=!answer
  $('spinner').hidden=!loading
  document.querySelector('.paper').hidden=loading
  $('wipe').hidden=!raw || loading
  $('info').textContent=raw ? (example?'公开示例':'嘴部灰度片段')+' · '+(raw.length/9216/25).toFixed(2)+' 秒 · '+(raw.length/9216)+' 帧' : '仅做视觉识别，不使用大语言模型'
  $('emptyTitle').textContent=loading?'正在识别口型':raw?'请确认嘴部回放':'等待识别'
  $('emptyDetail').textContent=loading?'正在从画面解码中文候选…':raw?'确认后点「发送并识别」，也可以丢弃重录。':'采集口型或导入视频后，在这里查看文字。'
  $('words').value=answer?.text||''
  $('choices').replaceChildren()
  if (answer) {
    for (const choice of new Set(answer.candidates)) {
      const option=document.createElement('button')
      option.textContent=choice
      option.onclick=()=>{$('words').value=choice;updateCopy()}
      $('choices').append(option)
    }
    const hints={unknown:'没有匹配到口令。请从列表中选一句，重新采集。',candidate:'已匹配到列表中的口令，请核对后复制。',review:'点选候选或直接编辑文字，核对后再复制。',ambiguous:'口令相似，请点选候选并核对。',uncertain:'口型信息不足，请正对镜头、放慢一点重试。'}
    $('hint').textContent=example?'示例原句「我们需要帮助」。说话人正常发音，本次仅使用画面。':hints[answer.state]
    if (answer.state==='unknown'||answer.state==='uncertain') $('words').placeholder='未能识别，请重试'
    else $('words').placeholder='点选下方候选或手动修改'
  }
  updateCopy()
}
function show(next) {
  phase=next
  cameraControls(next)
  const options={
    idle:['摄像头未开启','将面部对准镜头','开启摄像头','导入视频','videoIcon','upload'],
    opening:['请求权限','请允许浏览器访问摄像头','正在开启…','取消'],
    live:['仅预览','准备好后点开始采集','开始采集','关闭摄像头','videoIcon'],
    loading:['准备采集','正在加载嘴部定位组件，请稍候','正在准备…','取消'],
    rec:['采集中','请做出口型','结束采集','取消'],
    file:['本地处理','正在定位嘴部，请稍候','正在裁剪…','取消'],
    review:['本地回放','将只发送上方灰度片段','发送并识别','丢弃重试','upload'],
    demo:['公开示例','正在加载示例…','加载中…','取消'],
    sending:[example?'公开示例':'嘴部回放','本机正在识别','识别中…','取消'],
    done:[example?'公开示例':'嘴部回放',example?'普通话示例 · 正常发音去音轨':'识别完成 · 核对候选','再次采集','导入视频','videoIcon','upload']
  }
  const [badge,tip,p,s,pi,si]=options[next]
  viewer.dataset.state=next==='review'||next==='done'?'ready':next
  $('stateText').textContent=badge
  $('guide').textContent=tip
  $('art').hidden=!!camera||!!raw
  video.hidden=!camera
  canvas.hidden=!raw
  $('reticle').hidden=!!raw
  $('meter').hidden=!['file','rec'].includes(next)
  if (!$('meter').hidden) $('meter').firstElementChild.style.width='0%'
  button(primary,p,pi)
  button(second,s,si)
  primary.classList.toggle('stop',next==='rec')
  primary.disabled=['demo','opening','file','loading','sending'].includes(next)
  $('demo').disabled=next!=='idle'&&next!=='done'
  $('free').disabled=$('known').disabled=!['idle','live','review','done'].includes(next)
  $('privacy').lastElementChild.textContent=example?'公开示例仅含去音轨的嘴部画面，点使用说明查看来源。':raw?'仅发送上方 96 × 96 嘴部灰度片段。识别服务不将片段写入文件。':'浏览器先裁剪画面。确认后，仅发送嘴部灰度片段到本机服务识别。'
  setOutput()
}
function choose(name) {
  mode=name
  $('free').setAttribute('aria-pressed',name==='free')
  $('known').setAttribute('aria-pressed',name==='known')
  $('freeHelp').hidden=name!=='free'
  $('commands').hidden=name!=='known'
  $('commands').open=name==='known'
}
for (const name of ['free','known']) $(name).onclick=()=>{
  if (mode===name) return
  if (phase==='done') {
    if(example) clearAll()
    else {answer=null;show('review')}
  }
  choose(name)
}
function closeCamera(){
  clearTimeout(idleTimer)
  releaseStream(camera)
  camera=null
  video.srcObject=null
}
function clearAll(){
  ++generation
  control?.abort()
  control=null
  clearInterval(replay)
  $('playAgain').hidden=true
  ctx.clearRect(0,0,96,96)
  pix.data.fill(0)
  closeCamera()
  raw?.fill(0)
  raw=null
  example=false
  answer=null
  $('file').value=''
  error()
  show('idle')
}
function failed(e) {
  clearAll()
  error(e?.message||'未能处理，请重试。')
}
function playback(bytes) {
  if (bytes.length%9216 || bytes.length<6*9216 || bytes.length>176*9216) throw Error('无法读取片段，请重新采集。')
  raw=bytes
  let j=0, loops=0
  $('playAgain').hidden=true
  function frame(){
    if(document.hidden || !raw) return
    const a=pix.data
    for(let i=0;i<9216;i++){
      a[i*4]=a[i*4+1]=a[i*4+2]=raw[j*9216+i]
      a[i*4+3]=255
    }
    ctx.putImageData(pix,0,0)
    j=(j+1)%(raw.length/9216)
    if(j===0 && ++loops===2){
      clearInterval(replay)
      $('playAgain').hidden=false
    }
  }
  frame()
  clearInterval(replay)
  replay=setInterval(frame,40)
}
async function settings() {
  const r=await fetch('/config',{cache:'no-store'})
  if(!r.ok) throw Error('识别服务暂不可用，请刷新。')
  config=await r.json()
  $('phrases').replaceChildren(...config.phrases.map(s=>{
    const el=document.createElement('span')
    el.textContent=s
    return el
  }))
}
async function openCamera(){
  clearAll()
  const id=generation
  show('opening')
  let playbackTimer
  try{
    const s=await connectCamera(()=>id===generation)
    if(id!==generation){releaseStream(s);return}
    camera=s
    video.hidden=false
    $('art').hidden=true
    video.muted=true
    video.playsInline=true
    video.srcObject=s
    s.getVideoTracks()[0].onended=()=>{
      if(id===generation)failed(Error('摄像头已断开，请刷新列表后重新选择摄像头。'))
    }
    await Promise.race([video.play(),new Promise((_,reject)=>{
      playbackTimer=setTimeout(()=>reject(new DOMException('','TimeoutError')),8000)
    })])
    if(id!==generation)return
    show('live')
    idleTimer=setTimeout(()=>{if(phase==='live'){clearAll();$('guide').textContent='闲置 60 秒，摄像头已自动关闭'}},60000)
  }catch(e){
    if(id===generation)failed(Error(openingError(e)))
  }finally{clearTimeout(playbackTimer)}
}
initCameras(()=>{
  if(phase==='opening'||phase==='live')openCamera()
  else if(phase==='idle')error()
})
function progress(t,ok) {
  $('guide').textContent=(ok?(phase==='rec'?'正在采集':'已定位嘴部'):'请正对镜头并靠近')+' · '+t.toFixed(1)+' 秒'
  $('meter').firstElementChild.style.width=Math.min(100,t*100/7)+'%'
}
async function getClip(file) {
  if(file) clearAll()
  const id=generation
  clearTimeout(idleTimer)
  control=new AbortController()
  show(file?'file':'loading')
  try{
    const opts={signal:control.signal,progress,onReady:()=>show('rec')}
    const bytes=await (file?fromFile(file,opts):record(video,opts))
    if(id!==generation)return
    closeCamera()
    playback(bytes)
    show('review')
  }catch(e){if(id===generation)failed(e)}
}
async function send(){
  if(!raw)return
  error()
  const id=generation
  control=new AbortController()
  show('sending')
  const timer=setTimeout(()=>{if(id===generation)control.abort()},35000)
  try{
    if(!config)await settings()
    if(id!==generation)return
    const response=await fetch('/api/'+mode,{method:'POST',signal:control.signal,body:raw,headers:{'Content-Type':'application/octet-stream','X-Mochi':config.token}})
    if(id!==generation)return
    const data=await response.json()
    if(id!==generation)return
    if(!response.ok){if(response.status===403)config=null;throw Error(data.error||'识别失败，请重试。')}
    answer=data
    show('done')
    if(matchMedia('(max-width:750px)').matches) document.querySelector('.output').scrollIntoView({block:'nearest',behavior:'smooth'})
  }catch(e){
    if(id===generation){
      if(example)clearAll()
      else show('review')
      error(e.name==='AbortError'?'请求超时，请稍后重试。':e.name==='SyntaxError'||e.name==='TypeError'?'连接暂时中断，请重新尝试。':e.message)
    }
  }finally{clearTimeout(timer)}
}
$('demo').onclick=async()=>{
  clearAll()
  choose('free')
  example=true
  const id=generation
  control=new AbortController()
  show('demo')
  try{
    const r=await fetch('/sample.gray',{signal:control.signal})
    if(!r.ok) throw Error()
    const bytes=new Uint8Array(await r.arrayBuffer())
    if(id!==generation)return
    playback(bytes)
    await send()
  }catch{if(id===generation)failed(Error('未能读取示例，请稍后重试。'))}
}
primary.onclick=()=>{
  if(phase==='live')getClip()
  else if(phase==='rec')control.abort('stop')
  else if(phase==='review')send()
  else if(phase==='idle'||phase==='done')openCamera()
}
second.onclick=()=>{
  if(phase==='idle'||phase==='done')$('file').click()
  else clearAll()
}
$('file').onchange=e=>{const f=e.target.files[0];if(f)getClip(f)}
$('words').oninput=updateCopy
$('copy').onclick=async()=>{
  const text=$('words').value
  if(!text.trim())return
  try{
    await navigator.clipboard.writeText(text)
    button($('copy'),'已复制','check')
  }catch{
    $('words').focus()
    $('words').select()
    button($('copy'),'已选中，请手动复制')
  }
}
$('playAgain').onclick=()=>{if(raw)playback(raw)}
$('wipe').onclick=clearAll
$('help').onclick=()=>$('guideDialog').showModal()
$('close').onclick=()=>$('guideDialog').close()
document.addEventListener('visibilitychange',()=>{
  if(!document.hidden)return
  if(camera||phase==='opening')clearAll()
  if(raw){clearInterval(replay);$('playAgain').hidden=false}
})
window.addEventListener('pagehide',clearAll)
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('guideDialog').open&&phase!=='done')clearAll()})
show('idle')
settings().catch(()=>error('连接识别服务失败，请刷新页面。'))
