'use strict'
const { groups, history, live } = window.UR30
const $ = id => document.getElementById(id)
const el = (tag, text, attrs = {}) => {
  const node = document.createElement(tag)
  if (text != null) node.append(...[].concat(text))
  for (const k in attrs) node.setAttribute(k, attrs[k])
  return node
}
const pct = (v, n = 1) => (v <= -0.5 / 10 ** (n + 2) ? '−' : '') + Math.abs(v * 100).toFixed(n) + '%'
const signed = (v, n = 1) => (v >= 0.5 / 10 ** (n + 2) ? '+' : '') + pct(v, n)
const pts = (v, n = 2) => (v < 0 ? '−' : '+') + Math.abs(v).toFixed(n)
const time = d => Date.parse(d + 'T00:00:00Z')
const mark = (color, kind = 'dot') => el('i', null, { class: kind, style: `background:var(--${color})` })
const table = (node, head, body) => {
  const tr = (cells, tag) => { const r = el('tr'); cells.forEach(c => r.append(el(tag, c))); return r }
  node.replaceChildren(tr(head, 'th'), ...body.map(b => tr(b, 'td')))
}

// 回测在前，模拟账户接在后面。每个交易日一行。
const end = history[history.length - 1]
const row = (r, nav) => ({ d: r[0], t: time(r[0]), nav, w: r.slice(4, 10), gap: r[10], spread: r[11] })
const rows = history.map(r => row(r, r.slice(1, 4)))
live.days.slice(1).forEach(r => rows.push(row(r, [1, 2, 3].map(k => end[k] * r[k]))))
const last = rows[rows.length - 1]
const LINES = [['UR30', 'ur', 2.4], ['1.0 版', 'old', 1.1], ['QQQ', 'qqq', 1.6]]
const ORDER = [0, 2, 1]
const ASSET = { QLD: ['QLD', '纳指，2 倍', 'qld'], QQQM: ['QQQM', '纳指', 'qqqm'], 'BRK-B': ['伯克希尔', 'BRK-B', 'brk'], SGOV: ['SGOV', '短期国债', 'idle'], GLDM: ['GLDM', '黄金', 'idle'], VGIT: ['VGIT', '中期国债', 'idle'], GDE: ['GDE', '美股加黄金', 'gde'], DBMF: ['DBMF', '管理期货', 'dbmf'] }
const GROUP = { QLD: ['QLD（2 倍）', 'qld'], QQQM: ['QQQM', 'qqqm'], 'BRK-B': ['伯克希尔', 'brk'], 现金类: ['闲置资金（SGOV、GLDM、VGIT）', 'idle'], GDE: ['GDE', 'gde'], DBMF: ['DBMF', 'dbmf'] }

// 区间统计：年化按日历天数，回撤从区间起点算。
function stats(view, k) {
  const v = view.map(r => r.nav[k]), n = v.length - 1, years = (view[n].t - view[0].t) / 864e5 / 365.25
  let top = v[0], worst = 0, sum = 0, square = 0
  for (let i = 1; i <= n; i++) {
    top = Math.max(top, v[i]); worst = Math.min(worst, v[i] / top - 1)
    const x = v[i] / v[i - 1] - 1; sum += x; square += x * x
  }
  const total = v[n] / v[0]
  return { total, worst, rate: years > 1.01 ? total ** (1 / years) - 1 : total - 1, vol: Math.sqrt((square - (sum * sum) / n) / (n - 1) * 252) }
}
const PERIODS = [['2000 年 9 月以来，年化收益', 0], ['近 10 年', 10], ['近 5 年', 5], ['近 3 年', 3], ['近 1 年', 1]].map(([name, years]) => {
  const cut = new Date(last.t); cut.setUTCFullYear(cut.getUTCFullYear() - years)
  let from = 0
  if (years) while (rows[from + 1].t <= +cut) from++
  const view = rows.slice(from)
  return { name, years, view, s: LINES.map((_, k) => stats(view, k)) }
})

