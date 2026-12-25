import test from 'node:test'
import assert from 'node:assert/strict'
import { unzipSync, strFromU8 } from 'fflate'
import { anchors, matrix, locate, resample, motion } from './geometry.mjs'
import { pack, prompts } from './archive.mjs'
const pts = [...anchors, [0, -3], [0, 3], [0, -1], [0, 1], [-16, 0], [16, 0]]
test('camera alignment is invariant to translation, rotation and scaling', () => {
  const transformed = pts.map(([x, y]) => [240 + 1.5 * x - 0.85 * y, 155 + 0.85 * x + 1.5 * y])
  const [a, b, c, d, e, f] = matrix(Array(13).fill(transformed), 6)
  for (let k = 0; k < pts.length; k++) {
    const [x, y] = transformed[k]
    assert.ok(Math.abs(a * x + c * y + e - 47.5 - pts[k][0]) < 1e-5)
    assert.ok(Math.abs(b * x + d * y + f - 47.5 - pts[k][1]) < 1e-5)
  }
})
test('stationary input and time gaps are rejected', () => {
  const samples = Array.from({ length: 31 }, (_, i) => ({
    ms: (i * 1000) / 30,
    p: pts.map(([x, y]) => [x + i, y]),
  }))
  assert.throws(() => resample(samples, 1000), /重录/)
  for (let i = 8; i < 20; i++) samples[i].p[11][1] += 10
  assert.equal(resample(samples, 1000).length, 26)
  assert.throws(() => resample(samples.slice(0, 11).concat(samples.slice(21)), 1000), /中断/)
})
test('a short or complete kit always separates enrollment, validation and test', () => {
  const promptsList = prompts()
  assert.equal(new Set(promptsList.map((z) => z.text)).size, 48)
  for (const [length, counts] of [
    [8, [4, 2, 2]],
    [48, [16, 4, 28]],
  ]) {
    const subset = promptsList.slice(0, length)
    assert.deepEqual(
      ['train', 'valid', 'test'].map((part) => subset.filter((z) => z.part === part).length),
      counts,
    )
  }
})
test('the export contains only declared frames and metadata', () => {
  const input = prompts()
    .slice(0, 3)
    .map((z) => ({ ...z, pixels: new Uint8Array(9216 * 10) }))
  const files = unzipSync(pack(input))
  assert.deepEqual(Object.keys(files), ['001.gray', '002.gray', '003.gray', 'manifest.json'])
  const manifest = JSON.parse(strFromU8(files['manifest.json']))
  assert.equal(manifest.language, 'zh-CN')
  assert.equal(manifest.protocol, 'mochi-codex-48-v1')
  assert.ok(manifest.records.every(r => r.speech_mode === 'silent_self_report'))
  for (const entry of manifest.records) assert.equal(files[entry.file].length, entry.frames * 9216)
})
