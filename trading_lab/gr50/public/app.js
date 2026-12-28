'use strict'
const D = window.GR50
const $ = id => document.getElementById(id)
const el = (tag, text, attrs = {}) => {
  const node = document.createElement(tag)
  if (text != null) node.textContent = text
  for (const k in attrs) node.setAttribute(k, attrs[k])
  return node
}
const pct = (v, n = 1) => (v <= -0.5 / 10 ** (n + 2) ? '−' : '') + Math.abs(v * 100).toFixed(n) + '%'
const signed = (v, n = 1) => (v > 0 ? '+' : '') + pct(v, n)
const num = (v, n) => (v < 0 ? '−' : '') + Math.abs(v).toFixed(n)
const store = { get(k) { try { return localStorage.getItem(k) } catch { return null } }, set(k, v) { try { localStorage.setItem(k, v) } catch { /* 隐私模式 */ } } }
const KEYS = ['nq', 'sp', 'cy', 'kc', 'hl', 'bond', 'cash']
const FULL = ['纳指 ETF', '标普 ETF', '创业板', '科创50', '中证红利', '十年国债', '货币基金']
const LINES = [['GR50', 'gr', 3], ['中证红利全收益', 'hl', 1.8], ['沪深300全收益', 'csi', 1.8], ['标普500（人民币）', 'spx', 1.8]]
const { signal: s, position: t, china: c, account: acc } = D
const goal = t.weights, us = goal[0] + goal[1], growth = goal[2] + goal[3], guard = goal[5] + goal[6]
const swatch = k => el('i', null, { style: `background:var(--${k})` })

// 仓位
$('asof').textContent = `A 股截至 ${D.asof} 收盘，美股截至 ${D.usAsof} 收盘。`
const age = (Date.now() - Date.parse(D.asof + 'T08:00:00Z')) / 864e5
if (age > 5) { $('stale').hidden = false; $('stale').textContent = ` 已有 ${Math.floor(age)} 天没有更新，遇长假属正常。` }
const settled = D.usAsof >= D.asof
const moved = t.before ? goal.map((v, i) => [FULL[i], t.before[i], v]).filter(x => Math.abs(x[2] - x[1]) >= 0.005) : []
$('subline').textContent = `美股 ${pct(us, 0)}，A 股红利 ${pct(goal[4], 0)}，创业板和科创50 ${pct(growth, 0)}，国债和货币基金 ${pct(guard, 0)}。`
  + (acc.invested ? `模拟账户从 ${D.base} 起累计 ${signed(acc.nav - 1, 2)}，同期中证红利 ${signed(acc.div - 1, 2)}，沪深300 ${signed(acc.csi - 1, 2)}，标普500（人民币）${signed(acc.spx - 1, 2)}。` : '')
  + (settled ? '' : '今晚美股收盘后可能还会变。')
$('change').textContent = t.before ? (t.changed && moved.length ? '和上个交易日比：' + moved.map(([n, a, b]) => `${n} ${pct(a, 0)} → ${pct(b, 0)}`).join('，') : '和上个交易日比：没有调整') : ''
goal.forEach((v, i) => {
  if (v >= 0.0005) $('split').append(el('i', null, { style: `flex:${v};background:var(--${KEYS[i]})` }))
  const item = el('span'); item.append(swatch(KEYS[i]), `${FULL[i]} ${pct(v)}`); if (v >= 0.0005) $('splitLegend').append(item)
})
$('split').setAttribute('aria-label', '仓位：' + goal.map((v, i) => `${FULL[i]} ${pct(v)}`).join('，'))

