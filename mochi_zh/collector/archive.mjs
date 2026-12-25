import { zipSync, strToU8 } from 'fflate'
import practice from '../practice.json' with { type: 'json' }
export function prompts() {
  const all = []
  const add = (part, num) => all.push({ part, text: practice[part][num] })
  add('test', 0)
  add('train', 0)
  add('train', 1)
  add('valid', 0)
  add('test', 1)
  add('train', 2)
  add('train', 3)
  add('valid', 1)
  for (const [part, n] of [
    ['train', 4],
    ['valid', 2],
    ['test', 2],
  ]) {
    for (let i = n; i < practice[part].length; i++) add(part, i)
  }
  return all
}
export function pack(samples) {
  if (!samples.length) throw Error('还没有确认样本。')
  const files = {}
  const records = samples.map(({ part, text, pixels }, i) => {
    const file = String(i + 1).padStart(3, '0') + '.gray'
    files[file] = pixels
    return { part, text, file, frames: pixels.length / 9216 }
  })
  files['manifest.json'] = strToU8(
    JSON.stringify({ format: 'mochi-gray-1', width: 96, height: 96, fps: 25, records }, null, 2),
  )
  return zipSync(files, { level: 1, mtime: new Date(2000, 0, 1) })
}
