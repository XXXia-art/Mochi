// Device names and identifiers stay in this page. Never persist or submit them.
const selector = document.getElementById('cameraSource')
const refresh = document.getElementById('refreshCameras')
const note = document.getElementById('cameraNote')
const media = navigator.mediaDevices
let inputs = [], sequence = 0, lastLabel = '', current = null
const phone = name => /iphone|continuity|连续互通|接续互通|接續互通/i.test(name || '')
const builtIn = d => d.deviceId && !phone(d.label) &&
  /facetime|built[ -]?in|integrated|macbook|imac|内建|內建|内置|內置|集成摄像头/i.test(d.label)
const preferred = () => inputs.find(builtIn)?.deviceId || ''

function describe() {
  if (current) {
    note.textContent = '当前使用 ' + (current.label || '浏览器提供的摄像头') +
      (phone(current.label) ? '。若要用电脑，请在上方选择内置摄像头。' : '')
  } else {
    note.textContent = inputs.some(d=>d.label) ? '' : '首次使用请先允许相机权限，再选择设备。'
  }
  note.hidden = !note.textContent
}

async function listCameras(manual=false) {
  const nonce=++sequence
  let timer
  try {
    const devices=await Promise.race([
      media.enumerateDevices(),
      new Promise((_, reject)=>{timer=setTimeout(reject,1800)})
    ])
    if (nonce!==sequence) return
    inputs=devices.filter(d=>d.kind==='videoinput' && d.deviceId)
    const choice=selector.value
    const options=inputs.map((d,i)=>new Option(d.label||'摄像头 '+(i+1),d.deviceId))
    // Safari can hide labels again when the last track stops.
    // Keep the user's explicit choice instead of silently opening a different device.
    if(choice && !inputs.some(d=>d.deviceId===choice)){
      options.push(new Option(lastLabel+'（暂不可用）',choice))
    }
    selector.replaceChildren(new Option('自动选择（优先内置）',''),...options)
    selector.value=choice
    describe()
    if(manual&&!current){
      note.hidden=false
      note.textContent=inputs.some(d=>d.label) ? '设备列表已刷新，可选择摄像头后重新开启。' : '浏览器尚未提供设备名称。请先点「开启摄像头」并允许访问。'
    }
  } catch {
    if (manual) {
      note.hidden=false
      note.textContent='未能获取设备列表，请检查浏览器的摄像头权限。'
    }
  } finally {
    clearTimeout(timer)
  }
}

export function initCameras(onChange) {
  selector.onchange=()=>{
    lastLabel=selector.selectedOptions[0]?.textContent || '所选设备'
    onChange()
  }
  refresh.onclick=async()=>{
    const before=current
    await listCameras(true)
    if (before && current===before && !selector.disabled && !selector.value &&
        phone(before.label) && preferred() && before.getSettings?.().deviceId!==preferred()) {
      onChange()
    }
  }
  media?.addEventListener?.('devicechange',()=>listCameras())
  if(media?.enumerateDevices) listCameras()
  describe()
}
export function cameraControls(phase) {
  const disabled=!['idle','opening','live','done'].includes(phase)
  selector.disabled=refresh.disabled=disabled
  document.getElementById('cameraBox').hidden=disabled
}
export function releaseStream(stream) {
  if (!stream) return
  for(const t of stream.getTracks()){
    t.onended=null
    t.stop()
  }
  if (current && stream.getVideoTracks().includes(current)) {
    current=null
    describe()
  }
}

export function openingError(e){
  switch(e?.name) {
    case 'NotAllowedError':case 'SecurityError':
      return '摄像头权限未获允许。请在浏览器的网站设置中允许相机，并检查系统的「隐私与安全性 → 摄像头」，再重试。'
    case 'NotReadableError':case 'AbortError':case 'TrackStartError':
      return '相机正在被占用或连接中断。请关闭其他占用相机的应用，点「刷新」，然后选择电脑内置摄像头。'
    case 'NotFoundError':case 'OverconstrainedError':case 'DevicesNotFoundError':
      return '找不到所选摄像头。请点「刷新」，改选 FaceTime HD、内置摄像头或其他可用设备。'
    case 'TimeoutError':
      return '摄像头没有响应。请确认浏览器权限，若已连接 iPhone，请改选电脑内置摄像头后重试。'
    case 'Unsupported':
      return '此窗口不能访问摄像头。请在 Safari、Chrome 或 Edge 中单独打开这个网页，或点「导入视频」。'
    default:
      return '摄像头未能开启。请检查网站权限，刷新设备列表并选择其他摄像头，或导入一段短视频。'
  }
}

// A timed-out getUserMedia request may still resolve later. Stop that stream, too.
export async function connectCamera(valid){
  if(!media?.getUserMedia)throw new DOMException('','Unsupported')
  const explicit=selector.value
  const requested=explicit || preferred()
  async function attempt(deviceId) {
    if (!valid()) throw new DOMException('','AbortError')
    const video={width:{ideal:640},height:{ideal:480},frameRate:{ideal:25}}
    if(deviceId)video.deviceId={exact:deviceId}
    else video.facingMode={ideal:'user'}
    let timer, expired=false
    try{
      const ready=media.getUserMedia({audio:false,video}).then(s=>{
        if(expired||!valid()){
          releaseStream(s)
          throw new DOMException('','AbortError')
        }
        return s
      })
      return await Promise.race([ready,new Promise((_,reject)=>{
        timer=setTimeout(()=>{expired=true;reject(new DOMException('','TimeoutError'))},20000)
      })])
    }finally{clearTimeout(timer)}
  }
  let stream
  try {
    try {
      stream=await attempt(requested)
    }catch(e){
      await listCameras()
      const internal=preferred()
      if(explicit || !internal || internal===requested ||
        !['NotReadableError','AbortError','NotFoundError','OverconstrainedError','TimeoutError'].includes(e.name))throw e
      stream=await attempt(internal)
    }
    await listCameras()
    if(!valid())throw new DOMException('','AbortError')
    let track=stream.getVideoTracks()[0]
    const used=track?.getSettings?.().deviceId
    const internal=preferred()
    if(!explicit && !requested && internal && used!==internal &&
        (phone(track?.label)||phone(inputs.find(d=>d.deviceId===used)?.label))){
      releaseStream(stream)
      stream=await attempt(internal)
      track=stream.getVideoTracks()[0]
    }
    if(!valid() || !track || track.readyState==='ended')throw new DOMException('','AbortError')
    if(explicit && track.getSettings?.().deviceId && track.getSettings().deviceId!==explicit)
      throw new DOMException('','NotFoundError')
    current=track
    describe()
    return stream
  }catch(e){
    releaseStream(stream)
    throw e
  }
}