$('asof').textContent = `截至 ${live.asof} 收盘。`
const age = (Date.now() - Date.parse(live.asof + 'T21:00:00Z')) / 864e5
if (age > 5) { $('stale').hidden = false; $('stale').textContent = `已有 ${Math.floor(age)} 天没有更新。` }
PERIODS.forEach((p, i) => {
  const b = el('button', [el('span', p.name), el('b', pct(p.s[0].rate)), el('span', `QQQ ${pct(p.s[2].rate)}`)], { type: 'button' })
  b.onclick = () => choose(i)
  $('periods').append(b)
})
const now = live.days[live.days.length - 1]
$('paper').textContent = `模拟账户从 ${live.start} 起步，到现在 ${signed(now[1] - 1, 2)}，同期 QQQ ${signed(now[3] - 1, 2)}。`

// 现在的仓位
const s = live.signal, held = Object.keys(ASSET).filter(a => (live.holding[a] || 0) >= 0.0005)
const stock = w => (w.QQQM || 0) + 2 * (w.QLD || 0) + (w['BRK-B'] || 0) + 0.9 * (w.GDE || 0)
const most = Math.max(...rows.map(r => r.w[1] + 2 * r.w[0] + r.w[2] + 0.9 * r.w[4]))
$('exposure').textContent = `折算成股票仓位是 ${pct(stock(live.holding), 0)}，历史最高到过 ${pct(most, 0)}。`
held.forEach(a => {
  const v = live.holding[a], [name, note, color] = ASSET[a]
  $('split').append(el('i', null, { style: `flex:${v};background:var(--${color})` }))
  $('alloc').append(el('div', [el('b', pct(v)), el('span', [mark(color), name]), el('span', note)], { style: `flex:${v} 1 0` }))
})
$('split').setAttribute('aria-label', '仓位：' + held.map(a => `${ASSET[a][0]} ${pct(live.holding[a])}`).join('，'))
const moves = Object.keys(ASSET).map(a => [a, live.holding[a] || 0, live.target[a] || 0]).filter(x => Math.abs(x[1] - x[2]) >= 0.005)
$('drift').textContent = moves.length ? '按最新信号重算会是：' + moves.map(([a, , b]) => `${ASSET[a][0]} ${pct(b)}`).join('，') + '。偏离达到调仓线才会动。' : '和最新信号一致。'
const base = Math.min(0.36 / s.vol, 2)
const formula = (title, terms) => {
  const box = el('div', null, { class: 'terms' })
  terms.forEach(([v, note], i) => {
    if (i) box.append(el('i', i === terms.length - 1 ? '=' : '×'))
    box.append(el('div', [el('b', v), el('span', note)], i === terms.length - 1 ? { class: 'out' } : {}))
  })
  $('formulas').append(el('div', [el('h3', title), box], { class: 'formula' }))
}
formula('纳指拿几倍', [[base.toFixed(2), `波动 ${pct(s.vol, 0)}`], [s.cut.toFixed(2), `利差 ${pts(s.spread)}`], [s.bear ? '0.5' : '1', s.bear ? '在 200 日线下' : '在 200 日线上'], [s.lever.toFixed(2), '倍']])
formula('伯克希尔拿多少', [['40%', '上限'], [s.score.toFixed(2), '贵不贵的评分'], [s.tight ? '1.5' : '0.5', s.tight ? '利率偏紧' : '利率不紧'], [pct(s.brk), s.score * (s.tight ? 1.5 : 0.5) > 1 ? '已到上限' : '占账户']])

