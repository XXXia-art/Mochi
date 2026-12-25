function show(next) {
  phase=next
  cameraControls(next)
  const states={
    idle:['摄像头未开启','将面部对准镜头','开启摄像头','导入视频','videoIcon','upload'],
    opening:['请求权限','请允许浏览器访问摄像头','正在开启…','取消'],
    live:['仅预览','准备好后点开始采集','开始采集','关闭摄像头','videoIcon'],
    loading:['准备采集','正在加载嘴部定位组件，请稍候','正在准备…','取消'],
    rec:['采集中','请做出口型','结束采集','取消'],
    file:['本地处理','正在定位嘴部，请稍候','正在裁剪…','取消'],
    review:['嘴部回放','请检查口型是否完整','保存嘴部片段','丢弃重试','check']
  }
  const [badge,tip,p,s,pi,si]=states[next]
  viewer.dataset.state=next==='review'?'ready':next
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
  primary.disabled=['opening','file','loading'].includes(next)
  $('wipe').hidden=!raw
  $('info').textContent=raw ? '嘴部灰度片段 · '+(raw.length/9216/25).toFixed(2)+' 秒 · '+(raw.length/9216)+' 帧':'不联网 · 不包含识别模型'
  $('resultnote').hidden=true
}
function saveClip(){
  if(!raw)return
  const meta=JSON.stringify({format:'mochi-single-1',fps:25,width:96,height:96,frames:raw.length/9216})
  const zipped=zipSync({'manifest.json':strToU8(meta),'mouth.gray':raw},{level:3})
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([zipped],{type:'application/zip'}))
  a.download='mochi-mouth.zip'
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
  $('resultnote').hidden=false
  $('guide').textContent='已导出 mochi-mouth.zip，可用本机脚本识别'
}
