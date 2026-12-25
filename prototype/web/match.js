// All distances are in units of the distance between the outer eye corners.
export function mouth(points, w, h) {
  const dist = (a, b) =>
    Math.hypot((points[a].x - points[b].x) * w, (points[a].y - points[b].y) * h)
  const size = dist(33, 263)
  if (size < 68) return '请靠近摄像头'
  if (
    [61, 291, 17, 0].some(
      (i) => points[i].y > 0.98 || points[i].x < 0.02 || points[i].x > 0.98,
    )
  )
    return '请让嘴唇完整入镜'
  if (Math.abs(dist(1, 33) - dist(1, 263)) > size * 0.36) return '请正对摄像头'
  const d = (a, b) => dist(a, b) / size
  return [
    d(13, 14),
    d(61, 291),
    d(0, 17),
    (d(82, 87) + d(312, 317)) / 2,
    d(78, 308),
    d(2, 17),
    d(2, 0),
  ]
}
const weights = [1, 0.85, 0.55, 0.6, 0.4, 0.45, 0.3]
export function delta(a, b) {
  return Math.sqrt(
    a.reduce((sum, v, i) => sum + ((v - b[i]) * weights[i]) ** 2, 0),
  )
}
const average = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t)
const N = 36
export function prepare(frames) {
  if (frames.length < 8 || frames.at(-1).t - frames[0].t < 380)
    throw Error('采样太短，请完整默念一次')
  const filtered = frames.map(({ x }, i) =>
    average(
      x,
      average(frames[i - 1]?.x || x, frames[i + 1]?.x || x, 0.5),
      0.42,
    ),
  )
  const speeds = filtered.map((v, i) => delta(v, filtered[Math.max(0, i - 2)]))
  const peak = Math.max(...speeds)
  if (
    peak < 0.028 ||
    Math.max(...filtered.map((v) => delta(v, filtered[0]))) < 0.055
  )
    throw Error('没有明显口型变化，请放慢并做出完整口型')
  const active = (s) => s >= Math.max(0.012, peak * 0.11)
  let start = Math.max(0, speeds.findIndex(active) - 3)
  let end = Math.min(frames.length - 1, speeds.findLastIndex(active) + 2)
  const duration = frames[end].t - frames[start].t
  if (duration < 240) throw Error('有效动作太短，请放慢一点')
  let j = start
  const path = Array.from({ length: N }, (_, i) => {
    const t = frames[start].t + (duration * i) / (N - 1)
    while (j < end - 1 && frames[j + 1].t < t) j++
    return average(
      filtered[j],
      filtered[j + 1],
      (t - frames[j].t) / Math.max(0.001, frames[j + 1].t - frames[j].t),
    )
  })
  return { duration, path }
}
// Constrained dynamic time warping. Limit prolonged repeats and add a mild pace penalty.
export function distance(a, b) {
  let prev = Array(N + 1).fill(Infinity)
  prev[0] = 0
  for (let i = 1; i <= N; i++) {
    const row = Array(N + 1).fill(Infinity)
    for (let j = Math.max(1, i - 8); j <= Math.min(N, i + 8); j++) {
      // Utterance boundaries vary more than the center of a gesture.
      const w =
        0.25 + 0.75 * Math.min(1, (i + j - 2) / 18, (2 * N - i - j) / 18)
      const cost = w * delta(a.path[i - 1], b.path[j - 1])
      row[j] = cost + Math.min(prev[j - 1], prev[j] + 0.004, row[j - 1] + 0.004)
    }
    prev = row
  }
  return prev[N] / N + 0.013 * Math.abs(Math.log(a.duration / b.duration))
}
export function classify(input, items) {
  const ranked = items
    .filter((p) => p.samples.length === 3)
    .map((p) => {
      const d = p.samples.map((s) => distance(s, input)).sort((a, b) => a - b)
      const [a, b, c] = p.samples
      const spread = [distance(a, b), distance(a, c), distance(b, c)].sort(
        (a, b) => a - b,
      )[1]
      return {
        p,
        score: 0.6 * d[0] + 0.4 * d[1],
        limit: Math.max(0.033, Math.min(0.043, spread * 1.18 + 0.004)),
      }
    })
    .sort((a, b) => a.score - b.score)
  const [first, next] = ranked
  if (!first || first.score > first.limit)
    return { state: 'unknown', ranked: [] }
  const ambiguous =
    next &&
    next.score < next.limit &&
    next.score - first.score < Math.max(0.007, first.score * 0.17)
  return {
    state: ambiguous ? 'ambiguous' : 'match',
    ranked: ranked.filter((r) => r.score <= r.limit).slice(0, 3),
  }
}
export const deepLink = (text) =>
  'codex://new?prompt=' + encodeURIComponent(text)

// Pause at the end only after visible movement followed by a relaxed mouth.
export function settled(frames) {
  if (frames.length < 12) return false
  const last = frames.at(-1)
  if (last.t - frames[0].t < 950 || last.x[0] > 0.04) return false
  let i = frames.length - 1
  while (i >= 0 && last.t - frames[i].t < 620) {
    if (delta(frames[i].x, last.x) > 0.032) return false
    i--
  }
  return (
    i >= 0 && frames.slice(0, i + 1).some((f) => delta(f.x, last.x) > 0.075)
  )
}
