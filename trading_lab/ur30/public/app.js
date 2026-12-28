'use strict'
const { groups, history, live } = window.UR30
const $ = id => document.getElementById(id)
const el = (tag, text, attrs = {}) => {
  const node = document.createElement(tag)
  if (text != null) node.textContent = text
  for (const k in attrs) node.setAttribute(k, attrs[k])
  return node
}
const pct = (v, n = 1) => (v < 0 ? '−' : '') + Math.abs(v * 100).toFixed(n) + '%'
const signed = (v, n = 1) => (v > 0 ? '+' : '') + pct(v, n)
const pts = v => (v < 0 ? '−' : '+') + Math.abs(v).toFixed(2)
const NAMES = { QQQM: 'QQQM', QLD: 'QLD（2倍）', 'BRK-B': '伯克希尔', 现金类: '现金类', GDE: 'GDE', DBMF: 'DBMF', SGOV: 'SGOV', GLDM: 'GLDM', VGIT: 'VGIT' }
const COLORS = { QLD: 'qld', QQQM: 'qld', 'BRK-B': 'brk', 现金类: 'cash', GDE: 'gde', DBMF: 'dbmf' }

// 回测在前，模拟账户接在后面，净值按最后一个回测点相乘。
const end = history[history.length - 1]
const peak = [1, 2, 3].map(k => end[k] / (1 + end[k + 3]))
history.forEach(r => [1, 2, 3].forEach((k, i) => (peak[i] = Math.max(peak[i], r[k]))))
const rows = history.map(r => ({ d: r[0], nav: r.slice(1, 4), dd: r.slice(4, 7), w: r.slice(7, 13), gap: r[13], spread: r[14] }))
live.days.slice(1).forEach(r => {
  const nav = [1, 2, 3].map(k => end[k] * r[k])
  const dd = nav.map((v, k) => v / (peak[k] = Math.max(peak[k], v)) - 1)
  rows.push({ d: r[0], nav, dd, w: r.slice(4, 10), gap: r[10], spread: r[11] })
})
const LINES = [['UR30', 'ur', 3], ['1.0 版', 'vt', 1.6], ['QQQ', 'qqq', 1.6]]

$('asof').textContent = live.asof
const age = (Date.now() - Date.parse(live.asof + 'T21:00:00Z')) / 864e5
if (age > 5) { $('stale').hidden = false; $('stale').textContent = ` 已有 ${Math.floor(age)} 天没有更新。` }

const last = live.days[live.days.length - 1]
const s = live.signal
;[
  ['模拟账户累计', signed(last[1] - 1, 2), `1.0 版 ${signed(last[2] - 1, 2)}，QQQ ${signed(last[3] - 1, 2)}`],
  ['核心目标倍数', s.lever.toFixed(2) + ' 倍', `波动 ${pct(s.vol)}，利差打 ${(s.cut * 10).toFixed(1)} 折，${s.bear ? '低于 200 日线减半' : '趋势正常'}`],
  ['利率松紧', s.tight ? '偏紧' : '不紧', `2 年期 ${s.y2.toFixed(2)}% − 联邦基金 ${s.ff.toFixed(2)}% = ${pts(s.spread)}`],
  ['伯克希尔目标', pct(s.brk), `评分 ${s.score.toFixed(2)}，${s.tight ? '偏紧乘 1.5' : '不紧减半'}`],
  ['QQQ 相对伯克希尔', signed(s.gap), `比 5 年中位数，分位 ${pct(s.pct5y, 0)}`]
].forEach(([label, value, note]) => {
  const c = el('div', null, { class: 'card' })
  c.append(el('small', label), el('b', value), el('small', note))
  $('cards').append(c)
})

