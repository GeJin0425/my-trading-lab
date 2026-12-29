'use strict'
const D = window.GR50
const $ = id => document.getElementById(id)
const el = (tag, text, attrs = {}) => {
  const node = document.createElement(tag)
  if (text != null) node.append(...[].concat(text))
  for (const k in attrs) node.setAttribute(k, attrs[k])
  return node
}
const pct = (v, n = 1) => (v <= -0.5 / 10 ** (n + 2) ? '−' : '') + Math.abs(v * 100).toFixed(n) + '%'
const signed = (v, n = 1) => (v >= 0.5 / 10 ** (n + 2) ? '+' : '') + pct(v, n)
const num = (v, n) => (v < 0 ? '−' : '') + Math.abs(v).toFixed(n)
const money = v => Math.round(v).toLocaleString('en-US')
const store = { get(k) { try { return localStorage.getItem(k) } catch { return null } }, set(k, v) { try { localStorage.setItem(k, v) } catch { /* 隐私模式 */ } } }
const KEYS = ['nq', 'sp', 'cy', 'kc', 'hl', 'bond', 'cash']
const FULL = ['纳指 ETF', '标普 ETF', '创业板', '科创50', '价值100', '十年国债', '货币基金']
const LINES = [['GR50', 'gr', 2.6], ['中证红利', 'hlx', 1.5], ['沪深300', 'csi', 1.5], ['标普500', 'spx', 1.5]]
const { signal: s, position: t, china: c, account: acc } = D
const goal = t.weights
const row = (cells, tag = 'td') => el('tr', cells.map(x => el(tag, x)))
const rows = D.days.map(r => ({ d: r[0], nav: r.slice(1, 5), w: r.slice(9, 16), x: r[16] }))
const time = d => Date.parse(d + 'T00:00:00Z')

// 时间范围。起点取那一天或之前最近的一个收盘。
const back = n => {
  const x = new Date(time(D.asof)); x.setUTCFullYear(x.getUTCFullYear() - n)
  const from = x.toISOString().slice(0, 10)
  let i = rows.findIndex(r => r.d > from) - 1
  return Math.max(0, i)
}
const live = rows.findIndex(r => r.d === D.base)
const RANGES = [['全部', 0], ['10 年', back(10)], ['5 年', back(5)], ['3 年', back(3)], ['1 年', back(1)]]
const REVISED = '2024-10-29'
let pick = 0, view = rows, dd = [], base = rows[0].nav