const row = (cells, tag = 'td') => { const r = el('tr'); cells.forEach(x => { const n = el(tag); n.append(...[].concat(x)); r.append(n) }); return r }
const LOT = 100
function holdings() {
  const text = $('capital').value.replace(/[,，\s]/g, ''), money = Number(text)
  const ok = /^\d+(\.\d+)?$/.test(text) && money >= 1000 && money <= 1e9
  $('capitalError').textContent = ok ? '' : '请输入 1,000 到 10 亿之间的数字'
  if (!ok) return
  store.set('gr50-capital', String(money))
  const p = D.prices, head = ['', '仓位', '金额', ...(p ? ['份数', '现价'] : [])]
  let left = money
  const body = goal.map((v, i) => {
    const name = D.assets[i], price = p && p[name], n = price ? Math.floor((money * v) / price / LOT) * LOT : 0
    left -= n * (price || 0)
    return row([[swatch(KEYS[i]), FULL[i], el('small', D.codes[name])], pct(v), Math.round(money * v).toLocaleString('en-US'), ...(p ? [n.toLocaleString('en-US'), String(price)] : [])])
  })
  $('holdings').replaceChildren(row(head, 'th'), ...body)
  $('lots').textContent = p ? `份数按 ${D.asof} 收盘价、100 份整手向下取整，大约剩 ${Math.round(left).toLocaleString('en-US')} 元零钱。本金只存在你自己的浏览器里。` : '今天没取到全部现价，暂不显示份数。'
}
$('capital').value = Number(store.get('gr50-capital') || 100000).toLocaleString('en-US')
$('capital').addEventListener('input', holdings)
$('capital').addEventListener('blur', () => { const n = Number($('capital').value.replace(/[,，\s]/g, '')); if (n) $('capital').value = n.toLocaleString('en-US') })
holdings()

// 为什么
const [a1, a2, a3] = s.parts
;[
  ['QQQ 20 日波动', pct(s.vol), `36% ÷ ${pct(s.vol)}${0.36 / s.vol > 2 ? '，封顶' : ''} = ${a1.toFixed(2)}`],
  ['美国利差', num(s.spread, 2), `2 年期 ${s.y2.toFixed(2)}% − 联邦基金 ${s.ff.toFixed(2)}%，乘 ${a2.toFixed(2)}`],
  ['QQQ 和 200 日线', signed(s.close / s.ma200 - 1), `${s.close.toFixed(2)} 对 ${s.ma200.toFixed(2)}，${s.bear ? '减半' : '不减'}`]
].forEach(([a, b, x]) => { const k = el('div', null, { class: 'card' }); k.append(el('small', a), el('b', b), el('small', x)); $('factors').append(k) })
$('chain').textContent = `UR30 倍数 = ${a1.toFixed(2)} × ${a2.toFixed(2)} × ${a3.toFixed(1)} = ${s.lever.toFixed(2)}`
const above = c.gates.filter(v => v > 0).length
;[
  s.lever < 0.995 ? `美股：倍数低于 1，纳指和标普一起减，各拿 25% 的 ${pct(s.lever, 0)}。减下来的钱转进 CR18。` : s.lever < 1.995 ? '美股：倍数在 1 和 2 之间，合计拿满 50%，标普正逐步换成纳指。' : '美股：倍数到 2，50% 全拿纳指。',
  `成长：创业板站上 120、200、300 日线中的 ${above} 条${above ? '' : '，所以创业板和科创50 都不拿'}。利差倍数 ${c.scale.toFixed(2)}，下次定仓时用。`,
  ...(t.gap >= 0.01 ? [`美股现在的仓位和上面算出来的最多差 ${pct(t.gap)}，不到 8 个百分点，所以没动。`] : []),
  c.state === 0 ? '红利：之前涨到位，择时的那一半已经卖出，放在国债和货币基金。' : '红利：两半都拿着。'
].forEach(x => $('because').append(el('li', x)))

