import {
  createIcons,
  Video,
  VideoOff,
  ShieldCheck,
  CircleHelp,
  Plus,
  ScanFace,
  Settings2,
  SquarePen,
  Copy,
  Terminal,
  ArrowUpRight,
  X,
  Pencil,
  Play,
  FlaskConical,
  Bug,
  FileText,
  MessageSquare,
  Square,
  Check,
} from 'lucide'
import { prepare, classify, deepLink, settled } from './match.js'
import { start, stop } from './camera.js'
const icons = {
  Video,
  VideoOff,
  ShieldCheck,
  CircleHelp,
  Plus,
  ScanFace,
  Settings2,
  SquarePen,
  Copy,
  Terminal,
  ArrowUpRight,
  X,
  Pencil,
  Play,
  FlaskConical,
  Bug,
  FileText,
  MessageSquare,
  Square,
  Check,
}
const refresh = () => createIcons({ icons })
const $ = (id) => document.getElementById(id)
const key = 'mochi.personal.v1'
const defaults = () =>
  [
    ['继续', '请继续完成上面的任务，并验证结果。', 'play'],
    ['跑测试', '请运行相关测试，说明失败原因并给出修复建议。', 'flask-conical'],
    ['修复问题', '请先定位问题根因，再做最小范围的修复并验证。', 'bug'],
    ['总结一下', '请总结本次修改、验证结果和仍需注意的风险。', 'file-text'],
  ].map(([name, text, icon]) => ({ name, text, icon, samples: [] }))
let items = defaults(),
  persistent = true
function validate(data) {
  if (
    !Array.isArray(data) ||
    data.length > 50 ||
    new Set(data.map((p) => p.name)).size !== data.length
  )
    throw Error()
  return data.map(({ name, text, icon, samples }) => {
    if (
      typeof name !== 'string' ||
      !name.trim() ||
      name.length > 24 ||
      typeof text !== 'string' ||
      !text.trim() ||
      text.length > 2000 ||
      !Array.isArray(samples) ||
      samples.length > 3
    )
      throw Error()
    for (const s of samples) {
      if (
        !Number.isFinite(s.duration) ||
        s.duration < 240 ||
        s.duration > 5500 ||
        !Array.isArray(s.path) ||
        s.path.length !== 36 ||
        !s.path.every(
          (x) =>
            Array.isArray(x) &&
            x.length === 7 &&
            x.every((n) => Number.isFinite(n) && n >= 0 && n < 5),
        )
      )
        throw Error()
    }
    return {
      name,
      text,
      icon: ['play', 'bug', 'flask-conical', 'file-text'].includes(icon)
        ? icon
        : 'message-square',
      samples,
    }
  })
}
try {
  items = validate(JSON.parse(localStorage.getItem(key) ?? 'null') ?? items)
} catch {
  persistent = false
}
let selected = items[0],
  training = true,
  live = false,
  ready = false,
  take = null,
  toastTimer,
  lastValid = 0
const filled = (p) => p.samples.length === 3
const notice = (msg) => ($('notice').textContent = msg)
function toast(msg) {
  clearTimeout(toastTimer)
  $('toast').textContent = msg
  $('toast').hidden = false
  toastTimer = setTimeout(() => ($('toast').hidden = true), 3600)
}
function save() {
  try {
    localStorage.setItem(key, JSON.stringify(items))
    persistent = true
  } catch {
    persistent = false
    toast('无法保存，请在关闭前导出短语')
  }
}
function button(label, handler, style = '', icon) {
  const b = document.createElement('button')
  b.className = style
  b.onclick = handler
  if (icon) {
    b.innerHTML = '<i data-lucide="' + icon + '"></i>'
    b.title = label
    b.ariaLabel = label
  } else b.textContent = label
  return b
}
let quiz = null,
  auto = false