// 图
const NS = 'http://www.w3.org/2000/svg'
let W = 800, L = 44, R = 78, view = rows, chosen = 0
const path = p => p.map((q, i) => (i ? 'L' : 'M') + q[0].toFixed(1) + ' ' + q[1].toFixed(1)).join('')
function frame(node, H, label, ticks, y, fmt, opt = {}) {
  W = Math.max(280, Math.round(node.clientWidth)); L = 44; R = opt.right || 8
  const svg = document.createElementNS(NS, 'svg')
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', label)
  const add = (tag, attrs, text) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (text != null) n.textContent = text; svg.append(n); return n }
  ticks.forEach(v => {
    add('line', { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: 'var(--line)' })
    add('text', { x: 0, y: y(v) + 4 }, fmt(v))
  })
  node.replaceChildren(svg)
  if (opt.bars) return { svg, add }
  const t0 = view[0].t, t1 = view[view.length - 1].t, x = t => L + ((t - t0) / (t1 - t0 || 1)) * (W - L - R)
  if (!opt.noDates) {
    const a = view[0].d, b = view[view.length - 1].d, monthly = t1 - t0 < 5e10, marks = []
    for (let k = +a.slice(0, 4); k <= +b.slice(0, 4); k++)
      for (let m = 1; m <= (monthly ? 12 : 1); m++) { const d = `${k}-${String(m).padStart(2, '0')}-01`; if (d >= a && d <= b && x(time(d)) < W - R - 14) marks.push(d) }
    const step = Math.ceil(marks.length / Math.max(3, Math.floor(W / 95)))
    marks.filter((_, i) => i % step === 0).forEach(d => add('text', { x: x(time(d)), y: H - 4, 'text-anchor': 'middle' }, monthly ? d.slice(0, 7) : d.slice(0, 4)))
  }
  return { svg, add, x }
}
function showTip(e, title, lines) {
  const tip = $('tip'); tip.hidden = false
  tip.replaceChildren(el('div', title), ...lines.map(([a, b]) => el('div', [el('span', a), el('span', b)])))
  const left = e.clientX + 16 + tip.offsetWidth > innerWidth - 8 ? e.clientX - 16 - tip.offsetWidth : e.clientX + 16
  tip.style.left = Math.max(8, left) + 'px'; tip.style.top = Math.max(8, e.clientY - tip.offsetHeight - 14) + 'px'
}
function hover(c, H, read) {
  const { svg, add, x } = c, w = W, line = add('line', { y1: 6, y2: H - 22, stroke: 'var(--muted)', visibility: 'hidden' })
  svg.addEventListener('pointermove', e => {
    const box = svg.getBoundingClientRect(), px = ((e.clientX - box.left) / box.width) * w
    let a = 0, b = view.length - 1
    while (b - a > 1) { const m = (a + b) >> 1; x(view[m].t) < px ? (a = m) : (b = m) }
    const i = px - x(view[a].t) < x(view[b].t) - px ? a : b
    line.setAttribute('visibility', 'visible'); line.setAttribute('x1', x(view[i].t)); line.setAttribute('x2', x(view[i].t))
    showTip(e, view[i].d, read(i))
  })
  svg.addEventListener('pointerleave', () => { line.setAttribute('visibility', 'hidden'); $('tip').hidden = true })
}
const small = () => innerWidth <= 640