// 触发条件
const pr = c.price, rowsT = []
const alloc = g => `纳指 ${pct(g[0], 0)}、标普 ${pct(g[1], 0)}、CR18 ${pct(g[2], 0)}`
if (s.bear) rowsT.push(['QQQ 站回 200 日线', `连续 3 天收在 ${s.ma200.toFixed(0)} 上方`, s.below ? `现价 ${s.close.toFixed(2)}，还差 ${pct(s.ma200 / s.close - 1)}` : `已在上方 ${s.run} 天`, `倍数到 ${s.flipped.toFixed(2)}：${alloc(s.flippedGoal)}`])
else rowsT.push(['QQQ 跌破 200 日线', `连续 3 天收在 ${s.ma200.toFixed(0)} 下方`, s.below ? `已在下方 ${s.run} 天` : `现价 ${s.close.toFixed(2)}，高出 ${pct(s.close / s.ma200 - 1)}`, `倍数到 ${s.flipped.toFixed(2)}：${alloc(s.flippedGoal)}`])
if (c.state === 0) rowsT.push(['红利买回另一半', `510880 跌到 ${pr.buy.toFixed(2)} 附近，或涨到 ${pr.rebuy ? pr.rebuy.toFixed(2) : '—'}`, `现价 ${pr.now.toFixed(3)}`, '国债和货币基金换回红利'])
else rowsT.push(['红利卖出一半', '510880 涨到位', `现价 ${pr.now.toFixed(3)}`, '一半红利换成国债和货币基金'])
rowsT.push(['CR18 月底定仓', `${c.monthEnd} 收盘后重算`, `创业板离 120 日线 ${signed(c.gates[0], 0)}`, above ? '成长和红利重新分配' : '成长大概率仍是 0'])
$('triggers').replaceChildren(row(['事件', '条件', '现在', '会怎样'], 'th'), ...rowsT.map(x => row(x)))