function measure(from) {
  const part = rows.slice(from), first = part[0], last = part[part.length - 1], years = (time(last.d) - time(first.d)) / 864e5 / 365.25, n = part.length - 1
  return LINES.map((_, k) => {
    const total = last.nav[k] / first.nav[k] - 1
    let sum = 0, sq = 0, top = first.nav[k], worst = 0
    for (let i = 1; i < part.length; i++) { const v = part[i].nav[k], r = v / part[i - 1].nav[k] - 1; sum += r; sq += r * r; top = Math.max(top, v); worst = Math.min(worst, v / top - 1) }
    return { total, year: years >= 0.99 ? (1 + total) ** (1 / years) - 1 : null, dd: worst, vol: Math.sqrt((sq - sum * sum / n) / (n - 1)) * Math.sqrt(243) }
  })
}
const ALL = RANGES.map(r => measure(r[1]))
const key = k => el('span', null, { class: 'key', style: `background:var(--${LINES[k][1]})` })
function matrix() {
  const head = el('tr', [el('th', ''), ...RANGES.map(([name], i) => { const b = el('button', name, { type: 'button', 'aria-pressed': i === pick }); b.onclick = () => { pick = i; draw() }; return el('th', b, i === pick ? { class: 'on' } : {}) })])
  $('matrix').replaceChildren(head, ...LINES.map((l, k) => el('tr', [el('td', [key(k), l[0]]), ...ALL.map((m, i) => el('td', k ? pct(m[k].year) : [num(m[0].year * 100, 1), el('small', '%')], i === pick ? { class: 'on' } : {}))])))
}
function score() {
  const since = pick < 0, m = since ? measure(live) : ALL[pick], a = m[0], one = a.year == null, first = view[0].d, last = view[view.length - 1].d
  $('heroLabel').textContent = since ? '上线后累计收益' : pick === 4 ? '近 1 年收益' : pick ? `近 ${RANGES[pick][0]}，年化收益` : '2014 年以来，年化收益'
  $('hero').replaceChildren(num((one ? a.total : a.year) * 100, 1), el('small', '%'))
  $('heroNote').replaceChildren(`1 万元变成 ${money(1e4 * (1 + a.total))} 元，同期中证红利是 ${money(1e4 * (1 + m[1].total))} 元。`, el('br'), `中途最多跌过 ${pct(-a.dd)}，中证红利跌过 ${pct(-m[1].dd)}。`)
  $('stats').replaceChildren(row(['', ...LINES.map((l, k) => [key(k), l[0]])], 'th'),
    row(['最大回撤', ...m.map(x => pct(x.dd))]), row(['波动', ...m.map(x => pct(x.vol))]), row(['收益回撤比', ...m.map(x => one || !x.dd ? '—' : num(x.year / -x.dd, 2))]))
  $('period').replaceChildren(el('span', first), ' 至 ', el('span', last), `，每天一个点，共 ${view.length.toLocaleString('en-US')} 个交易日。${first >= D.base ? '这段是模拟账户。' : last > D.base ? `${D.base} 及以前是回测。` : '全部是回测，以后的收益应打折看。'}${first < REVISED ? '其中价值100 在 2024 年 10 月改版前的走势是按新规则倒推的。' : ''}基准都含分红，标普500 折成人民币。`)
}
if (rows.length - live > 5) { $('since').hidden = false; $('since').onclick = () => { pick = pick < 0 ? 0 : -1; draw() } }
$('account').textContent = acc.invested
  ? `模拟账户从 ${D.base} 起累计 ${signed(acc.nav - 1, 2)}，同期中证红利 ${signed(acc.div - 1, 2)}，沪深300 ${signed(acc.csi - 1, 2)}，标普500 ${signed(acc.spx - 1, 2)}。`
  : `模拟账户从 ${D.next} 开始记录。`
const age = (Date.now() - Date.parse(D.asof + 'T08:00:00Z')) / 864e5
$('account').prepend(`数据截至 A 股 ${D.asof}、美股 ${D.usAsof} 收盘。`)
if (age > 5) $('account').after(el('p', `已有 ${Math.floor(age)} 天没有更新，遇长假属正常。`, { class: 'warn' }))

// 当前仓位
const moved = t.before ? goal.map((v, i) => [FULL[i], t.before[i], v]).filter(x => Math.abs(x[2] - x[1]) >= 0.005) : []
$('change').textContent = (!t.before ? '' : t.changed && moved.length ? '和上个交易日比：' + moved.map(([n, a, b]) => `${n} ${pct(a, 0)} → ${pct(b, 0)}`).join('，') + '。' : '和上个交易日比没有调整。')
  + (D.usAsof >= D.asof ? '' : '今晚美股收盘后可能还会变。')
