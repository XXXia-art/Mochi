const canvas = document.querySelector('canvas')
const ctx = canvas.getContext('2d')
const video = document.querySelector('video')
let w, h
const lips = [
  61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84,
  181, 91, 146,
]
export function paint(points) {
  ctx.clearRect(0, 0, w, h)
  if (video.srcObject) {
    if (!points) return
    const scale = Math.max(w / video.videoWidth, h / video.videoHeight)
    ctx.strokeStyle = '#cebcff'
    ctx.lineWidth = 2
    ctx.beginPath()
    for (const i of lips) {
      const x = w / 2 + (0.5 - points[i].x) * video.videoWidth * scale
      const y = h / 2 + (points[i].y - 0.5) * video.videoHeight * scale
      ctx.lineTo(x, y)
    }
    ctx.closePath()
    ctx.stroke()
    return
  }
  ctx.fillStyle = '#cbbdff20'
  for (let x = (w / 2) % 18; x < w; x += 18)
    for (let y = (h * 0.45) % 18; y < h; y += 18) ctx.fillRect(x, y, 1.25, 1.25)
  const R = Math.min(w * 0.244, h * 0.435),
    cy = h * 0.452
  ctx.save()
  ctx.translate(w / 2, cy)
  const gradient = ctx.createLinearGradient(-R, 0, R, 0)
  ;['#8d7aff', '#d3b9ff', '#f1b2ed', '#b494ff', '#847bff'].forEach((c, i) =>
    gradient.addColorStop(i / 4, c),
  )
  ctx.strokeStyle = gradient
  ctx.fillStyle = gradient
  for (let i = 0; i < 30; i++) {
    const k = i / 29
    ctx.lineWidth = i % 29 === 0 ? 1.6 : 0.78
    ctx.globalAlpha = i % 29 === 0 ? 0.96 : 0.32 + 0.26 * Math.cos(k * 6.28)
    for (const sign of [-1, 1]) {
      ctx.beginPath()
      for (let j = -160; j <= 160; j++) {
        const x = j / 160,
          a = Math.abs(x),
          edge = 1 - a * a
        const bow =
          0.32 * Math.pow(edge, 1.7) +
          0.079 * Math.exp(-(((a - 0.235) / 0.19) ** 2)) -
          0.017 * Math.exp(-((a / 0.1) ** 2))
        const lower = 0.386 * Math.pow(edge, 1.63)
        const center =
          0.055 * Math.pow(edge, 2) + 0.013 * Math.cos(x * 10) * edge
        const y =
          sign * ((sign === -1 ? bow : lower) * k + center * (1 - k)) +
          0.025 * edge * Math.cos(x * 6 + k * 4)
        ctx.lineTo(x * R, y * R)
      }
      ctx.stroke()
    }
  }
  for (let i = -95; i <= 95; i++) {
    const x = (i * R) / 45
    if (Math.abs(x) < R * 0.99) continue
    ctx.globalAlpha = 0.68 * Math.exp((-(Math.abs(x) - R) * 3) / R)
    const len = (0.02 + 0.065 * Math.sin(i * 0.51) ** 2) * R
    ctx.fillRect(x, -len / 2, 1.5, len)
  }
  ctx.restore()
}
new ResizeObserver(() => {
  const dpr = Math.min(2, devicePixelRatio)
  w = canvas.clientWidth
  h = canvas.clientHeight
  canvas.width = w * dpr
  canvas.height = h * dpr
  ctx.scale(dpr, dpr)
  paint()
}).observe(canvas)
