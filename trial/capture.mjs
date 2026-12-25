// Source frames stay in the browser. Only the 96 × 96 aligned grayscale array is returned.
import { FaceLandmarker } from '../mochi_zh/collector/node_modules/@mediapipe/tasks-vision/vision_bundle.mjs'
import { locate, align, resample, take } from '../mochi_zh/collector/geometry.mjs'

const cancel = () => new DOMException('已取消采集。', 'AbortError')
function check(signal) {
  if (signal?.aborted) throw cancel()
}

async function load(signal) {
  check(signal)
  try {
    const res = await fetch('/face.task', { signal })
    if (!res.ok) throw Error()
    const modelAssetBuffer = new Uint8Array(await res.arrayBuffer())
    check(signal)
    const detector = await FaceLandmarker.createFromOptions(
      { wasmLoaderPath: '/vision.js', wasmBinaryPath: '/vision.wasm' },
      {
        baseOptions: { modelAssetBuffer },
        runningMode: 'VIDEO',
        numFaces: 2,
        minFaceDetectionConfidence: 0.55,
        minFacePresenceConfidence: 0.55,
      },
    )
    if (signal?.aborted) {
      detector.close()
      throw cancel()
    }
    return detector
  } catch {
    check(signal)
    throw Error('无法加载嘴部定位组件，请在新版 Chrome、Edge 或 Safari 中刷新重试。')
  }
}

async function crop(video, { signal, progress }, run) {
  const detector = await load(signal)
  const frame = document.createElement('canvas')
  const samples = []
  let attempts = 0
  try {
    check(signal)
    const w = video.videoWidth, h = video.videoHeight
    if (!w || !h) throw Error('未能读取画面，请重新打开视频或摄像头。')
    const scale = Math.min(1, 720 / Math.max(w, h))
    frame.width = Math.round(w * scale)
    frame.height = Math.round(h * scale)
    const ctx = frame.getContext('2d', { alpha: false })
    // First real-time inference may take longer than the allowed 240 ms
    // tracking gap. Warm the graph before starting the capture clock.
    let clockOffset = 0
    if (!video.paused && video.srcObject) {
      ctx.drawImage(video, 0, 0, frame.width, frame.height)
      detector.detectForVideo(frame, 0)
      clockOffset = 40
      check(signal)
    }
    function grab(ms) {
      ctx.drawImage(video, 0, 0, frame.width, frame.height)
      const faces = detector.detectForVideo(frame, ms + clockOffset).faceLandmarks
      if (faces.length > 1) throw Error('画面里有多人，请仅让自己入镜。')
      const points = faces.length === 1 && locate(faces[0], frame.width, frame.height)
      attempts++
      if (points) samples.push(take(frame, points, ms))
      progress?.(ms / 1000, !!points)
    }
    const duration = await run(grab)
    if (duration < 500) throw Error('片段太短，请完整做一次口型。')
    if (!samples.length || samples.length < attempts * 0.78)
      throw Error('嘴唇跟踪不足，请靠近镜头、保持正脸和充足光线。')
    return align(resample(samples, duration))
  } finally {
    frame.width = 1
    for (const { image } of samples) image.width = 1
    detector.close()
  }
}

export async function record(video, options = {}) {
  const { signal, onReady } = options
  return crop(video, options, (grab) => new Promise((resolve, reject) => {
    const start = performance.now()
    let raf, timeout, previous = -1, last = -Infinity, done = false
    function finish(error) {
      if (done) return
      done = true
      cancelAnimationFrame(raf)
      clearTimeout(timeout)
      signal?.removeEventListener('abort', abort)
      if (error) reject(error)
      else resolve(Math.min(7000, performance.now() - start))
    }
    function abort() {
      finish(signal.reason === 'stop' ? undefined : cancel())
    }
    function tick() {
      if (done) return
      try {
        const ms = performance.now() - start
        if (ms >= 7000) return finish()
        if (video.ended || video.error) return finish(Error('摄像头已断开，请重新开启。'))
        if (video.readyState >= 2 && video.currentTime !== previous && ms - last >= 22) {
          previous = video.currentTime
          last = ms
          grab(ms)
        }
        if (!done) raf = requestAnimationFrame(tick)
      } catch (e) {
        finish(e)
      }
    }
    signal?.addEventListener('abort', abort, { once: true })
    timeout = setTimeout(() => finish(), 7000)
    try {
      onReady?.()
      tick()
    } catch (e) {
      finish(e)
    }
  }))
}

// Explicit seeks avoid playing sound, dropping frames on slow devices or relying on autoplay.
function waitVideo(video, event, signal, action) {
  check(signal)
  return new Promise((resolve, reject) => {
    function finish(err) {
      clearTimeout(timer)
      video.removeEventListener(event, ok)
      video.removeEventListener('error', fail)
      signal?.removeEventListener('abort', abort)
      if (err) reject(err)
      else resolve()
    }
    const ok = () => finish()
    const abort = () => finish(cancel())
    const fail = () => finish(Error('浏览器无法读取这个视频，请换用 MP4（H.264）或 WebM。'))
    const timer = setTimeout(fail, 10000)
    video.addEventListener(event, ok)
    video.addEventListener('error', fail)
    signal?.addEventListener('abort', abort, { once: true })
    try { action() } catch { fail() }
  })
}

export async function fromFile(file, options = {}) {
  const { signal } = options
  check(signal)
  if (!file?.size || file.size > 100 * 1024 * 1024) throw Error('请选择大小不超过 100 MB 的短视频。')
  const video = document.createElement('video')
  const url = URL.createObjectURL(file)
  video.muted = true
  video.playsInline = true
  video.preload = 'auto'
  try {
    await waitVideo(video, 'loadeddata', signal, () => { video.src = url })
    const duration = video.duration * 1000
    if (!Number.isFinite(duration) || duration < 500 || duration > 7000)
      throw Error('请选择时长 0.5 到 7 秒的短视频。')
    if (video.videoWidth * video.videoHeight > 4096 * 2160)
      throw Error('视频分辨率过高，请使用 4K 或更小的画面。')
    return await crop(video, options, async (grab) => {
      for (let ms = 0; ms < duration; ms += 40) {
        if (ms) await waitVideo(video, 'seeked', signal, () => { video.currentTime = ms / 1000 })
        check(signal)
        grab(ms)
      }
      return duration
    })
  } finally {
    video.pause()
    video.removeAttribute('src')
    video.load()
    video.remove()
    URL.revokeObjectURL(url)
  }
}
