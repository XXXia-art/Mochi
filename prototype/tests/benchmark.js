import { readdirSync, readFileSync } from 'node:fs'
import { prepare, classify } from '../web/match.js'
const root = process.argv[2]
const data = {}
for (const file of readdirSync(root)
  .filter((f) => f.endsWith('.json'))
  .sort()) {
  const key = file.slice(0, 3)
  data[key] ??= []
  const frames = JSON.parse(readFileSync(root + '/' + file))
    .map((x, i) => ({ x, t: i * 40 }))
    .filter((f) => Array.isArray(f.x))
  try {
    data[key].push(prepare(frames))
  } catch (e) {
    console.log(file, e.message)
    data[key].push(null)
  }
}
for (const [one, two, three, four, other] of [
  ['bba', 'lwa', 'bga', 'lra', 'lba'],
  ['bbw', 'lgw', 'brw', 'lbw', 'bgw'],
])
  for (const names of [
    [one, two],
    [one, two, three, four],
  ]) {
    if (names.some((n) => !data[n])) continue
    const items = names.map((name) => ({
      name,
      samples: data[name].filter(Boolean).slice(0, 3),
    }))
    if (items.some((p) => p.samples.length !== 3))
      throw Error('Invalid enrollment')
    for (const name of [...names, other]) {
      if (!data[name]) continue
      const result = {
        correct: 0,
        wrong: 0,
        reject: 0,
        uncertain: 0,
        failed: 0,
        top: 0,
        listed: 0,
      }
      for (const s of data[name].slice(
        name === other
          ? 0
          : data[name].indexOf(items.find((p) => p.name === name).samples[2]) +
              1,
      )) {
        if (!s) {
          result.failed++
          continue
        }
        const { state, ranked } = classify(s, items)
        if (ranked.some((r) => r.p.name === name)) result.listed++
        if (ranked[0]?.p.name === name) result.top++
        if (state === 'unknown') result.reject++
        else if (state === 'ambiguous') result.uncertain++
        else if (ranked[0].p.name === name) result.correct++
        else result.wrong++
      }
      console.log(names.length, name, JSON.stringify(result))
    }
  }