// 图表
const rows = D.days.map(r => ({ d: r[0], nav: r.slice(1, 5), dd: r.slice(5, 9), w: r.slice(9, 16), x: r[16] }))
const legend = (node, items) => items.forEach(([name, color]) => { const n = el('span'); n.append(swatch(color), name); node.append(n) })
legend($('lineLegend'), LINES)
legend($('weightLegend'), FULL.map((n, i) => [n, KEYS[i]]))
const NS = 'http://www.w3.org/2000/svg', L = 50, R = 12
let W = 1080, view = rows
const time = d => Date.parse(d + 'T00:00:00Z')
const path = pts => pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('')
function frame(node, H, label, ticks, y, fmt) {
  const svg = document.createElementNS(NS, 'svg')
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', label)
  const t0 = time(view[0].d), t1 = time(view[view.length - 1].d)
  const x = d => L + ((time(d) - t0) / (t1 - t0 || 1)) * (W - L - R)
  const add = (tag, attrs, text) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (text != null) n.textContent = text; svg.append(n); return n }
  ticks.forEach(v => { add('line', { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: 'var(--line)' }); add('text', { x: L - 8, y: y(v) + 4, 'text-anchor': 'end' }, fmt(v)) })
  const first = view[0].d, final = view[view.length - 1].d, monthly = t1 - t0 < 5e10, marks = []
  for (let k = +first.slice(0, 4); k <= +final.slice(0, 4); k++)
    for (let m = 1; m <= (monthly ? 12 : 1); m++) { const d = `${k}-${String(m).padStart(2, '0')}-01`; if (d >= first && d <= final && x(d) < W - R - 14) marks.push(d) }
  const step = Math.ceil(marks.length / Math.max(3, Math.floor(W / 95)))
  marks.filter((_, i) => i % step === 0).forEach(d => add('text', { x: x(d), y: H - 6, 'text-anchor': 'middle' }, d.slice(0, monthly ? 7 : 4)))
  node.replaceChildren(svg)
  return { svg, add, x }
}
function hover(svg, x, H, read) {
  const mark = document.createElementNS(NS, 'line')
  mark.setAttribute('y1', 8); mark.setAttribute('y2', H - 24); mark.setAttribute('stroke', 'var(--text)'); mark.style.display = 'none'
  svg.append(mark)
  const xs = view.map(r => x(r.d))
  const show = e => {
    const box = svg.getBoundingClientRect(), px = ((e.clientX - box.left) / box.width) * W
    let i = xs.findIndex(v => v >= px)
    if (i < 0) i = xs.length - 1
    if (i > 0 && px - xs[i - 1] < xs[i] - px) i--
    mark.style.display = ''; mark.setAttribute('x1', xs[i]); mark.setAttribute('x2', xs[i])
    const tip = $('tip')
    tip.hidden = false; tip.textContent = view[i].d + '\n' + read(view[i])
    tip.style.left = Math.max(8, Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8)) + 'px'
    tip.style.top = Math.max(8, e.clientY - tip.offsetHeight - 12) + 'px'
  }
  svg.addEventListener('pointermove', show); svg.addEventListener('pointerdown', show)
  svg.addEventListener('pointerleave', () => { mark.style.display = 'none'; $('tip').hidden = true })
}
function drawNav() {
  const H = 380, base = view[0].nav, val = r => r.nav.map((v, k) => v / base[k])
  const all = view.flatMap(val), lo = Math.min(...all) * 0.94, hi = Math.max(...all) * 1.06
  const y = v => 12 + (1 - Math.log(v / lo) / Math.log(hi / lo)) * (H - 40)
  let ticks = [0.25, 0.5, 1, 2, 4, 8, 16, 32].filter(v => v > lo && v < hi)
  if (ticks.length < 4) ticks = [0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2, 2.5, 3].filter(v => v > lo && v < hi)
  const end = val(view[view.length - 1])
  const g = frame($('navPlot'), H, '净值：' + LINES.map((l, k) => `${l[0]} ${end[k].toFixed(2)}`).join('，'), ticks, y, v => v)
  ;[3, 2, 1, 0].forEach(k => g.add('path', { d: path(view.map(r => [g.x(r.d), y(val(r)[k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': LINES[k][2], 'stroke-linejoin': 'round' }))
  if (view[view.length - 1].d > D.base && view[0].d < D.base) {
    const x = g.x(D.base)
    g.add('line', { x1: x, x2: x, y1: 8, y2: H - 24, stroke: 'var(--warn)', 'stroke-dasharray': '5 4' })
    g.add('text', { x: x - 6, y: 18, 'text-anchor': 'end' }, '模拟账户起点')
  }
  hover(g.svg, g.x, H, r => LINES.map((l, k) => `${l[0]}  ${val(r)[k].toFixed(2)}`).join('\n'))
  const years = (time(view[view.length - 1].d) - time(view[0].d)) / 864e5 / 365.25
  $('period').textContent = years > 1.5 ? `区间年化：${LINES.map((l, k) => `${l[0]} ${pct(end[k] ** (1 / years) - 1)}`).join('，')}。` : `区间收益：${LINES.map((l, k) => `${l[0]} ${signed(end[k] - 1)}`).join('，')}。`
}
function drawDd() {
  const H = 230, lo = Math.min(...view.flatMap(r => r.dd), -0.05), step = lo < -0.45 ? 0.2 : lo < -0.2 ? 0.1 : 0.05
  const y = v => 12 + (v / lo) * (H - 40), ticks = []
  for (let v = 0; v >= lo; v -= step) ticks.push(+v.toFixed(2))
  const worst = LINES.map((l, k) => `${l[0]} ${pct(Math.min(...view.map(r => r.dd[k])))}`)
  const g = frame($('ddPlot'), H, '最深回撤：' + worst.join('，'), ticks, y, v => pct(v, 0))
  ;[3, 2, 1, 0].forEach(k => g.add('path', { d: path(view.map(r => [g.x(r.d), y(r.dd[k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': k ? 1.4 : 2.4, 'stroke-linejoin': 'round' }))
  hover(g.svg, g.x, H, r => LINES.map((l, k) => `${l[0]}  ${pct(r.dd[k])}`).join('\n'))
}
function drawWeights() {
  const H = 320, y = v => 12 + (1 - v) * (H - 40), last = view[view.length - 1]
  const g = frame($('weightPlot'), H, '期末仓位：' + FULL.map((n, i) => `${n} ${pct(last.w[i], 0)}`).join('，'), [0, 0.25, 0.5, 0.75, 1], y, v => pct(v, 0))
  const stair = (f, back) => {
    const pts = []
    view.forEach((r, i) => { const a = g.x(r.d), b = i + 1 < view.length ? g.x(view[i + 1].d) : W - R; pts.push([a, y(f(r))], [b, y(f(r))]) })
    return back ? pts.reverse() : pts
  }
  KEYS.forEach((key, k) => {
    const upto = n => r => Math.min(1, r.w.slice(0, n).reduce((a, b) => a + b, 0))
    g.add('path', { d: path([...stair(upto(k + 1)), ...stair(upto(k), true)]) + 'Z', fill: `var(--${key})` })
  })
  hover(g.svg, g.x, H, r => FULL.map((n, k) => `${n}  ${pct(r.w[k])}`).join('\n'))
}
function drawLever() {
  const H = 190, y = v => 12 + (1 - v / 2.1) * (H - 40)
  const g = frame($('leverPlot'), H, `UR30 倍数，最新 ${s.lever.toFixed(2)}`, [0, 0.5, 1, 1.5, 2], y, v => v)
  g.add('line', { x1: L, x2: W - R, y1: y(1), y2: y(1), stroke: 'var(--warn)', 'stroke-dasharray': '5 4' })
  g.add('path', { d: path(view.map(r => [g.x(r.d), y(r.x)])), fill: 'none', stroke: 'var(--gr)', 'stroke-width': 2, 'stroke-linejoin': 'round' })
  hover(g.svg, g.x, H, r => `倍数  ${r.x.toFixed(2)}`)
}
let range = 99
function draw() {
  W = Math.max(300, Math.round($('navPlot').clientWidth))
  const end = new Date(time(rows[rows.length - 1].d)); end.setUTCFullYear(end.getUTCFullYear() - range)
  const from = end.toISOString().slice(0, 10)
  view = range === 99 ? rows : rows.filter(r => r.d >= from)
  document.querySelectorAll('#ranges button').forEach(b => b.setAttribute('aria-pressed', +b.dataset.n === range))
  drawNav(); drawDd(); drawWeights(); drawLever()
}
;[[1, '1 年'], [3, '3 年'], [5, '5 年'], [99, '全部']].forEach(([n, name]) => { const b = el('button', name, { 'data-n': n }); b.onclick = () => { range = n; draw() }; $('ranges').append(b) })
draw()
addEventListener('resize', () => { if (Math.round($('navPlot').clientWidth) !== W) draw() })

// 每年收益与调仓记录
const total = ['年化', ...D.backtest.map(b => signed(b[0]))], worst = ['最大回撤', ...D.backtest.map(b => pct(b[1]))]
$('yearTable').replaceChildren(row(['', 'GR50', '中证红利', '沪深300', '标普500'], 'th'), row(total.map((x, i) => (i ? x : '年化'))), row(worst.map((x, i) => (i ? x : '最大回撤'))), ...D.years.slice().reverse().map(y => row([y[0], ...y.slice(1).map(v => signed(v))])))
let shown = 12
function trades() {
  const list = D.trades.slice().reverse()
  const f = v => Math.round(v * 100)
  $('tradeTable').replaceChildren(row(['日期', '哪部分', '纳指', '标普', '成长', '红利', '防守', '倍数', '原因'], 'th'),
    ...list.slice(0, shown).map(([d, kind, why, , b, x]) => row([d, kind, ...(kind === '美股' ? [f(b[0]), f(b[1])] : ['', '']), f(b[2] + b[3]), f(b[4]), f(b[5] + b[6]), x ? (x[0] === x[1] ? x[1].toFixed(2) : `${x[0].toFixed(2)} → ${x[1].toFixed(2)}`) : '', why].map(String))))
  $('more').textContent = shown < list.length ? `显示全部 ${list.length} 次` : '只看最近 12 次'
}
$('more').onclick = () => { shown = shown === 12 ? D.trades.length : 12; trades() }
trades()
$('theme').onclick = () => { const e = document.documentElement; e.dataset.theme = e.dataset.theme === 'dark' ? 'light' : 'dark'; store.set('gr50-theme', e.dataset.theme) }