function table(node, head, body) {
  const tr = (cells, tag) => { const r = el('tr'); cells.forEach(c => r.append(el(tag, c))); return r }
  node.replaceChildren(tr(head, 'th'), ...body.map(b => tr(b, 'td')))
}
const assets = ['QQQM', 'QLD', 'BRK-B', 'SGOV', 'GLDM', 'VGIT', 'GDE', 'DBMF'].filter(a => live.holding[a] || live.target[a])
table($('holdings'), ['', ...assets.map(a => NAMES[a])], [
  ['当前持仓', ...assets.map(a => pct(live.holding[a] || 0))],
  ['最新信号目标', ...assets.map(a => pct(live.target[a] || 0))]
])
$('plan').textContent = live.days.length === 1
  ? '模拟账户从现金起步，下一交易日收盘按目标建仓。'
  : '目标由最新收盘算出。核心倍数偏离 20% 以上，或月初模块偏离 3 个百分点以上，才会在下一交易日收盘调整。'
table($('trades'), ['日期', '原因', '变动（百分点）'], live.trades.length
  ? live.trades.slice().reverse().map(t => [t.date, t.reason, Object.entries(t.moves).map(([a, v]) => `${NAMES[a]} ${v > 0 ? '+' : '−'}${Math.abs(v * 100).toFixed(1)}`).join('，')])
  : [['—', '尚未建仓', '']])

const legend = (node, items) => items.forEach(([name, color, op = 1]) => {
  const sp = el('span')
  sp.append(el('i', null, { style: `background:var(--${color});opacity:${op}` }), name)
  node.append(sp)
})
legend($('lineLegend'), LINES)
$('lineLegend').querySelectorAll('i').forEach(i => (i.style.opacity = 1))
legend($('weightLegend'), groups.map(g => [NAMES[g], COLORS[g], g === 'QQQM' ? 0.45 : 1]))

const NS = 'http://www.w3.org/2000/svg'
const L = 52, R = 12
let W = 1080
const time = d => Date.parse(d + 'T00:00:00Z')
let view = rows