const us = goal[0] + goal[1]
$('usShare').textContent = pct(us, 0)
$('cnShare').textContent = pct(1 - us, 0)
goal.forEach((v, i) => { if (i === 2 && us >= 0.0005) $('split').append(el('i', null, { class: 'gap' })); if (v >= 0.0005) $('split').append(el('i', null, { style: `flex:${v};background:var(--${KEYS[i]})` })) })
$('split').setAttribute('aria-label', '仓位：' + goal.map((v, i) => `${FULL[i]} ${pct(v)}`).join('，'))
const LOT = 100
function holdings() {
  const text = $('capital').value.replace(/[,，\s]/g, ''), total = Number(text)
  const ok = /^\d+(\.\d+)?$/.test(text) && total >= 1000 && total <= 1e9
  $('capitalError').textContent = ok ? '' : '请输入 1,000 到 10 亿之间的数字'
  if (!ok) return
  store.set('gr50-capital', String(total))
  const p = D.prices
  let left = total
  const body = goal.map((v, i) => {
    const price = p && p[D.assets[i]], n = price ? Math.floor(total * v / price / LOT) * LOT : 0
    left -= n * (price || 0)
    const r = row([[el('span', null, { class: 'dot', style: `background:var(--${KEYS[i]})` }), FULL[i], el('small', D.codes[D.assets[i]])], pct(v), money(total * v), ...(p ? [money(n)] : [])])
    if (v < 0.0005) r.className = 'none'
    return r
  })
  $('holdings').replaceChildren(row(['', '仓位', '金额', ...(p ? ['份数'] : [])], 'th'), ...body)
  $('lots').textContent = p ? `份数按 ${D.asof} 收盘价算，100 份一手，向下取整，约剩 ${money(left)} 元。本金只存在你自己的浏览器里。` : '今天没取到全部现价，暂不显示份数。'
}
$('capital').value = money(store.get('gr50-capital') || 100000)
$('capital').addEventListener('input', holdings)
$('capital').addEventListener('blur', () => { const n = Number($('capital').value.replace(/[,，\s]/g, '')); if (n) $('capital').value = money(n) })
holdings()

// 为什么
const [a1, a2, a3] = s.parts
const step = (name, note, before, now, show) => el('div', [el('p', [name, el('small', note)]), el('b', show), el('u', [...(before > now ? [el('s', null, { style: `width:${before * 50}%` })] : []), el('i', null, { style: `width:${now * 50}%` })])])
$('steps').append(
  step(`QQQ 波动 ${pct(s.vol, 0)}`, `36% ÷ ${pct(s.vol, 0)}${0.36 / s.vol > 2 ? '，最高算 2' : ''}`, a1, a1, a1.toFixed(2)),
  step(`美国利差 ${num(s.spread, 2)}，乘 ${a2.toFixed(2)}`, `2 年期国债 ${s.y2.toFixed(2)}% 减联邦基金利率 ${s.ff.toFixed(2)}%`, a1, a1 * a2, (a1 * a2).toFixed(2)),
  step(s.bear ? 'QQQ 跌破 200 日线，减半' : 'QQQ 没有跌破 200 日线，不减', `现在${s.close < s.ma200 ? '低于' : '高于'}均线 ${pct(Math.abs(s.close / s.ma200 - 1))}。竖线是 1 倍，到这里美国拿满一半`, a1 * a2, s.lever, s.lever.toFixed(2)))
const above = c.gates.filter(v => v > 0).length
;[
  s.lever < 0.995 ? `美股：倍数低于 1，纳指和标普一起减，各拿 25% 的 ${pct(s.lever, 0)}。减下来的钱转进 A 股部分。` : s.lever < 1.995 ? '美股：倍数在 1 和 2 之间，合计拿满 50%，标普正逐步换成纳指。' : '美股：倍数到 2，50% 全拿纳指。',
  ...(t.gap >= 0.01 ? [`美股现在的仓位和算出来的最多差 ${pct(t.gap)}，不到 8 个百分点，所以没动。`] : []),
  `成长：创业板站上 120、200、300 日线中的 ${above} 条${above ? '。' : '，所以创业板和科创50 都不拿。'}`,
  c.state === 0 ? '价值100：红利信号之前涨到位，择时的那一半已经卖出，放在国债和货币基金。' : '价值100：两半都拿着。'
].forEach(x => $('because').append(el('li', x)))

