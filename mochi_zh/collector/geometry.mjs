// Same 14 points, per-frame translation and 13-frame smoothing as mochi.face.
export const indices = [6, 2, 33, 133, 362, 263, 61, 291, 0, 17, 13, 14, 78, 308]
export const anchors = [
  [0, -51],
  [0, -21],
  [-37, -63],
  [-16.5, -63],
  [16.5, -63],
  [37, -63],
  [-22.5, 0],
  [22.5, 0],
]
export const distance = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1])
const mean = (list) =>
  list.reduce((s, z) => [s[0] + z[0] / list.length, s[1] + z[1] / list.length], [0, 0])
const sub = (a, b) => [a[0] - b[0], a[1] - b[1]]
export function locate(face, w, h) {
  const p = indices.map((i) => [face[i].x * w, face[i].y * h])
  if (p.some((z) => !z.every(Number.isFinite))) return null
  if (distance(p[2], p[5]) < 56) return null
  if (p.slice(6).some(([x, y]) => x < 4 || x > w - 4 || y < 4 || y > h - 4)) return null
  return p
}
export function matrix(seq, k) {
  const here = mean(seq[k].slice(0, 6))
  const near = seq.slice(Math.max(0, k - 6), k + 7)
  const centers = near.map((f) => mean(f.slice(0, 6)))
  const points = seq[k].map((_, j) => mean(near.map((f, n) => sub(f[j], sub(centers[n], here)))))
  const center = mean(points.slice(0, 8)),
    standard = mean(anchors)
  let den = 0,
    a = 0,
    b = 0
  anchors.forEach((pt, i) => {
    const [x, y] = sub(points[i], center),
      [u, v] = sub(pt, standard)
    den += x * x + y * y
    a += x * u + y * v
    b += x * v - y * u
  })
  if (den < 1) throw Error('面部定位无效，请重新采集。')
  a /= den
  b /= den
  const [x, y] = mean(points.slice(6, 12))
  return [a, b, -b, a, 47.5 - a * x + b * y, 47.5 - b * x - a * y]
}
export function motion(seq) {
  const spans = [
    [10, 11],
    [6, 7],
    [8, 9],
  ].map(([a, b]) => {
    const values = seq.map((p) => distance(p[a], p[b]) / distance(p[2], p[5])).sort((a, b) => a - b)
    function percentile(x) {
      const i = (values.length - 1) * x,
        lo = Math.floor(i)
      return values[lo] + (values[Math.ceil(i)] - values[lo]) * (i - lo)
    }
    return percentile(0.95) - percentile(0.05)
  })
  return Math.max(...spans)
}
export function resample(samples, duration) {
  if (samples.length < 7 || duration < 400) throw Error('片段太短。请做完口型再点结束。')
  if (samples.length < duration * 0.009) throw Error('帧率太低，请关闭其他占用摄像头的应用。')
  if (samples[0].ms > 250 || duration - samples.at(-1).ms > 250)
    throw Error('开始或结束时未跟上嘴唇，请正对镜头重试。')
  for (let i = 1; i < samples.length; i++) {
    const diff = samples[i].ms - samples[i - 1].ms
    if (diff > 240 || diff <= 0) throw Error('跟踪中断了，请保持正脸、光线充足。')
  }
  const result = []
  for (let ms = samples[0].ms, i = 0; ms <= samples.at(-1).ms; ms += 40) {
    while (i + 1 < samples.length && (samples[i].ms + samples[i + 1].ms) / 2 < ms) i++
    result.push(samples[i])
  }
  if (motion(result.map((x) => x.p)) < 0.032) throw Error('未检测到充分的口型变化，请重录。')
  return result
}
// Keep only a small area around the mouth while waiting for temporal smoothing.
export function take(video, p, ms) {
  const [cx, cy] = mean(p.slice(6, 12))
  const size = Math.ceil(distance(p[2], p[5]) * 1.85)
  const x = Math.round(cx - size / 2),
    y = Math.round(cy - size / 2)
  const image = document.createElement('canvas')
  image.width = image.height = size
  image.getContext('2d', { alpha: false }).drawImage(video, x, y, size, size, 0, 0, size, size)
  return { p, ms, x, y, image }
}
export function align(frames) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 96
  const ctx = canvas.getContext('2d', { alpha: false, willReadFrequently: true })
  const pixels = new Uint8Array(frames.length * 96 * 96)
  const seq = frames.map((z) => z.p)
  for (let i = 0; i < frames.length; i++) {
    const f = frames[i],
      m = matrix(seq, i)
    // Canvas pixel centers are shifted by half a pixel relative to OpenCV.
    m[4] += 0.5 - 0.5 * (m[0] + m[2])
    m[5] += 0.5 - 0.5 * (m[1] + m[3])
    ctx.resetTransform()
    ctx.clearRect(0, 0, 96, 96)
    ctx.setTransform(...m)
    ctx.drawImage(f.image, f.x, f.y)
    const rgba = ctx.getImageData(0, 0, 96, 96).data
    for (let j = 0; j < 96 * 96; j++)
      pixels[i * 96 * 96 + j] = Math.round(
        0.299 * rgba[4 * j] + 0.587 * rgba[4 * j + 1] + 0.114 * rgba[4 * j + 2],
      )
  }
  return pixels
}