function startQuiz() {
  const full = items.filter(filled)
  if (full.length < 2) {
    notice('自测需要先录满两条不同的短语。')
    return
  }
  mode(false)
  const negatives = [
    '泡泡糖',
    '谢谢你',
    '看电影',
    '小乌龟',
    '一杯水',
    '明天见',
    '大苹果',
    '芝麻开门',
  ]
    .filter((name) => !full.some((p) => p.name === name))
    .slice(0, 2)
    .map((name) => ({ name, other: true }))
  const queue = [...full, ...full, ...negatives]
  for (let i = queue.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[queue[i], queue[j]] = [queue[j], queue[i]]
  }
  quiz = { queue, results: [] }
  render()
}
function score(ranked, state) {
  const expected = quiz.queue.shift(),
    actual = ranked[0]?.p
  const correct = expected.other ? !actual : actual === expected
  const report =
    (expected.other ? '未录入 ' : '') +
    '「' +
    expected.name +
    '」→ ' +
    (actual ? '「' + actual.name + '」' : '未匹配') +
    (state === 'ambiguous' ? '（候选接近）' : '')
  quiz.results.push({ correct, report, actual, other: expected.other })
  if (quiz.queue.length) {
    notice((correct ? '符合预期 · ' : '未通过 · ') + report)
    render()
    return
  }
  const rows = quiz.results
  mode(false)
  const known = rows.filter((r) => !r.other),
    unknown = rows.filter((r) => r.other)
  const summary =
    '已录短语首选命中 ' +
    known.filter((r) => r.correct).length +
    ' / ' +
    known.length +
    '。' +
    (unknown.length
      ? '未录口令误匹配 ' +
        unknown.filter((r) => !r.correct).length +
        ' / ' +
        unknown.length +
        '。'
      : '')
  notice(summary)
  open(
    '自测结果',
    '<strong></strong><ol></ol><p>仅代表本次自测。经常混淆的口令可以换成长度和嘴形更不同的词，再重新录入。</p>',
  )
  body.querySelector('strong').textContent = summary
  for (const row of rows) {
    const li = document.createElement('li')
    li.textContent = row.report
    if (!row.correct) li.className = 'danger'
    body.querySelector('ol').append(li)
  }
}
function mode(train, p = selected) {
  quiz = null
  cancel()
  training = train
  selected = p
  notice('')
  $('results').replaceChildren()
  render()
}
function render() {
  for (const id of ['train', 'recognize', 'quiz']) {
    const active = id === (quiz ? 'quiz' : training ? 'train' : 'recognize')
    $(id).classList.toggle('active', active)
    $(id).setAttribute('aria-pressed', active)
  }
  $('total').textContent = items.length
  $('count').textContent =
    items.filter(filled).length +
    ' 条可识别' +
    (persistent ? '' : ' · 仅本次有效')
  $('items').replaceChildren()
  for (const p of items) {
    const row = document.createElement('div')
    row.className = 'row' + (p === selected && training ? ' selected' : '')
    const label = button('', () => mode(true, p), 'rtext')
    label.innerHTML =
      '<div class="rowhead"><span></span><em></em></div><div class="progress"><b></b><b></b><b></b></div>'
    label.querySelector('span').textContent = p.name
    label.title = '录入「' + p.name + '」 · ' + p.text
    label.querySelector('em').textContent = p.samples.length + ' / 3'
    label
      .querySelectorAll('b')
      .forEach((b, i) => b.classList.toggle('done', i < p.samples.length))
    const quick = button(
      '直接插入「' + p.name + '」',
      () => insert(p),
      'icon',
      p.icon,
    )
    quick.disabled = !!quiz
    row.append(
      quick,
      label,
      button('编辑「' + p.name + '」', () => edit(p), 'bare', 'pencil'),
    )
    $('items').append(row)
  }
  if (!items.length) $('items').textContent = '添加一条你常用的短语开始录入。'
  const count = items.filter(filled).length
  $('target').textContent = training
    ? selected
      ? '默念「' + selected.name + '」'
      : '请先添加短语'
    : '默念已录入的短语'
  $('hint').textContent = training
    ? selected
      ? filled(selected)
        ? '已录完三遍，可切换到唇语输入'
        : '第 ' + (selected.samples.length + 1) + ' / 3 次 · 按住空格或点击录入'
      : '每条短语需录入三遍'
    : count
      ? count === 1
        ? '只有一条，容易误匹配。建议再录一条。'
        : '陌生口型也可能匹配，请核对候选。'
      : '请先将至少一条短语录满三遍'
  if (quiz) {
    $('target').textContent = '默念「' + quiz.queue[0].name + '」'
    $('hint').textContent =
      '自测 ' +
      (quiz.results.length + 1) +
      ' / ' +
      (quiz.results.length + quiz.queue.length) +
      (quiz.queue[0].other ? ' · 测试能否拒绝陌生口令' : ' · 不保存样本')
  }
  controls()
  refresh()
}
function controls() {
  $('record').disabled =
    !take &&
    (!ready || (training ? !selected || filled(selected) : !items.some(filled)))
  $('on').hidden = live
  $('off').hidden = !live
  $('auto').hidden = !live
  $('stage').classList.toggle('live', live)
  $('stage').classList.toggle('recording', !!take)
  $('cue').hidden = !take
  const title = take
    ? '结束采集'
    : training
      ? '开始录入'
      : quiz
        ? '开始自测'
        : '开始识别'
  const label = $('record').querySelector('span')
  if (label.textContent !== title) label.textContent = title
}
function cancel(msg = '') {
  if (take) {
    clearTimeout(take.timer)
    take = null
    notice(msg)
  }
  $('meter').style.width = '0'
  controls()
}
function begin(source) {
  if (take || !ready || $('record').disabled || $('dialog').open) return
  if (performance.now() - lastValid > 500) {
    notice('画面中断，请重新开启摄像头')
    return
  }
  $('results').replaceChildren()
  notice('')
  take = {
    frames: [],
    source,
    begin: performance.now(),
    timer: setTimeout(finish, 5000),
  }
  $('cue').textContent = quiz
    ? '默念「' + quiz.queue[0].name + '」'
    : training
      ? '默念「' + selected.name + '」'
      : '请默念'
  controls()
}
function finish() {
  if (!take) return
  const { frames } = take
  cancel()
  try {
    if (!frames.length || performance.now() - frames.at(-1).t > 450)
      throw Error('有效画面不足，请重新采集')
    const sample = prepare(frames)
    if (training) {
      selected.samples.push(sample)
      save()
      render()
      notice(
        filled(selected)
          ? items.filter(filled).length === 1
            ? '已录满三遍。建议再录一条不同的口令，然后自测。'
            : '已录满三遍。可切换到「自测」或「唇语输入」。'
          : '已记录第 ' +
              selected.samples.length +
              ' 遍，请用相近的速度再来一次。',
      )
    } else {
      const { state, ranked } = classify(sample, items)
      if (quiz) {
        score(ranked, state)
        return
      }
      notice(
        {
          unknown: '没有匹配的短语，请重新默念。',
          ambiguous: '多个口型接近，请核对后选择。',
          match: '请选择短语写入草稿。',
        }[state],
      )
      for (const { p } of ranked) {
        const choice = button(p.name, () => {
          insert(p)
          $('results').replaceChildren()
          notice('已写入草稿，可继续默念。')
        })
        choice.title = p.text
        if (p.name !== p.text) {
          const detail = document.createElement('small')
          detail.textContent = p.text
          choice.append(detail)
        }
        $('results').append(choice)
      }
    }
  } catch (e) {
    notice(e.message)
  }
}
function onFrame(t, x) {
  ready = Array.isArray(x)
  if (ready) {
    if (take) {
      if (t - lastValid > 450) cancel('跟踪中断，本次未保存。')
      else {
        take.frames.push({ t, x })
        if (auto && take.source === 'click' && settled(take.frames)) {
          lastValid = t
          finish()
          return
        }
        $('meter').style.width = Math.min(100, (t - take.begin) / 50) + '%'
      }
    }
    lastValid = t
  } else if (take && t - lastValid > 300)
    cancel('未能持续跟踪嘴唇，本次未保存。')
  const status = ready ? (take ? '采集中' : '已定位嘴唇') : x
  if ($('status').textContent !== status) $('status').textContent = status
  controls()
}
function shutdown(msg = '') {
  live = false
  ready = false
  cancel()
  stop()
  controls()
  $('status').textContent = '摄像头未开启'
  if (msg) notice(msg)
}
$('on').onclick = () => {
  if (!navigator.mediaDevices?.getUserMedia) {
    notice('当前环境不支持摄像头。请下载文件后用新版 Chrome 或 Edge 打开。')
    return
  }
  live = true
  controls()
  notice('')
  $('status').textContent = '正在启动本地模型…'
  start(onFrame, shutdown)
}
$('off').onclick = () => shutdown()
document.addEventListener('visibilitychange', () => {
  if (document.hidden && live) shutdown('切换页面后已关闭摄像头。')
})
window.addEventListener('pagehide', () => shutdown())
window.addEventListener('blur', () => cancel('窗口失焦，已取消采集。'))
$('record').onclick = () => (take ? finish() : begin('click'))
window.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    cancel('已取消采集。')
    return
  }
  if (
    e.code !== 'Space' ||
    e.isComposing ||
    e.ctrlKey ||
    e.altKey ||
    e.metaKey ||
    $('dialog').open ||
    ['TEXTAREA', 'INPUT'].includes(e.target.tagName)
  )
    return
  if (!live || (!take && $('record').disabled)) return
  e.preventDefault()
  if (!e.repeat) begin('key')
})
window.addEventListener('keyup', (e) => {
  if (e.code === 'Space' && take?.source === 'key') {
    e.preventDefault()
    finish()
  }
})
$('quiz').onclick = startQuiz
$('auto').onclick = () => {
  auto = !auto
  $('auto').setAttribute('aria-pressed', auto)
  $('auto').textContent = '闭嘴收尾 · ' + (auto ? '开' : '关')
  toast(auto ? '点击开始后，闭嘴保持约 0.6 秒会自动结束' : '请再次点击结束采集')
}
$('train').onclick = () => mode(true)
$('recognize').onclick = () => mode(false)
const draft = $('draft')
function update() {
  $('length').textContent = Array.from(draft.value).length + ' 字'
  $('copy').disabled = $('codex').disabled = !draft.value.trim()
  $('clear').disabled = !draft.value
}
function insert(p) {
  if (take || quiz) return
  draft.value +=
    (draft.value && !draft.value.endsWith('\n') ? '\n' : '') + p.text
  update()
  draft.scrollTop = draft.scrollHeight
  toast('已插入「' + p.name + '」')
}
draft.oninput = update
$('copy').onclick = async () => {
  try {
    await navigator.clipboard.writeText(draft.value)
    toast('已复制，请粘贴到 Skydive 文本框或当前会话')
  } catch {
    draft.focus()
    draft.select()
    toast('已选中文字，请按 Ctrl+C 或 ⌘C 复制')
  }
}
$('clear').onclick = () => {
  draft.value = ''
  update()
}
$('codex').onclick = () => {
  const url = deepLink(draft.value)
  if (url.length > 7500) {
    toast('草稿较长，请使用复制粘贴')
    return
  }
  if (live) shutdown()
  toast('若没有打开桌面应用，请使用复制粘贴')
  try {
    window.open(url, '_blank', 'noopener,noreferrer')
  } catch {
    toast('未能打开桌面应用，请使用复制粘贴')
  }
}
const modal = $('dialog'),
  body = $('body')