function frame(node, H, label, ticks, y, fmt) {
  const svg = document.createElementNS(NS, 'svg')
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`)
  svg.setAttribute('role', 'img')
  svg.setAttribute('aria-label', label)
  const t0 = time(view[0].d), t1 = time(view[view.length - 1].d)
  const x = d => L + ((time(d) - t0) / (t1 - t0 || 1)) * (W - L - R)
  const add = (tag, attrs, text) => {
    const n = document.createElementNS(NS, tag)
    for (const k in attrs) n.setAttribute(k, attrs[k])
    if (text != null) n.textContent = text
    svg.append(n)
    return n
  }
  ticks.forEach(v => {
    add('line', { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: 'var(--line)' })
    add('text', { x: L - 8, y: y(v) + 4, 'text-anchor': 'end' }, fmt(v))
  })
  // 一年以内按月标，其余按年标，数量随宽度变化。
  const first = view[0].d, final = view[view.length - 1].d, monthly = t1 - t0 < 5e10
  const marks = []
  for (let k = +first.slice(0, 4); k <= +final.slice(0, 4); k++)
    for (let m = 1; m <= (monthly ? 12 : 1); m++) {
      const d = `${k}-${String(m).padStart(2, '0')}-01`
      if (d >= first && d <= final && x(d) < W - R - 14) marks.push(d)
    }
  const step = Math.ceil(marks.length / Math.max(3, Math.floor(W / 95)))
  marks.filter((_, i) => i % step === 0).forEach(d => add('text', { x: x(d), y: H - 6, 'text-anchor': 'middle' }, d.slice(0, monthly ? 7 : 4)))
  node.replaceChildren(svg)
  return { svg, add, x }
}
function hover(svg, x, H, read) {
  const mark = document.createElementNS(NS, 'line')
  mark.setAttribute('y1', 8); mark.setAttribute('y2', H - 24); mark.setAttribute('stroke', 'var(--muted)')
  mark.style.display = 'none'
  svg.append(mark)
  const xs = view.map(r => x(r.d))
  svg.addEventListener('pointermove', e => {
    const box = svg.getBoundingClientRect(), px = ((e.clientX - box.left) / box.width) * W
    let i = xs.findIndex(v => v >= px)
    if (i < 0) i = xs.length - 1
    if (i > 0 && px - xs[i - 1] < xs[i] - px) i--
    mark.style.display = ''; mark.setAttribute('x1', xs[i]); mark.setAttribute('x2', xs[i])
    const tip = $('tip')
    tip.hidden = false; tip.textContent = view[i].d + '\n' + read(view[i])
    tip.style.left = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8) + 'px'
    tip.style.top = Math.max(8, e.clientY - tip.offsetHeight - 12) + 'px'
  })
  svg.addEventListener('pointerleave', () => { mark.style.display = 'none'; $('tip').hidden = true })
}
const path = pts => pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('')

function drawNav() {
  const H = 380, base = view[0].nav
  const val = r => r.nav.map((v, k) => v / base[k])
  const all = view.flatMap(val), lo = Math.min(...all) * 0.94, hi = Math.max(...all) * 1.06
  const y = v => 12 + (1 - Math.log(v / lo) / Math.log(hi / lo)) * (H - 40)
  let ticks = [0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128].filter(v => v > lo && v < hi)
  if (ticks.length < 4) ticks = [0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2, 2.5, 3].filter(v => v > lo && v < hi)
  const c = frame($('navPlot'), H, `净值：UR30 ${val(view[view.length - 1])[0].toFixed(2)}，1.0 版 ${val(view[view.length - 1])[1].toFixed(2)}，QQQ ${val(view[view.length - 1])[2].toFixed(2)}`, ticks, y, v => v)
  ;[2, 1, 0].forEach(k => c.add('path', { d: path(view.map(r => [c.x(r.d), y(val(r)[k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': LINES[k][2], 'stroke-linejoin': 'round' }))
  if (view[view.length - 1].d > live.start) {
    c.add('line', { x1: c.x(live.start), x2: c.x(live.start), y1: 8, y2: H - 24, stroke: 'var(--warn)', 'stroke-dasharray': '5 4' })
    c.add('text', { x: c.x(live.start) - 6, y: 18, 'text-anchor': 'end' }, '模拟账户起点')
  }
  hover(c.svg, c.x, H, r => LINES.map((l, k) => `${l[0]}  ${val(r)[k].toFixed(2)}`).join('\n'))
  const years = (time(view[view.length - 1].d) - time(view[0].d)) / 864e5 / 365.25
  const end = val(view[view.length - 1])
  $('period').textContent = years > 1.5 ? ` 区间年化：${LINES.map((l, k) => `${l[0]} ${pct(end[k] ** (1 / years) - 1)}`).join('，')}。` : ` 区间收益：${LINES.map((l, k) => `${l[0]} ${signed(end[k] - 1)}`).join('，')}。`
}
function drawDd() {
  const H = 240, lo = Math.min(...view.flatMap(r => r.dd), -0.05), step = lo < -0.45 ? 0.2 : lo < -0.2 ? 0.1 : 0.05
  const y = v => 12 + (v / lo) * (H - 40), ticks = []
  for (let v = 0; v >= lo; v -= step) ticks.push(+v.toFixed(2))
  const c = frame($('ddPlot'), H, '回撤曲线', ticks, y, v => pct(v, 0))
  ;[2, 1, 0].forEach(k => c.add('path', { d: path(view.map(r => [c.x(r.d), y(r.dd[k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': k ? 1.4 : 2.4, 'stroke-linejoin': 'round' }))
  hover(c.svg, c.x, H, r => LINES.map((l, k) => `${l[0]}  ${pct(r.dd[k])}`).join('\n'))
}
function drawWeights() {
  const H = 300, y = v => 12 + (1 - v) * (H - 40)
  const c = frame($('weightPlot'), H, '各资产仓位变动', [0, 0.25, 0.5, 0.75, 1], y, v => pct(v, 0))
  const stair = (f, back) => {
    const pts = []
    view.forEach((r, i) => { const a = c.x(r.d), b = i + 1 < view.length ? c.x(view[i + 1].d) : W - R; pts.push([a, y(f(r))], [b, y(f(r))]) })
    return back ? pts.reverse() : pts
  }
  groups.forEach((g, k) => {
    const upto = n => r => Math.min(1, r.w.slice(0, n).reduce((a, b) => a + b, 0))
    c.add('path', { d: path([...stair(upto(k + 1)), ...stair(upto(k), true)]) + 'Z', fill: `var(--${COLORS[g]})`, 'fill-opacity': g === 'QQQM' ? 0.45 : 1 })
  })
  hover(c.svg, c.x, H, r => groups.map((g, k) => `${NAMES[g]}  ${pct(r.w[k])}`).join('\n'))
}
function drawGap() {
  const H = 260, data = view, f = v => Math.log(1 + v)
  const lo = Math.min(f(-0.15), ...data.map(r => f(r.gap))) * 1.08, hi = Math.max(f(0.2), ...data.map(r => f(r.gap))) * 1.08
  const y = v => 12 + (1 - (f(v) - lo) / (hi - lo)) * (H - 40)
  const c = frame($('gapPlot'), H, `QQQ 相对伯克希尔比 5 年中位数 ${signed(s.gap)}`, [-0.5, -0.25, 0, 0.25, 0.5, 1, 2].filter(v => f(v) > lo && f(v) < hi), y, v => signed(v, 0))
  ;[[1, 'qld'], [-1, 'brk']].forEach(([sign, color]) => {
    const pts = data.map(r => [c.x(r.d), y(sign * r.gap > 0 ? r.gap : 0)])
    c.add('path', { d: path([[c.x(data[0].d), y(0)], ...pts, [c.x(data[data.length - 1].d), y(0)]]) + 'Z', fill: `var(--${color})` })
  })
  hover(c.svg, c.x, H, r => signed(r.gap))
}
function drawRates() {
  const H = 260, all = view.map(r => r.spread)
  const lo = Math.min(-0.5, ...all) * 1.08, hi = Math.max(1, ...all) * 1.08
  const y = v => 12 + (1 - (v - lo) / (hi - lo)) * (H - 40), end = s.spread
  const c = frame($('ratePlot'), H, `2 年期减联邦基金利率，最新 ${pts(end)} 个百分点`, [-2, -1, 0, 1, 2].filter(v => v > lo && v < hi), y, v => (v ? pts(v).slice(0, 2) : '0'))
  ;[[1, 'brk'], [-1, 'qqq']].forEach(([sign, color]) => {
    const pts2 = view.map(r => [c.x(r.d), y(sign * r.spread > 0 ? r.spread : 0)])
    c.add('path', { d: path([[c.x(view[0].d), y(0)], ...pts2, [c.x(view[view.length - 1].d), y(0)]]) + 'Z', fill: `var(--${color})` })
  })
  c.add('line', { x1: L, x2: W - R, y1: y(0.5), y2: y(0.5), stroke: 'var(--text)', 'stroke-dasharray': '6 4' })
  hover(c.svg, c.x, H, r => pts(r.spread))
}
const RANGES = [['全部', 99], ['10 年', 10], ['5 年', 5], ['1 年', 1]]
let range = 99
function setRange(n) {
  range = n
  W = Math.max(280, Math.round($('navPlot').clientWidth))
  const cut = new Date(time(rows[rows.length - 1].d)); cut.setUTCFullYear(cut.getUTCFullYear() - n)
  view = rows.filter(r => time(r.d) >= cut)
  $('ranges').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.n === n)))
  drawNav(); drawDd(); drawWeights(); drawRates(); drawGap()
}
RANGES.forEach(([name, n]) => { const b = el('button', name, { type: 'button', 'data-n': n }); b.onclick = () => setRange(n); $('ranges').append(b) })
setRange(range)
addEventListener('resize', () => { if (Math.round($('navPlot').clientWidth) !== W) setRange(range) })
$('theme').onclick = () => {
  const t = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light'
  document.documentElement.dataset.theme = t
  try { localStorage.setItem('ur30-theme', t) } catch {}
}