// 触发条件
const alloc = g => `纳指 ${pct(g[0], 0)}、标普 ${pct(g[1], 0)}、A 股部分 ${pct(g[2], 0)}`
const meter = (lo, hi, now, marks, label) => {
  const at = v => Math.max(1, Math.min(99, (v - lo) / (hi - lo) * 100)), m = el('div', null, { class: 'meter', role: 'img', 'aria-label': label })
  marks.forEach(v => m.append(el('u', null, { style: `left:${at(v)}%` })))
  m.append(el('i', null, { style: `left:${at(now)}%` }))
  return m
}
const trigger = (name, when, now, then, bar) => $('triggers').append(el('div', [el('dt', name), el('dd', [when, ...(bar ? [bar] : [])]), el('dd', [el('span', '现在 '), now]), el('dd', [el('span', '之后 '), then])]))
const side = s.close / s.ma200 - 1, span = Math.max(0.06, Math.abs(side) * 1.4)
trigger(s.bear ? 'QQQ 站回 200 日线' : 'QQQ 跌破 200 日线', `连续 3 天收在 ${s.ma200.toFixed(0)} ${s.bear ? '上方' : '下方'}`,
  s.below === s.bear ? `${s.close.toFixed(2)}，${s.bear ? '还差' : '高出'} ${pct(Math.abs(s.bear ? s.ma200 / s.close - 1 : side))}` : `${s.close.toFixed(2)}，已连续 ${s.run} 天`,
  `倍数到 ${s.flipped.toFixed(2)}，${alloc(s.flippedGoal)}`, meter(-span, span, side, [0], `QQQ 离 200 日线 ${signed(side)}`))
const pr = c.price
if (c.state === 0) trigger('价值100 买回另一半', `510880 跌到 ${pr.buy.toFixed(2)} 附近${pr.rebuy ? `，或涨到 ${pr.rebuy.toFixed(2)}` : ''}`, pr.now.toFixed(3), '国债和货币基金换回价值100',
  pr.rebuy ? meter(pr.buy * 0.98, pr.rebuy * 1.02, pr.now, [pr.buy, pr.rebuy], `510880 现价 ${pr.now}，买回价 ${pr.buy.toFixed(2)} 和 ${pr.rebuy.toFixed(2)}`) : null)
else trigger('价值100 卖出一半', '510880 涨到位', pr.now.toFixed(3), '一半价值100 换成国债和货币基金')
trigger('A 股部分月底定仓', `${c.monthEnd} 收盘后重算`, `创业板离 120 日线 ${signed(c.gates[0], 0)}`, above ? '成长和价值100 重新分配' : '成长大概率仍是 0')

$('weightNote').textContent = '每天收盘时各资产占账户的比例，时间范围跟上面选的一样。' + (acc.invested ? '' : `回测最后一天的仓位和“现在的仓位”略有不同，因为相差不到 8 个百分点时不调仓；模拟账户是 ${D.next} 新建仓。`)