function drawNav() {
  const H = small() ? 280 : 400, val = r => r.nav.map((v, k) => v / view[0].nav[k]), data = view.map(val), all = data.flat()
  const lo = Math.min(...minmax(all)) * 0.94, hi = Math.max(...minmax(all)) * 1.06
  const y = v => 8 + (1 - Math.log(v / lo) / Math.log(hi / lo)) * (H - 36)
  let ticks = [0.25, 1, 4, 16, 64].filter(v => v > lo && v < hi)
  if (ticks.length < 4) ticks = [0.5, 1, 2, 3, 5, 8, 12].filter(v => v > lo && v < hi)
  if (ticks.length < 3) ticks = [0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.5, 1.75, 2, 2.5].filter(v => v > lo && v < hi)
  const fin = data[data.length - 1]
  const c = frame($('navPlot'), H, '净值：' + ORDER.map(k => `${LINES[k][0]} ${fin[k].toFixed(2)}`).join('，'), ticks, y, v => String(v), { right: 66 })
  ;[1, 2, 0].forEach(k => c.add('path', { d: path(view.map((r, i) => [c.x(r.t), y(data[i][k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': LINES[k][2], 'stroke-linejoin': 'round' }))
  // 线尾写名字，靠太近就往两边让开。
  const ends = [0, 1, 2].map(k => ({ k, y: y(fin[k]) })).sort((a, b) => a.y - b.y)
  for (let i = 1; i < 3; i++) ends[i].y = Math.max(ends[i].y, ends[i - 1].y + 18)
  ends.forEach(e => c.add('text', { x: W - R + 8, y: e.y + 4, class: e.k ? '' : 'end' }, LINES[e.k][0]))
  hover(c, H, i => ORDER.map(k => [LINES[k][0], data[i][k].toFixed(2)]))
}
function minmax(a) { let lo = Infinity, hi = -Infinity; for (const v of a) { if (v < lo) lo = v; if (v > hi) hi = v } return [lo, hi] }
function drawDd() {
  const H = small() ? 130 : 160, top = view[0].nav.slice()
  const data = view.map(r => r.nav.map((v, k) => v / (top[k] = Math.max(top[k], v)) - 1))
  const lo = Math.min(minmax(data.flat())[0], -0.05), step = lo < -0.5 ? 0.4 : lo < -0.25 ? 0.2 : lo < -0.12 ? 0.1 : 0.05, ticks = []
  for (let v = 0; v >= lo; v -= step) ticks.push(v)
  const y = v => 8 + (v / lo) * (H - 36), c = frame($('ddPlot'), H, '回撤', ticks, y, v => pct(v, 0), { right: 66 })
  ;[2, 0].forEach(k => c.add('path', { d: path(view.map((r, i) => [c.x(r.t), y(data[i][k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': k ? 1.2 : 1.6, 'stroke-linejoin': 'round' }))
  hover(c, H, i => [0, 2].map(k => [LINES[k][0], pct(data[i][k])]))
}
function drawWeights() {
  const H = small() ? 240 : 300, y = v => 8 + (1 - v) * (H - 36), c = frame($('weightPlot'), H, '各资产仓位的历史', [0, 0.5, 1], y, v => pct(v, 0))
  const skip = Math.max(1, Math.ceil(view.length / (W * 1.2))), some = view.filter((_, i) => i % skip === 0 || i === view.length - 1)
  const stair = (n, back) => {
    const p = []
    some.forEach((r, i) => { const v = Math.min(1, r.w.slice(0, n).reduce((a, b) => a + b, 0)), next = some[Math.min(i + 1, some.length - 1)].t; p.push([c.x(r.t), y(v)], [c.x(next), y(v)]) })
    return back ? p.reverse() : p
  }
  groups.forEach((g, k) => c.add('path', { d: path([...stair(k + 1), ...stair(k, true)]) + 'Z', fill: `var(--${GROUP[g][1]})`, 'fill-opacity': 0.86 }))
  hover(c, H, i => groups.map((g, k) => [GROUP[g][0].split('（')[0], pct(view[i].w[k])]))
}
// 高于 0 和低于 0 分两色，虚线是门槛。
function drawSides(id, key, ticks, scale, colors, fmt, limit) {
  const H = 220, [a, b] = minmax(view.map(r => scale(r[key]))), pad = (b - a) * 0.06
  const lo = Math.min(a - pad, scale(ticks[0]) * 0.3), hi = Math.max(b + pad, scale(limit || 0.2) * 1.3), y = v => 8 + (1 - (scale(v) - lo) / (hi - lo)) * (H - 36)
  const c = frame($(id), H, `最新 ${fmt(view[view.length - 1][key])}`, ticks.filter(v => scale(v) > lo && scale(v) < hi), y, fmt)
  ;[[1, colors[0]], [-1, colors[1]]].forEach(([sign, color]) => {
    const p = view.map(r => [c.x(r.t), y(sign * r[key] > 0 ? r[key] : 0)])
    c.add('path', { d: path([[c.x(view[0].t), y(0)], ...p, [c.x(view[view.length - 1].t), y(0)]]) + 'Z', fill: `var(--${color})` })
  })
  if (limit) c.add('line', { x1: L, x2: W - R, y1: y(limit), y2: y(limit), stroke: 'var(--ink)', 'stroke-width': 1.2, 'stroke-dasharray': '6 4' })
  hover(c, H, i => [[key === 'spread' ? '利差' : '比中位数', fmt(view[i][key])]])
}

// 每年收益：上一年最后一个交易日到今年最后一个交易日。
const years = []
rows.forEach((r, i) => { const y = r.d.slice(0, 4); if (!years.length || years[years.length - 1].y !== y) years.push({ y, a: Math.max(0, i - 1), b: i }); else years[years.length - 1].b = i })
years.forEach(q => (q.r = [0, 1, 2].map(k => rows[q.b].nav[k] / rows[q.a].nav[k] - 1)))
const won = years.filter(q => q.r[0] > q.r[2]).length, lost = years.filter(q => q.r[0] < 0).length
$('yearNote').textContent = `${years.length} 个年份里，${won} 年跑赢 QQQ，${lost} 年亏钱。2000 年从 9 月起算，${last.d.slice(0, 4)} 年截至 ${live.asof}。`
;[['UR30', 'ur'], ['QQQ', 'qqq']].forEach(([n, c]) => $('yearLegend').append(el('span', [mark(c), n])))
Object.values(GROUP).forEach(([n, c]) => $('weightLegend').append(el('span', [mark(c), n])))
table($('yearTable'), ['', 'UR30', 'QQQ', '相差', '1.0 版'], years.slice().reverse().map(q => [q.y, pct(q.r[0]), pct(q.r[2]), signed(q.r[0] - q.r[2]), pct(q.r[1])]))
function drawYears() {
  const H = small() ? 240 : 300, [a, b] = minmax(years.flatMap(q => [q.r[0], q.r[2]])), lo = a - 0.03, hi = b + 0.03
  const y = v => 8 + (1 - (v - lo) / (hi - lo)) * (H - 36), c = frame($('yearPlot'), H, '每年收益，UR30 和 QQQ', [-0.4, -0.2, 0, 0.2, 0.4, 0.6].filter(v => v > lo && v < hi), y, v => pct(v, 0), { bars: true })
  const band = (W - L - R) / years.length, w = Math.min(14, (band - 2) * 0.4)
  years.forEach((q, i) => {
    const mid = L + band * (i + 0.5)
    ;[[0, mid - w - 1, 'ur'], [2, mid + 1, 'qqq']].forEach(([k, x, color]) => {
      const v = q.r[k], h = Math.abs(y(v) - y(0)), r = Math.min(3, w / 2, h), d = v > 0 ? -1 : 1
      c.add('path', { d: `M${x} ${y(0)}v${d * (h - r)}q0 ${d * r} ${r} ${d * r}h${w - 2 * r}q${r} 0 ${r} ${-d * r}v${-d * (h - r)}z`, fill: `var(--${color})` })
    })
    if (!small() || i % 4 === 0) c.add('text', { x: mid, y: H - 4, 'text-anchor': 'middle' }, small() ? q.y : `’${q.y.slice(2)}`)
    const hit = c.add('rect', { x: mid - band / 2, y: 0, width: band, height: H, fill: 'transparent' })
    hit.addEventListener('pointermove', e => showTip(e, q.y, [['UR30', pct(q.r[0])], ['QQQ', pct(q.r[2])], ['相差', signed(q.r[0] - q.r[2])]]))
    hit.addEventListener('pointerleave', () => ($('tip').hidden = true))
  })
}

table($('trades'), ['日期', '原因', '变动（占账户的百分点）'], live.trades.length
  ? live.trades.slice().reverse().map(t => [t.date, t.reason, Object.entries(t.moves).map(([a, v]) => `${ASSET[a][0]} ${pts(v * 100, 1)}`).join('，')])
  : [['—', '还没有建仓', '']])

function draw() {
  drawNav(); drawDd(); drawWeights()
  drawSides('ratePlot', 'spread', [-2, -1, 0, 1, 2], v => v, ['brk', 'qqq'], v => (Math.abs(v) < 0.005 ? '0' : pts(v, Number.isInteger(v) ? 0 : 2)), 0.5)
  drawSides('gapPlot', 'gap', [-0.5, -0.25, 0, 0.5, 1, 2], v => Math.log(1 + v), ['qqq', 'brk'], v => signed(v, Math.abs(v * 100) % 1 < 1e-9 ? 0 : 1))
  drawYears()
}
function choose(i) {
  chosen = i; const p = PERIODS[i]; view = p.view
  ;[...$('periods').children].forEach((b, k) => b.setAttribute('aria-pressed', String(k === i)))
  $('navTitle').textContent = `投入 1 元，变成多少`
  const t = el('table')
  table(t, ['', p.years === 1 ? '收益' : '年化', '最大回撤', '波动'], ORDER.map(k => [[mark(LINES[k][1], 'key'), LINES[k][0]], pct(p.s[k].rate), pct(p.s[k].worst), pct(p.s[k].vol, 0)]))
  $('compare').replaceChildren(t)
  draw()
}
choose(0)
let width = innerWidth
addEventListener('resize', () => { if (innerWidth !== width) { width = innerWidth; draw() } })
$('theme').onclick = () => {
  const root = document.documentElement, dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches
  root.dataset.theme = dark ? 'light' : 'dark'
  try { localStorage.setItem('ur30-theme', root.dataset.theme) } catch { /* 隐私模式 */ }
}