function open(title, markup) {
  cancel()
  $('heading').textContent = title
  body.innerHTML = markup
  if (!modal.open) modal.showModal()
}
$('close').onclick = () => modal.close()
$('help').onclick = () => open('使用指南', $('guide').innerHTML)
$('add').onclick = () => edit(null)
function edit(p) {
  if (!p && items.length >= 50) {
    toast('最多保存 50 条短语')
    return
  }
  open(
    p ? '编辑短语' : '添加短语',
    '<label>默念的口令<input maxlength="24" id="name" placeholder="例如：跑一下"></label><label>写入草稿的文字<textarea id="output" maxlength="2000" rows="4" placeholder="留空时使用口令原文"></textarea></label><p id="error"></p><div class="tools"></div>',
  )
  const bar = body.querySelector('.tools')
  if (!p) {
    const caption = document.createElement('p')
    caption.textContent = 'Skydive 口令示例 · 点选后可修改'
    const suggestions = document.createElement('div')
    suggestions.className = 'tools'
    for (const [cue, output] of [
      ['看这里', '请解释当前屏幕上的内容，只说明，不操作。'],
      ['往下翻', '请在当前文档向下滚动一页，然后停下。'],
      ['找重点', '请总结当前页面最重要的三点。'],
      ['下一步', '请告诉我下一步怎么做，先等我确认。'],
    ])
      suggestions.append(
        button(cue, () => {
          $('name').value = cue
          $('output').value = output
        }),
      )
    bar.before(caption, suggestions)
  }
  if (p) {
    $('name').value = p.name
    $('output').value = p.text
    $('error').textContent = '更改口令会清除该条口型，只改输出文字可保留。'
    bar.append(
      button(
        '删除',
        () => {
          if (confirm('删除此短语和它的全部口型？')) {
            items = items.filter((v) => v !== p)
            save()
            modal.close()
            mode(true, items[0] || null)
          }
        },
        'danger',
      ),
    )
    if (p.samples.length)
      bar.append(
        button('重录', () => {
          if (confirm('清空该短语的口型，重新录入？')) {
            p.samples = []
            save()
            modal.close()
            mode(true, p)
          }
        }),
      )
  }
  bar.append(
    button(
      '保存',
      () => {
        const name = $('name').value.trim(),
          text = $('output').value.trim() || name
        if (!name || items.some((q) => q !== p && q.name === name)) {
          $('error').textContent = '请填写不重复的口令。'
          return
        }
        const entry = p || { icon: 'message-square', samples: [] }
        if (p && name !== p.name && p.samples.length) {
          if (!confirm('已更改口令，确认清除这条的旧口型？')) return
          p.samples = []
        }
        Object.assign(entry, { name, text })
        if (!p) items.unshift(entry)
        save()
        modal.close()
        mode(true, entry)
        document
          .querySelector('.selected')
          ?.scrollIntoView({ block: 'nearest' })
      },
      'primary',
    ),
  )
  $('name').focus()
}
$('settings').onclick = () => {
  open(
    '数据管理',
    '<p>仅在本机浏览器保存短语和口型数值，不保存视频或声音。移动文件、隐私模式或清理浏览器数据可能导致记录丢失。备份含个人特征，请妥善保管。</p><div class="tools"></div><input hidden type="file" id="file" accept=".json"><p id="error"></p>',
  )
  const bar = body.querySelector('.tools')
  bar.append(
    button('导出备份', () => {
      const a = document.createElement('a')
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify(items)], { type: 'application/json' }),
      )
      a.download = 'Mochi.json'
      a.click()
      setTimeout(() => URL.revokeObjectURL(a.href), 3000)
    }),
    button('导入备份', () => $('file').click()),
    button(
      '恢复初始状态',
      () => {
        if (!confirm('清除全部自定义短语、口型和草稿，并恢复默认短语？')) return
        shutdown()
        items = defaults()
        save()
        draft.value = ''
        update()
        modal.close()
        mode(true, items[0])
      },
      'danger',
    ),
  )
  $('file').onchange = async (e) => {
    try {
      const file = e.target.files[0]
      if (!file) return
      if (file.size > 2000000) throw Error()
      const incoming = validate(JSON.parse(await file.text()))
      if (
        confirm('用备份中的 ' + incoming.length + ' 条短语覆盖当前短语和口型？')
      ) {
        items = incoming
        save()
        modal.close()
        mode(true, items[0] || null)
      }
    } catch {
      $('error').textContent = '备份格式错误或文件过大，未导入。'
    }
  }
}
render()
update()