// 图表
const NS = 'http://www.w3.org/2000/svg', L = 44
const path = pts => pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('')
function frame(node, H, label, ticks, y, fmt, R = 8) {
  const W = Math.max(280, Math.round(node.clientWidth)), svg = document.createElementNS(NS, 'svg')
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', label)
  const t0 = time(view[0].d), t1 = time(view[view.length - 1].d)
  const x = d => L + (time(d) - t0) / (t1 - t0 || 1) * (W - L - R)
  const add = (tag, attrs, text) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (text != null) n.textContent = text; svg.append(n); return n }
  ticks.forEach(v => { add('line', { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: 'var(--rule)' }); add('text', { x: 0, y: y(v) + 4 }, fmt(v)) })
  const first = view[0].d, final = view[view.length - 1].d, monthly = t1 - t0 < 5e10, marks = []
  for (let k = +first.slice(0, 4); k <= +final.slice(0, 4); k++)
    for (let m = 1; m <= (monthly ? 12 : 1); m++) { const d = `${k}-${String(m).padStart(2, '0')}-01`; if (d >= first && d <= final && x(d) > L + 12 && x(d) < W - R - 16) marks.push(d) }
  const step = Math.ceil(marks.length / Math.max(3, Math.floor(W / 80)))
  marks.filter((_, i) => i % step === 0).forEach(d => add('text', { x: x(d), y: H - 4, 'text-anchor': 'middle' }, d.slice(0, monthly ? 7 : 4)))
  node.replaceChildren(svg)
  return { svg, add, x, W, H, R }
}
// 手指或鼠标滑过时，读数写在图的上方，不挡住曲线。几张图时间轴相同，放在一起传进来，竖线就一起动。
function scrub(...plots) {
  const all = plots.map(([g, read]) => pointer(g, read))
  const at = i => all.forEach(show => show(i))
  plots.forEach(([g], k) => {
    const move = e => at(all[k].find(e))
    g.svg.addEventListener('pointermove', move); g.svg.addEventListener('pointerdown', move)
    g.svg.addEventListener('pointerleave', () => at(-1))
  })
  at(-1)
}
function pointer(g, read) {
  const mark = g.add('line', { y1: 4, y2: g.H - 20, stroke: 'var(--ink)', visibility: 'hidden' }), xs = view.map(r => g.x(r.d))
  const show = i => {
    mark.setAttribute('visibility', i < 0 ? 'hidden' : 'visible')
    if (i >= 0) { mark.setAttribute('x1', xs[i]); mark.setAttribute('x2', xs[i]) }
    read(i < 0 ? view.length - 1 : i)
  }
  show.find = e => {
    const box = g.svg.getBoundingClientRect(), px = (e.clientX - box.left) / box.width * g.W
    let lo = 0, hi = xs.length - 1
    while (lo < hi) { const mid = (lo + hi) >> 1; if (xs[mid] < px) lo = mid + 1; else hi = mid }
    return lo && px - xs[lo - 1] < xs[lo] - px ? lo - 1 : lo
  }
  return show
}
const item = (color, name, value) => el('span', [el('i', null, { style: `background:var(--${color})` }), name + ' ', el('b', value)])
const readNav = i => $('readout').replaceChildren(el('span', view[i].d), ...LINES.map((l, k) => item(l[1], l[0], (view[i].nav[k] / base[k]).toFixed(2))))
const readDd = i => $('ddRead').replaceChildren(el('span', view[i].d), ...LINES.map((l, k) => item(l[1], l[0], pct(dd[i][k]))))
const TAIL = 66 // 右边留给线名
function drawNav() {
  const H = innerWidth > 760 ? 440 : 330, val = r => r.nav.map((v, k) => v / base[k]), all = view.flatMap(val), lo = Math.min(...all) * 0.96, hi = Math.max(...all) * 1.04
  const y = v => 10 + (1 - Math.log(v / lo) / Math.log(hi / lo)) * (H - 36)
  const sets = [[0.25, 0.5, 1, 2, 4, 8, 16, 32], [0.5, 0.75, 1, 1.5, 2, 3, 4, 6], [0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2]].map(set => set.filter(v => v > lo && v < hi))
  const ticks = sets.find(set => set.length > 3) || sets[2]
  const end = val(view[view.length - 1])
  const g = frame($('navPlot'), H, '净值，起点为 1，对数坐标。期末 ' + LINES.map((l, k) => `${l[0]} ${end[k].toFixed(2)}`).join('，'), ticks, y, v => v, TAIL)
  ;[3, 2, 1, 0].forEach(k => g.add('path', { d: path(view.map(r => [g.x(r.d), y(r.nav[k] / base[k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': LINES[k][2], 'stroke-linejoin': 'round' }))
  if (view[view.length - 1].d > D.base && view[0].d < D.base) g.add('line', { x1: g.x(D.base), x2: g.x(D.base), y1: 6, y2: H - 22, stroke: 'var(--warn)', 'stroke-dasharray': '4 4' })
  // 线尾写名字，太近就上下错开
  const tags = LINES.map((l, k) => ({ k, y: y(end[k]) + 4 })).sort((p, q) => p.y - q.y)
  tags.forEach((q, i) => { if (i) q.y = Math.max(q.y, tags[i - 1].y + 17) })
  const over = tags[3].y - (H - 26)
  if (over > 0) tags.forEach((q, i) => { q.y = Math.min(q.y, H - 26 - (3 - i) * 17) })
  tags.forEach(q => g.add('text', { x: g.W - g.R + 8, y: q.y, class: 'end', 'font-weight': q.k ? 400 : 700 }, LINES[q.k][0]))
  return [g, readNav]
}
function drawDd() {
  const H = innerWidth > 760 ? 200 : 160, lo = Math.min(...dd.flat(), -0.05), step = lo < -0.45 ? 0.2 : lo < -0.2 ? 0.1 : 0.05, y = v => 8 + v / lo * (H - 34), ticks = []
  for (let v = 0; v >= lo; v -= step) ticks.push(+v.toFixed(2))
  const g = frame($('ddPlot'), H, '最大回撤：' + LINES.map((l, k) => `${l[0]} ${pct(Math.min(...dd.map(x => x[k])))}`).join('，'), ticks, y, v => pct(v, 0), TAIL)
  g.add('path', { d: path([[L, y(0)], ...view.map((r, i) => [g.x(r.d), y(dd[i][0])]), [g.W - g.R, y(0)]]) + 'Z', fill: 'var(--gr)', 'fill-opacity': 0.14 })
  ;[3, 2, 1, 0].forEach(k => g.add('path', { d: path(view.map((r, i) => [g.x(r.d), y(dd[i][k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': k ? 1 : 1.8, 'stroke-linejoin': 'round' }))
  return [g, readDd]
}
function drawWeights() {
  const H = innerWidth > 760 ? 320 : 280, y = v => 8 + (1 - v) * (H - 34), last = view[view.length - 1]
  const g = frame($('weightPlot'), H, '期末仓位：' + FULL.map((n, i) => `${n} ${pct(last.w[i], 0)}`).join('，'), [0, 0.25, 0.5, 0.75, 1], y, v => pct(v, 0))
  const stair = (f, flip) => {
    const pts = []
    view.forEach((r, i) => { const a = g.x(r.d), b = i + 1 < view.length ? g.x(view[i + 1].d) : g.W - g.R; pts.push([a, y(f(r))], [b, y(f(r))]) })
    return flip ? pts.reverse() : pts
  }
  KEYS.forEach((key, k) => {
    const upto = n => r => Math.min(1, r.w.slice(0, n).reduce((a, b) => a + b, 0))
    g.add('path', { d: path([...stair(upto(k + 1)), ...stair(upto(k), true)]) + 'Z', fill: `var(--${key})` })
  })
  return [g, i => $('weightRead').replaceChildren(el('span', view[i].d), ...FULL.map((n, k) => item(KEYS[k], n, pct(view[i].w[k], 0))))]
}
function drawLever() {
  const H = 170, y = v => 8 + (1 - v / 2.1) * (H - 34)
  const g = frame($('leverPlot'), H, `UR30 倍数，最新 ${s.lever.toFixed(2)}`, [0, 0.5, 1, 1.5, 2], y, v => v)
  g.add('line', { x1: L, x2: g.W - g.R, y1: y(1), y2: y(1), stroke: 'var(--warn)', 'stroke-dasharray': '4 4' })
  g.add('path', { d: path(view.map(r => [g.x(r.d), y(r.x)])), fill: 'none', stroke: 'var(--gr)', 'stroke-width': 1.8, 'stroke-linejoin': 'round' })
  return [g, i => $('leverRead').replaceChildren(el('span', view[i].d), el('span', ['倍数 ', el('b', view[i].x.toFixed(2))]))]
}
let width = 0
function draw() {
  view = rows.slice(pick < 0 ? live : RANGES[pick][1]); base = view[0].nav
  const top = base.slice()
  dd = view.map(r => r.nav.map((v, k) => v / (top[k] = Math.max(top[k], v)) - 1))
  $('since').textContent = pick < 0 ? '看全部' : '只看上线后'
  width = $('navPlot').clientWidth
  matrix(); score(); scrub(drawNav(), drawDd()); scrub(drawWeights(), drawLever())
}
draw()
addEventListener('resize', () => { if ($('navPlot').clientWidth !== width) draw() })

// 每年、每月收益。红涨绿跌，颜色深浅按幅度。
const heat = (v, full, text) => el('td', text, { style: `background:rgba(var(--${v >= 0 ? 'up' : 'down'}),${(Math.min(1, Math.abs(v) / full) * 0.42).toFixed(3)})` })
$('yearTable').replaceChildren(row(['', ...LINES.map(l => l[0])], 'th'), ...D.years.slice().reverse().map(y => el('tr', [el('td', y[0]), ...y.slice(1).map(v => heat(v, 0.4, signed(v)))])))
const beat = k => D.years.filter(y => y[1] > y[k]).length
$('wins').textContent = `${D.years.length} 个年份里，GR50 跑赢中证红利 ${beat(2)} 年、沪深300 ${beat(3)} 年、标普500 ${beat(4)} 年。2014 年从 1 月 15 日起算${D.asof.slice(5) < '12-31' ? `，${D.asof.slice(0, 4)} 年到 ${D.asof.slice(5)}` : ''}。`
const ends = {}
rows.forEach(r => { ends[r.d.slice(0, 7)] = r.nav[0] })
const months = {}
let prior = rows[0].nav[0]
Object.entries(ends).forEach(([m, v]) => { (months[m.slice(0, 4)] ||= [])[+m.slice(5) - 1] = v / prior - 1; prior = v })
$('monthTable').replaceChildren(row(['', ...Array.from({ length: 12 }, (_, i) => i + 1), '全年'], 'th'), ...D.years.slice().reverse().map(([y, v]) => el('tr', [el('td', y), ...Array.from({ length: 12 }, (_, i) => { const x = months[y][i]; return x == null ? el('td', '') : heat(x, 0.12, num(Math.round(x * 100) || 0, 0)) }), heat(v, 0.4, num(Math.round(v * 100), 0))])))

// 调仓记录：调整前后整个账户的比例
const index = new Map(rows.map((r, i) => [r.d, i]))
const bar = w => el('div', w.map((v, i) => v >= 0.003 ? el('i', null, { style: `flex:${v};background:var(--${KEYS[i]})` }) : '').filter(Boolean))
const brief = w => [['纳指', w[0]], ['标普', w[1]], ['成长', w[2] + w[3]], ['价值100', w[4]], ['防守', w[5] + w[6]]].map(([n, v]) => `${n} ${Math.round(v * 100)}`).join('，')
const byDay = new Map()
D.trades.forEach(x => byDay.set(x[0], [...(byDay.get(x[0]) || []), x]))
const logs = [...byDay].reverse()
let open = false
function records() {
  $('log').replaceChildren(...logs.slice(0, open ? logs.length : 8).map(([d, list]) => {
    const i = index.get(d), after = rows[i].w, before = d > D.base && i === live + 1 ? null : i ? rows[i - 1].w : null
    const lever = list.find(x => x[5])
    const why = list.map(x => `${x[1]}：${x[2]}`).join('；') + (lever && lever[5][0] !== lever[5][1] ? `，倍数 ${lever[5][0].toFixed(2)} → ${lever[5][1].toFixed(2)}` : '')
    const bars = el('div', [...(before ? [el('span', '前'), bar(before)] : []), el('span', '后'), bar(after)], { class: 'bars', role: 'img', 'aria-label': (before ? `调整前 ${brief(before)}；` : '') + `调整后 ${brief(after)}` })
    return el('li', [el('time', d, { datetime: d }), el('p', [why, el('span', `调后 ${brief(after)}`)]), bars])
  }))
  $('more').textContent = open ? '只看最近 8 天' : `显示全部 ${logs.length} 天`
}
$('tradeNote').textContent = `一共 ${logs.length} 天有调整，平均每年约 ${Math.round(logs.length / ((time(D.asof) - time(rows[0].d)) / 864e5 / 365.25))} 天。数字是占账户的百分比，${D.base} 及以前是回测。`
$('more').onclick = () => { open = !open; records() }
records()
const root = document.documentElement, label = () => { $('theme').textContent = root.dataset.theme === 'dark' ? '浅色' : '深色' }
$('theme').onclick = () => { root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'; store.set('gr50-theme', root.dataset.theme); label() }
label()
