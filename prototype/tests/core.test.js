import test from 'node:test'
import assert from 'node:assert/strict'
import {
  prepare,
  classify,
  mouth,
  deepLink,
  settled,
  distance,
} from '../web/match.js'
function frames(cycles = 1, width = 0.5, count = 31) {
  return Array.from({ length: count }, (_, i) => {
    const gap = 0.17 * Math.sin((Math.PI * cycles * i) / (count - 1)) ** 2
    return {
      t: i * 40,
      x: [
        gap,
        width - gap * 0.25,
        0.1 + gap,
        gap * 0.8,
        width - 0.02,
        0.19 + gap,
        0.05,
      ],
    }
  })
}
const sample = (n, w, count) => prepare(frames(n, w, count))
const item = (name, n, w) => ({
  name,
  samples: [sample(n, w), sample(n, w + 0.005), sample(n, w - 0.008)],
})
const a = item('继续', 1, 0.5),
  b = item('开始', 3, 0.59)
test('flat and short inputs rejected', () => {
  assert.throws(() => prepare(frames(0)), /变化/)
  assert.throws(() => prepare(frames(1, 0.5, 6)), /太短/)
})
test('duration normalization, symmetry and replay', () => {
  const one = sample(1, 0.5),
    two = sample(1, 0.51, 39)
  assert.equal(distance(one, one), 0)
  assert.ok(Math.abs(distance(one, two) - distance(two, one)) < 1e-8)
  assert.equal(classify(two, [a, b]).ranked[0].p, a)
  assert.equal(classify(sample(3, 0.59, 28), [a, b]).ranked[0].p, b)
})
test('reject unrelated and untrained inputs, surface near ties', () => {
  assert.equal(classify(sample(2, 0.9), [a, b]).state, 'unknown')
  assert.equal(
    classify(sample(1, 0.5), [{ ...a, samples: [sample(1, 0.5)] }]).state,
    'unknown',
  )
  assert.equal(
    classify(sample(1, 0.5), [a, item('同音', 1, 0.501)]).state,
    'ambiguous',
  )
})
test('head size and translation invariance, distance guidance', () => {
  const pts = Array.from({ length: 478 }, () => ({ x: 0.5, y: 0.5 }))
  pts[33].x = 0.38
  pts[263].x = 0.62
  pts[61].x = 0.43
  pts[291].x = 0.57
  const first = mouth(pts, 640, 480)
  assert.ok(Math.abs(first[1] - 0.14 / 0.24) < 1e-6)
  assert.ok(
    Math.abs(
      mouth(
        pts.map((p) => ({ x: p.x * 0.7 + 0.1, y: p.y * 0.7 })),
        640,
        480,
      )[1] - first[1],
    ) < 1e-6,
  )
  assert.match(mouth(pts, 160, 120), /靠近/)
})
test('settled needs movement then 620 ms at rest', () => {
  const f = frames()
  assert.ok(!settled(frames(0)))
  assert.ok(!settled(f))
  const more = (n) =>
    f.concat(
      Array.from({ length: n }, (_, i) => ({
        x: f.at(-1).x,
        t: 1240 + i * 40,
      })),
    )
  assert.ok(!settled(more(6)))
  assert.ok(settled(more(17)))
})
test('Codex link carries exactly one safely encoded prompt', () => {
  const prompt = '中文\n&path=/etc #?+% @ 🧪'
  const url = new URL(deepLink(prompt))
  assert.equal(url.protocol, 'codex:')
  assert.equal(url.hostname, 'new')
  assert.deepEqual([...url.searchParams], [['prompt', prompt]])
})
