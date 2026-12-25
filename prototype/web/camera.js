import { FaceLandmarker } from '@mediapipe/tasks-vision'
import { mouth } from './match.js'
import { paint } from './art.js'
const video = document.querySelector('video')
let detector,
  token = 0,
  lastTime,
  frame
const bytes = (id) =>
  Uint8Array.from(atob(document.getElementById('bin' + id).textContent), (c) =>
    c.charCodeAt(0),
  )
export async function load() {
  const url = (id, type) => URL.createObjectURL(new Blob([bytes(id)], { type }))
  const wasmLoaderPath = url(0, 'text/javascript'),
    wasmBinaryPath = url(1, 'application/wasm')
  try {
    return await FaceLandmarker.createFromOptions(
      { wasmLoaderPath, wasmBinaryPath },
      {
        baseOptions: { modelAssetBuffer: bytes(2) },
        runningMode: 'VIDEO',
        numFaces: 1,
        minFaceDetectionConfidence: 0.6,
        minFacePresenceConfidence: 0.6,
        minTrackingConfidence: 0.55,
      },
    )
  } finally {
    URL.revokeObjectURL(wasmLoaderPath)
    URL.revokeObjectURL(wasmBinaryPath)
  }
}
export function stop() {
  token++
  cancelAnimationFrame(frame)
  video.srcObject?.getTracks().forEach((t) => t.stop())
  video.srcObject = null
  paint()
}
export async function start(onFrame, fail) {
  const id = ++token
  const error = (e) => {
    if (id !== token) return
    console.error(e)
    fail(
      {
        NotAllowedError: '摄像头权限被拒绝，请在浏览器设置里允许后重试',
        NotFoundError: '未找到摄像头，请连接后重试',
        NotReadableError: '摄像头被占用或不可用，请关闭其他相机应用',
      }[e.name] || '无法启动口型检测，请用新版 Chrome 或 Edge 重试',
    )
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: {
        facingMode: 'user',
        width: { ideal: 640 },
        height: { ideal: 480 },
        frameRate: { ideal: 30 },
      },
    })
    if (token !== id) {
      stream.getTracks().forEach((t) => t.stop())
      return
    }
    video.srcObject = stream
    stream.getVideoTracks()[0].onended = () =>
      error({ name: 'NotReadableError' })
    await video.play()
    if (token !== id) return
    detector ??= load()
    const model = await detector
    if (token !== id) return
    lastTime = -1
    function tick() {
      if (id !== token) return
      try {
        if (video.readyState >= 2 && video.currentTime !== lastTime) {
          lastTime = video.currentTime
          const t = performance.now()
          const points = model.detectForVideo(video, t).faceLandmarks[0]
          const x = points
            ? mouth(points, video.videoWidth, video.videoHeight)
            : '请让面部入镜'
          paint(typeof x === 'string' ? null : points)
          onFrame(t, x)
        }
        frame = requestAnimationFrame(tick)
      } catch (e) {
        error(e)
      }
    }
    tick()
  } catch (e) {
    if (id === token) detector = undefined
    error(e)
  }
}
