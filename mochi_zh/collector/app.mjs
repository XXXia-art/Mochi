import { FaceLandmarker } from '@mediapipe/tasks-vision'
import { locate, align, take, resample } from './geometry.mjs'
import { pack, prompts } from './archive.mjs'
const $ = (id) => document.getElementById(id),
  video = document.querySelector('video')
const list = prompts(),
  samples = []
const names = { train: '学习', valid: '验证', test: '独立测试' }
let model,
  stream = null,
  token = 0,
  timer = 0,
  loading = false,
  live = false,
  recording = null,
  preview = null,
  playback = 0
for (let i = 0; i <= 24; i++) {
  const k = i / 24,
    p = document.createElementNS('http://www.w3.org/2000/svg', 'path')
  p.setAttribute(
    'd',
    'M8 60 Q62 ' +
      (56 - 25 * k) +
      ' 110 ' +
      (54 - 35 * k) +
      ' Q128 ' +
      (53 - 42 * k) +
      ' 150 ' +
      (53 - 21 * k) +
      ' Q173 ' +
      (54 - 42 * k) +
      ' 190 ' +
      (54 - 35 * k) +
      ' Q239 ' +
      (56 - 25 * k) +
      ' 292 60 Q150 ' +
      (75 + 80 * k) +
      ' 8 60Z',
  )
  p.setAttribute('fill', 'none')
  p.setAttribute('stroke', i === 24 ? '#e1dbff' : '#ab96fc')
  p.setAttribute('opacity', i === 24 ? 0.94 : 0.36)
  $('contour').append(p)
}
const bars = list.map(() => {
  const i = document.createElement('i')
  $('bars').append(i)
  return i
})
function msg(t, bad = false) {
  $('message').textContent = t
  $('message').classList.toggle('bad', bad)
}
function draw() {
  const count = samples.length,
    entry = list[count],
    off = !!(recording || preview || loading)
  $('on').disabled = loading
  $('on').textContent = loading ? '正在准备…' : stream ? '关闭摄像头' : '开启摄像头'
  $('rec').disabled = !recording && (!entry || !live || !!preview || loading)
  $('rec').textContent = recording ? '结束采集' : '开始采集'
  $('rec').classList.toggle('recording', !!recording)
  $('state').classList.toggle('live', !!recording)
  $('review').hidden = $('actions').hidden = !preview
  $('next').hidden = !!preview
  $('role').textContent = entry ? names[entry.part] : '采集完成'
  $('n').textContent = entry
    ? '第 ' + (count + 1) + ' / ' + list.length + ' 句'
    : list.length + ' / ' + list.length
  $('text').textContent = entry ? entry.text : '全部采集完成'
  $('tip').textContent = !entry
    ? '请导出样本包，稍后在本机实验台评分。'
    : preview
      ? '回放中只包含嘴部附近的灰度画面。'
      : '先看清原句，再开始采集。每句最多 7 秒。'
  $('next').textContent = list[count + 1] ? '下一句　' + list[count + 1].text : ''
  $('total').textContent = count + ' / ' + list.length
  $('stats').textContent = ['train', 'valid', 'test']
    .map((k) => (k === 'test' ? '测试' : names[k]) + ' ' + samples.filter((s) => s.part === k).length)
    .join('　')
  for (let i = 0; i < bars.length; i++) bars[i].className = i < count ? 'done' : i === count ? 'here' : ''
  $('download').disabled = $('undo').disabled = off || !count
  $('clear').disabled = loading || !!recording || (!count && !preview)
  if (!recording) $('elapsed').style.width = '0'
}
function bytes(id) {
  return Uint8Array.from(atob($('bin' + id).textContent), (c) => c.charCodeAt(0))
}
async function load() {
  const url = (i, type) => URL.createObjectURL(new Blob([bytes(i)], { type }))
  const wasmLoaderPath = url(0, 'text/javascript'),
    wasmBinaryPath = url(1, 'application/wasm')
  try {
    return await FaceLandmarker.createFromOptions(
      { wasmLoaderPath, wasmBinaryPath },
      {
        baseOptions: { modelAssetBuffer: bytes(2) },
        runningMode: 'VIDEO',
        numFaces: 2,
        minFaceDetectionConfidence: 0.55,
        minFacePresenceConfidence: 0.55,
      },
    )
  } finally {
    URL.revokeObjectURL(wasmLoaderPath)
    URL.revokeObjectURL(wasmBinaryPath)
  }
}
function cancel(message, bad = false) {
  recording = null
  if (message) msg(message, bad)
  draw()
}
function end() {
  ++token
  loading = false
  const previous = model
  model = null
  if (previous) previous.then((x) => x.close()).catch(() => {})
  cancelAnimationFrame(timer)
  if (recording) cancel('采集已取消。')
  stream?.getTracks().forEach((t) => t.stop())
  stream = null
  video.srcObject = null
  video.hidden = true
  $('idle').hidden = false
  $('state').textContent = '摄像头未开启'
  live = false
  draw()
}
async function start() {
  const id = ++token
  loading = true
  draw()
  msg('正在本地加载嘴部定位模型…')
  try {
    const s = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: {
        width: { ideal: 640, max: 960 },
        height: { ideal: 480, max: 720 },
        facingMode: 'user',
        frameRate: { ideal: 30 },
      },
    })
    if (id !== token) {
      s.getTracks().forEach((t) => t.stop())
      return
    }
    stream = s
    video.srcObject = s
    video.hidden = false
    $('idle').hidden = true
    s.getVideoTracks()[0].onended = () => {
      if (id === token) end()
    }
    await video.play()
    model ??= load()
    const detector = await model
    if (id !== token) return
    loading = false
    draw()
    msg('正对镜头。采集中按空格结束，按 Esc 取消。')
    let last = -1, lastDetection = -Infinity
    function tick() {
      if (id !== token) return
      try {
        const ms = performance.now()
        if (recording && ms - recording.begin >= 7000) finish()
        // Preview needs only an occasional positioning check. Detect every new frame during capture.
        if ((recording || ms - lastDetection >= 200) && video.currentTime !== last && video.readyState >= 2) {
          lastDetection = ms
          last = video.currentTime
          const faces = detector.detectForVideo(video, ms).faceLandmarks
          const p = faces.length === 1 ? locate(faces[0], video.videoWidth, video.videoHeight) : null
          if (faces.length > 1 && recording) cancel('画面中有多人，这次采集已取消。', true)
          if (live !== !!p) {
            live = !!p
            draw()
          }
          if (recording) {
            const time = ms - recording.begin
            $('state').textContent = '采集中 · ' + (time / 1000).toFixed(1) + ' 秒'
            $('elapsed').style.width = Math.min(time / 70, 100) + '%'
            if (p && time >= 0 && (!recording.frames.length || time - recording.frames.at(-1).ms > 18))
              recording.frames.push(take(video, p, time))
          } else
            $('state').textContent = live
              ? '嘴部已定位'
              : faces.length > 1
                ? '仅允许单人入镜'
                : '请正对镜头并靠近'
        }
        timer = requestAnimationFrame(tick)
      } catch (e) {
        end()
        msg('摄像头处理失败，请检查设备后重试。', true)
      }
    }
    tick()
  } catch (e) {
    if (id !== token) return
    model = null
    end()
    msg(
      e.name === 'NotAllowedError'
        ? '请允许浏览器使用摄像头后重试。'
        : '无法开启摄像头或载入模型。请用新版桌面 Chrome 或 Edge 打开。',
      true,
    )
  }
}
function begin() {
  if (!live || recording || preview || samples.length === list.length) return
  recording = { begin: performance.now(), frames: [] }
  draw()
  msg('正在采集，无声做出口型。结束后可回放核对。')
}
function removePreview() {
  clearInterval(playback)
  preview = null
  $('crop').getContext('2d').clearRect(0, 0, 96, 96)
  draw()
}
function play(pixels) {
  const ctx = $('crop').getContext('2d'),
    img = ctx.createImageData(96, 96)
  let i = 0
  const frame = () => {
    for (let k = 0; k < 9216; k++) {
      img.data[4 * k] = img.data[4 * k + 1] = img.data[4 * k + 2] = pixels[i * 9216 + k]
      img.data[4 * k + 3] = 255
    }
    ctx.putImageData(img, 0, 0)
    i = (i + 1) % (pixels.length / 9216)
  }
  clearInterval(playback)
  frame()
  playback = setInterval(frame, 40)
}
function finish() {
  if (!recording) return
  const { begin, frames } = recording
  recording = null
  try {
    const seq = resample(frames, Math.min(7000, performance.now() - begin))
    const pixels = align(seq)
    preview = { ...list[samples.length], pixels }
    $('duration').textContent = (seq.length / 25).toFixed(2) + ' 秒 · ' + seq.length + ' 帧'
    play(pixels)
    msg('请核对嘴部回放。念错或嘴唇出框，请重录。')
  } catch (e) {
    msg(e.message, true)
  }
  draw()
}
$('on').onclick = () => (stream ? end() : start())
$('rec').onclick = () => (recording ? finish() : begin())
$('again').onclick = () => {
  removePreview()
  msg('已丢弃刚才的片段，可以重新开始。')
}
$('ok').onclick = () => {
  if (!preview) return
  samples.push(preview)
  removePreview()
  msg(
    '已暂存 ' +
      samples.length +
      ' 句。' +
      (samples.length === 8 ? '现在可以导出快速试验，也可以继续。' : '刷新前请记得导出。'),
  )
  if (samples.length === list.length) end()
}
$('undo').onclick = () => {
  if (samples.length && confirm('移除刚确认的上一句，重新录制？')) {
    samples.pop()
    msg('已移除，请重新采集这一句。')
    draw()
  }
}
$('clear').onclick = () => {
  if (confirm('确定清除本页所有样本？已下载的文件不受影响。')) {
    samples.length = 0
    removePreview()
    end()
    msg('本页的样本已清空。')
  }
}
$('download').onclick = () => {
  if (!samples.length || recording || preview) return
  end()
  try {
    const blob = new Blob([pack(samples)], { type: 'application/zip' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = 'mochi-silent.zip'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 30000)
    msg('已生成 ' + samples.length + ' 句样本包。请妥善保管，文件含个人嘴部画面。')
  } catch (e) {
    msg('导出失败，请保留本页重试。', true)
  }
}
document.addEventListener('keydown', (e) => {
  if (e.repeat) return
  if (e.key === 'Escape' && recording) cancel('已取消本次采集。')
  if (e.code === 'Space' && (recording || e.target === document.body)) {
    e.preventDefault()
    recording ? finish() : begin()
  }
})
document.addEventListener('visibilitychange', () => {
  if (document.hidden) end()
})
window.addEventListener('pagehide', () => {
  end()
  removePreview()
  samples.length = 0
  draw()
})
draw()
