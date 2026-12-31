'use strict'
const { history, live } = window.UR30
const $ = id => document.getElementById(id)
const el = (tag, text, attrs = {}) => {
  const node = document.createElement(tag)
  if (text != null) node.append(...[].concat(text))
  for (const k in attrs) node.setAttribute(k, attrs[k])
  return node
}
const num = (v, n) => (v < 0 ? '−' : '') + Math.abs(v).toFixed(n)
const pct = (v, n = 1) => (v <= -0.5 / 10 ** (n + 2) ? '−' : '') + Math.abs(v * 100).toFixed(n) + '%'
const signed = (v, n = 1) => (v >= 0.5 / 10 ** (n + 2) ? '+' : '') + pct(v, n)
const money = v => Math.round(v).toLocaleString('en-US')
const time = d => Date.parse(d + 'T00:00:00Z')
const row = (cells, tag = 'td') => el('tr', cells.map(x => el(tag, x)))
const extent = a => { let lo = Infinity, hi = -Infinity; for (const v of a) { if (v < lo) lo = v; if (v > hi) hi = v } return [lo, hi] }

// 回测在前，模拟账户接在后面，每个交易日一行。净值依次是 UR30、QQQ、伯克希尔、上一版。
const end = history[history.length - 1]
const parse = (r, nav) => ({ d: r[0], t: time(r[0]), nav, w: r.slice(5, 11), gap: r[11], spread: r[12] })
const rows = history.map(r => parse(r, r.slice(1, 5)))
live.days.slice(1).forEach(r => rows.push(parse(r, [1, 2, 3, 4].map(k => end[k] * r[k]))))
const LINES = [['UR30', 'ur', 2.6], ['QQQ', 'nq', 1.5], ['伯克希尔', 'brk', 1.5]], NAMES = [...LINES.map(l => l[0]), '上一版']
const ASSET = { QQQM: ['QQQM', '纳指', 'qqqm'], QLD: ['QLD', '2 倍纳指', 'qld'], 'BRK-B': ['伯克希尔', 'BRK-B', 'brk'], SGOV: ['SGOV', '短期国债', 'idle'], GLDM: ['GLDM', '黄金', 'idle'], VGIT: ['VGIT', '中期国债', 'idle'], GDE: ['GDE', '美股加黄金', 'gde'], DBMF: ['DBMF', '管理期货', 'dbmf'] }

// 扭索纹：美元和国债券上的雕刻花纹。同一条波浪线转着相位画很多遍，交织成网。
{
  const lace = (R, a, n, count) => {
    for (let k = 0; k < count; k++) {
      let d = ''
      for (let i = 0; i <= 900; i++) {
        const q = i / 900 * 2 * Math.PI, r = R + a * Math.sin(n * q + k / count * 2 * Math.PI) * (0.72 + 0.28 * Math.cos(12 * q))
        d += (i ? 'L' : 'M') + (r * Math.cos(q)).toFixed(1) + ' ' + (r * Math.sin(q)).toFixed(1)
      }
      const p = document.createElementNS('http://www.w3.org/2000/svg', 'path')
      p.setAttribute('d', d + 'Z'); $('lace').append(p)
    }
  }
  lace(428, 58, 36, 14); lace(318, 50, 24, 14); lace(218, 48, 24, 14); lace(118, 46, 12, 14)
}

// 时间范围。起点取那一天或之前最近的一个收盘，回撤从区间起点算。
const back = n => { const x = new Date(time(live.asof)); x.setUTCFullYear(x.getUTCFullYear() - n); return Math.max(0, rows.findIndex(r => r.t > +x) - 1) }
const RANGES = [['全部', 0], ['10 年', back(10)], ['5 年', back(5)], ['3 年', back(3)], ['1 年', back(1)]]
const measure = from => {
  const part = rows.slice(from), first = part[0], last = part[part.length - 1], years = (last.t - first.t) / 864e5 / 365.25, n = part.length - 1
  return NAMES.map((_, k) => {
    const total = last.nav[k] / first.nav[k] - 1
    let sum = 0, sq = 0, top = first.nav[k], worst = 0
    for (let i = 1; i <= n; i++) { const v = part[i].nav[k], r = v / part[i - 1].nav[k] - 1; sum += r; sq += r * r; top = Math.max(top, v); worst = Math.min(worst, v / top - 1) }
    return { total, year: years > 1.01 ? (1 + total) ** (1 / years) - 1 : total, dd: worst, vol: Math.sqrt((sq - sum * sum / n) / (n - 1) * 252) }
  })
}
const ALL = RANGES.map(r => measure(r[1]))
let pick = 0, view = rows, dd = [], base = rows[0].nav
const key = k => el('span', null, k < 3 ? { class: 'key', style: `background:var(--${LINES[k][1]})` } : { class: 'key none' })
const calm = matchMedia('(prefers-reduced-motion: reduce)')
let shownRate = null, rolling = 0
function roll(to) { // 换时间范围时，大数字滚过去
  const write = v => { const text = num(v, 1); $('hero').className = text.length > 4 ? 'hero long' : 'hero'; $('hero').replaceChildren(text, el('small', '%')) }, from = shownRate, start = performance.now()
  cancelAnimationFrame(rolling); shownRate = to
  if (from == null || calm.matches) return write(to)
  const tick = t => { const p = Math.min(1, (t - start) / 420), e = 1 - (1 - p) ** 3; write(from + (to - from) * e); if (p < 1) rolling = requestAnimationFrame(tick) }
  rolling = requestAnimationFrame(tick)
}
function lead() {
  const m = ALL[pick], a = m[0], name = RANGES[pick][0], first = view[0].d, last = view[view.length - 1].d
  $('matrix').replaceChildren(
    el('tr', [el('th', ''), ...RANGES.map(([text], i) => { const b = el('button', text, { type: 'button', 'aria-pressed': i === pick }); b.onclick = () => { pick = i; draw() }; return el('th', b, i === pick ? { class: 'on' } : {}) })]),
    ...NAMES.map((text, k) => el('tr', [el('td', [key(k), text]), ...ALL.map((x, i) => el('td', k ? pct(x[k].year) : [num(x[0].year * 100, 1), el('small', '%')], i === pick ? { class: 'on' } : {}))])))
  $('heroLabel').textContent = pick === 0 ? '2000 年 9 月以来，年化收益' : pick === 4 ? '近 1 年收益' : `近 ${name}，年化收益`
  roll(a.year * 100)
  $('heroNote').replaceChildren(`1 万美元变成 ${money(1e4 * (1 + a.total))}，同期 QQQ 是 ${money(1e4 * (1 + m[1].total))}。`, el('br'), `中途最多跌过 ${pct(-a.dd)}，QQQ 跌过 ${pct(-m[1].dd)}。`)
  $('stats').replaceChildren(row(['', ...NAMES.map((t, k) => [key(k), t])], 'th'),
    row(['最大回撤', ...m.map(x => pct(x.dd))]), row(['波动', ...m.map(x => pct(x.vol))]), row(['收益回撤比', ...m.map(x => pick === 4 ? '—' : num(x.year / -x.dd, 2))]))
  $('period').replaceChildren(el('span', first), ' 至 ', el('span', last), el('br'), `每天一个点，共 ${view.length.toLocaleString('en-US')} 个交易日。${live.start} 及以前是回测，以后的收益应打折看。都含分红，未计税。`)
}

// 现在的仓位
const s = live.signal, hold = a => live.holding[a] || 0, now = live.days[live.days.length - 1]
const age = (Date.now() - Date.parse(live.asof + 'T21:00:00Z')) / 864e5
$('account').textContent = `截至 ${live.asof} 收盘。模拟账户从 ${live.start} 起 ${signed(now[1] - 1, 2)}，同期 QQQ ${signed(now[2] - 1, 2)}。`
if (age > 5) $('account').after(el('p', `已有 ${Math.floor(age)} 天没有更新，遇长假属正常。`, { class: 'warn' }))
// 权益仓位：QLD 按两倍算，GDE 里九成是标普。各项先取一位小数再相加，页面上的数字才加得起来
const equity = [now[6] + 2 * now[5], now[7], 0.9 * now[9]].map(v => Math.round(v * 1000) / 1000)
$('equityNow').textContent = pct(equity[0] + equity[1] + equity[2])
;['nqNow', 'brkNow', 'spNow'].forEach((id, i) => { $(id).textContent = pct(equity[i]) })
$('exposure').textContent = '权益仓位是三项敞口相加。QLD 按两倍算，所以会超过 100%；标普敞口来自 GDE，它九成是标普。'
// QQQM 和 QLD 轮流用，没拿也写出 0；黄金和中期国债只在拿着时列出，平时用一句话交代
const used = a => hold(a) >= 0.0005 || live.target[a] >= 0.0005, shown = Object.keys(ASSET).filter(a => a === 'QQQM' || a === 'QLD' || used(a)), spare = ['GLDM', 'VGIT'].filter(a => !used(a))
const BAND = { QQQM: '纳指', QLD: '2 倍纳指', 'BRK-B': '伯克希尔', SGOV: '短债', GLDM: '黄金', VGIT: '中期债' }
shown.forEach(a => { if (hold(a) >= 0.0005) $('split').append(el('i', el('span', [(BAND[a] || a) + ' ', el('b', pct(hold(a), 0))]), { class: ASSET[a][2], style: `flex:${hold(a)} 0 0;background:var(--${ASSET[a][2]})` })) })
// 色块够宽才写名字
const names = () => $('split').querySelectorAll('span').forEach(x => { x.style.visibility = x.offsetLeft + x.offsetWidth + 6 > x.parentNode.clientWidth ? 'hidden' : '' })
if (spare.length) $('holdings').after(el('p', `闲置资金有时会换一部分到 ${spare.map(a => `${a}（${ASSET[a][1]}）`).join('或 ')}，现在是 0。`, { class: 'note' }))
$('split').setAttribute('aria-label', '仓位：' + shown.map(a => `${ASSET[a][0]} ${pct(hold(a))}`).join('，'))
$('holdings').replaceChildren(row(['', '现在', '最新信号'], 'th'), ...shown.map(a => { const line = row([[el('span', null, { class: 'dot', style: `background:var(--${ASSET[a][2]})` }), ASSET[a][0], el('small', ASSET[a][1])], pct(hold(a)), pct(live.target[a] || 0)]); if (!used(a)) line.className = 'zero'; return line }))
const raw = Math.min(0.36 / s.vol, 2)
const formula = (title, note, terms) => {
  const box = el('div', null, { class: 'terms' })
  terms.forEach(([v, text], i) => { const out = i === terms.length - 1; if (i) box.append(el('i', out ? '=' : '×')); box.append(el('div', [el('b', v), el('span', text)], out ? { class: 'out' } : {})) })
  $('formulas').append(el('div', [el('h3', title), box, el('p', note)]))
}
formula('纳指拿几倍', s.lever > 1 ? '超过 1 倍，纳指全用 QLD，腾出的钱买伯克希尔。最高 2 倍。' : `超过 1 倍才换成 QLD，腾出的钱买伯克希尔。现在不到 1 倍${used('QLD') ? '' : '，所以 QLD 是 0'}。`, [[raw.toFixed(2), `波动 ${pct(s.vol, 0)}`], [s.cut.toFixed(2), `利差 ${num(s.spread, 2)}`], [s.bear ? '0.5' : '1', s.bear ? '200 日线下' : '200 日线上'], [s.lever.toFixed(2), '倍']])
formula('伯克希尔拿多少', `QQQ 相对伯克希尔，${s.score < 0.33 ? '不算贵' : s.score < 0.67 ? '偏贵' : '很贵'}。${live.spare ? `再加上 QLD 腾出的 ${pct(live.spare)}，合计 ${pct(live.target['BRK-B'])}。` : ''}`, [['40%', '上限'], [s.score.toFixed(2), '贵不贵'], [s.tight ? '1.5' : '0.5', s.tight ? '利率偏紧' : '利率不紧'], [pct(s.brk), s.brk > 0.3999 ? '已到上限' : '占账户']])

// 下一次变动
const meter = (lo, hi, at, marks, label) => {
  const place = v => Math.max(1, Math.min(99, (v - lo) / (hi - lo) * 100)), m = el('div', null, { class: 'meter', role: 'img', 'aria-label': label })
  marks.forEach(v => m.append(el('u', null, { style: `left:${place(v)}%` })))
  m.append(el('i', null, { style: `left:${place(at)}%` }))
  return m
}
const trigger = (name, when, bar, current, then) => $('triggers').append(el('div', [el('dt', name), el('dd', [when, bar]), el('dd', [el('span', '现在 '), current]), el('dd', [el('span', '之后 '), then])]))
const off = s.close / s.ma200 - 1, span = Math.max(0.06, Math.abs(off) * 1.4), other = raw * s.cut * (s.bear ? 1 : 0.5)
trigger(s.bear ? 'QQQ 站回 200 日线' : 'QQQ 跌破 200 日线', `连续 3 天收在 ${s.ma200.toFixed(0)} ${s.bear ? '上方' : '下方'}`, meter(-span, span, off, [0], `离 200 日线 ${signed(off)}`),
  s.below === s.bear ? `${s.close.toFixed(2)}，${s.bear ? '还差' : '高出'} ${pct(Math.abs(s.ma200 / s.close - 1))}` : `已经连续 ${s.run} 天`, `纳指倍数到 ${other.toFixed(2)}`)
// 倍数超过 1 时，还要加上 QLD 腾出来的那份
const brkAt = times => { const b = 0.4 * Math.min(1, s.score * times); return s.lever > 1 ? b + (0.85 - b) * (1 - s.lever / 2) : b }
trigger(s.tight ? '利率转松' : '利率转紧', s.tight ? '利差不超过 0.5，而且利率一年内没升过 0.25' : '利差超过 0.5，或利率一年内升超过 0.25', meter(-1, 2, s.spread, [0.5], `利差 ${num(s.spread, 2)}`),
  `利差 ${num(s.spread, 2)}，一年内${s.hike < 0 ? '降了' : '升了'} ${Math.abs(s.hike).toFixed(2)}`, `伯克希尔目标到 ${pct(brkAt(s.tight ? 0.5 : 1.5))}，月初调`)
const actual = live.actual, gap = actual ? s.lever / actual - 1 : 0
trigger('仓位偏离', '该拿的倍数和实际差两成以上', meter(-0.4, 0.4, gap, [-0.2, 0.2], `相差 ${signed(gap, 0)}`), `该拿 ${s.lever.toFixed(2)} 倍，实际 ${actual.toFixed(2)} 倍`, '下一个交易日收盘调。每月首个交易日也会检查')

// 图表。读数写在图的上方，不挡住曲线。
const NS = 'http://www.w3.org/2000/svg', L = 50, TAIL = 74
const path = p => p.map((q, i) => (i ? 'L' : 'M') + q[0].toFixed(1) + ' ' + q[1].toFixed(1)).join('')
function frame(node, H, label, ticks, y, fmt, R = 8) {
  const W = Math.max(280, Math.round(node.clientWidth)), svg = document.createElementNS(NS, 'svg')
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', label)
  const t0 = view[0].t, t1 = view[view.length - 1].t, x = t => L + (t - t0) / (t1 - t0 || 1) * (W - L - R)
  const add = (tag, attrs, text) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (text != null) n.textContent = text; svg.append(n); return n }
  ticks.forEach(v => { add('line', { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: 'var(--rule)' }); add('text', { x: 0, y: y(v) + 4 }, fmt(v)) })
  const a = view[0].d, b = view[view.length - 1].d, monthly = t1 - t0 < 5e10, marks = []
  for (let k = +a.slice(0, 4); k <= +b.slice(0, 4); k++)
    for (let m = 1; m <= (monthly ? 12 : 1); m++) { const d = `${k}-${String(m).padStart(2, '0')}-01`; if (d >= a && d <= b && x(time(d)) > L + 12 && x(time(d)) < W - R - 16) marks.push(d) }
  const step = Math.ceil(marks.length / Math.max(3, Math.floor(W / 80)))
  marks.filter((_, i) => i % step === 0).forEach(d => add('text', { x: x(time(d)), y: H - 4, 'text-anchor': 'middle' }, d.slice(0, monthly ? 7 : 4)))
  node.replaceChildren(svg)
  return { svg, add, x, W, H, R }
}
// 时间轴相同的图一起传进来，竖线就一起动。
function scrub(...plots) {
  const all = plots.map(([g, read]) => {
    const mark = g.add('line', { y1: 4, y2: g.H - 20, stroke: 'var(--ink)', visibility: 'hidden' })
    const dots = (g.dots || []).map(([color]) => g.add('circle', { r: 4.5, fill: `var(--${color})`, stroke: 'var(--paper)', 'stroke-width': 2, visibility: 'hidden' }))
    const show = i => {
      const on = i < 0 ? 'hidden' : 'visible'
      mark.setAttribute('visibility', on)
      if (i >= 0) { const x = g.x(view[i].t); mark.setAttribute('x1', x); mark.setAttribute('x2', x) }
      dots.forEach((c, k) => { c.setAttribute('visibility', on); if (i >= 0) { c.setAttribute('cx', g.x(view[i].t)); c.setAttribute('cy', g.dots[k][1](i)) } })
      read(i < 0 ? view.length - 1 : i)
    }
    const find = e => {
      const box = g.svg.getBoundingClientRect(), px = (e.clientX - box.left) / box.width * g.W
      let lo = 0, hi = view.length - 1
      while (lo < hi) { const mid = (lo + hi) >> 1; if (g.x(view[mid].t) < px) lo = mid + 1; else hi = mid }
      return lo && px - g.x(view[lo - 1].t) < g.x(view[lo].t) - px ? lo - 1 : lo
    }
    return { g, show, find }
  })
  const at = i => all.forEach(p => p.show(i))
  all.forEach(({ g, find }) => { const move = e => at(find(e)); g.svg.addEventListener('pointermove', move); g.svg.addEventListener('pointerdown', move); g.svg.addEventListener('pointerleave', () => at(-1)) })
  at(-1)
}
const item = (color, name, value) => el('span', [el('i', null, { style: `background:var(--${color})` }), name + ' ', el('b', value)])
const wide = () => innerWidth > 760
function drawNav() {
  const H = wide() ? 440 : 330, val = r => LINES.map((_, k) => r.nav[k] / base[k]), [a, b] = extent(view.flatMap(val)), lo = a * 0.95, hi = b * 1.05
  const y = v => 10 + (1 - Math.log(v / lo) / Math.log(hi / lo)) * (H - 36)
  const sets = [[0.25, 1, 4, 16, 64], [0.5, 1, 2, 4, 8, 16], [0.5, 0.75, 1, 1.5, 2, 3, 4], [0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2]].map(set => set.filter(v => v > lo && v < hi))
  const ticks = sets.find(set => set.length > 3) || sets[3], fin = val(view[view.length - 1])
  const g = frame($('navPlot'), H, '净值，起点为 1，对数坐标。期末 ' + LINES.map((l, k) => `${l[0]} ${fin[k].toFixed(2)}`).join('，'), ticks, y, v => v, TAIL)
  ;[2, 1, 0].forEach(k => g.add('path', { d: path(view.map(r => [g.x(r.t), y(r.nav[k] / base[k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': LINES[k][2], 'stroke-linejoin': 'round' }))
  LINES.forEach((l, k) => g.add('circle', { cx: g.W - g.R, cy: y(fin[k]), r: k ? 3 : 4, fill: `var(--${l[1]})` }))
  g.dots = LINES.map((l, k) => [l[1], i => y(view[i].nav[k] / base[k])])
  // 线尾写名字，太近就上下错开
  const tags = LINES.map((l, k) => ({ k, y: y(fin[k]) + 4 })).sort((p, q) => p.y - q.y)
  tags.forEach((q, i) => { if (i) q.y = Math.max(q.y, tags[i - 1].y + 17) })
  tags.forEach(q => g.add('text', { x: g.W - g.R + 11, y: q.y, class: 'end', 'font-weight': q.k ? 400 : 700 }, LINES[q.k][0]))
  return [g, i => $('readout').replaceChildren(el('span', view[i].d), ...LINES.map((l, k) => item(l[1], l[0], (view[i].nav[k] / base[k]).toFixed(2))))]
}
function drawDd() {
  const H = wide() ? 220 : 170, lo = Math.min(extent(dd.flat())[0], -0.05) * 1.04, step = lo < -0.45 ? 0.2 : lo < -0.2 ? 0.1 : 0.05, y = v => 8 + v / lo * (H - 34), ticks = []
  for (let v = 0; v >= lo; v -= step) ticks.push(+v.toFixed(2))
  const g = frame($('ddPlot'), H, '离最高点的跌幅', ticks, y, v => pct(v, 0), TAIL)
  g.add('path', { d: path([[L, y(0)], ...view.map((r, i) => [g.x(r.t), y(dd[i][0])]), [g.W - g.R, y(0)]]) + 'Z', fill: 'var(--ur)', 'fill-opacity': 0.16 })
  ;[2, 1, 0].forEach(k => g.add('path', { d: path(view.map((r, i) => [g.x(r.t), y(dd[i][k])])), fill: 'none', stroke: `var(--${LINES[k][1]})`, 'stroke-width': k ? 1 : 1.15, 'stroke-opacity': k === 2 ? 0.7 : 1, 'stroke-linejoin': 'round' }))
  // 标出 UR30 和 QQQ 各自跌得最深的那一天
  ;[0, 1].forEach(k => {
    let at = 0
    dd.forEach((v, i) => { if (v[k] < dd[at][k]) at = i })
    const x = g.x(view[at].t), left = x > g.W - g.R - 150
    g.add('circle', { cx: x, cy: y(dd[at][k]), r: 3.5, fill: `var(--${LINES[k][1]})`, stroke: 'var(--paper)', 'stroke-width': 1.5 })
    g.add('text', { x: x + (left ? -9 : 9), y: y(dd[at][k]) + 5, class: 'peak', 'text-anchor': left ? 'end' : 'start' }, `${LINES[k][0]} ${pct(dd[at][k])}`)
  })
  g.dots = LINES.map((l, k) => [l[1], i => y(dd[i][k])])
  return [g, i => $('ddRead').replaceChildren(el('span', view[i].d), ...LINES.map((l, k) => item(l[1], l[0], pct(dd[i][k]))))]
}
// 往上是纳指敞口，往下是伯克希尔，共用一条零线。
function drawWeights() {
  const H = wide() ? 340 : 290, up = r => r.w[1] + 2 * r.w[0], down = r => -r.w[2], hi = Math.max(1.1, extent(view.map(up))[1] * 1.05), lo = Math.min(-0.47, extent(view.map(down))[0] * 1.06)
  const y = v => 8 + (1 - (v - lo) / (hi - lo)) * (H - 34), g = frame($('weightPlot'), H, '纳指敞口和伯克希尔仓位的历史', [-0.4, 0, 0.5, 1, 1.5].filter(v => v < hi), y, v => pct(Math.abs(v), 0))
  const skip = Math.max(1, Math.ceil(view.length / (g.W * 1.2))), some = view.filter((_, i) => i % skip === 0 || i === view.length - 1)
  const stair = f => { const p = []; some.forEach((r, i) => p.push([g.x(r.t), y(f(r))], [g.x(some[Math.min(i + 1, some.length - 1)].t), y(f(r))])); return p }
  ;[[up, 'nq'], [down, 'brk']].forEach(([f, color]) => {
    const p = stair(f), from = p[0][0], to = p[p.length - 1][0]
    g.add('path', { d: path([[from, y(0)], ...p, [to, y(0)]]) + 'Z', fill: `var(--${color})`, 'fill-opacity': 0.24 })
    g.add('path', { d: path(p), fill: 'none', stroke: `var(--${color})`, 'stroke-width': 1.1, 'stroke-linejoin': 'round' })
  })
  g.add('line', { x1: L, x2: g.W - g.R, y1: y(1), y2: y(1), stroke: 'var(--ink)', 'stroke-dasharray': '5 4' })
  g.add('line', { x1: L, x2: g.W - g.R, y1: y(0), y2: y(0), stroke: 'var(--ink)' })
  return [g, i => { const r = view[i]; $('weightRead').replaceChildren(el('span', r.d), item('nq', '纳指敞口', pct(up(r), 0)), item('brk', '伯克希尔', pct(r.w[2], 0)), item('idle', '闲置资金', pct(r.w[3], 0)), item('gde', 'GDE', pct(r.w[4], 0)), item('dbmf', 'DBMF', pct(r.w[5], 0))) }]
}
// 0 的上下两侧分两色
function drawSides(id, field, sets, scale, colors, fmt, read, limit) {
  const H = 220, [a, b] = extent(view.map(r => scale(r[field]))), pad = (b - a) * 0.06, lo = Math.min(a - pad, scale(-0.1)), hi = Math.max(b + pad, scale(limit ? limit * 1.5 : 0.1))
  const y = v => 8 + (1 - (scale(v) - lo) / (hi - lo)) * (H - 34), fits = sets.map(set => set.filter(v => scale(v) > lo && scale(v) < hi)), g = frame($(id), H, read, fits.find(set => set.length > 3) || fits[fits.length - 1], y, fmt)
  const line = view.map(r => [g.x(r.t), y(r[field])]), zero = y(0), end = line[line.length - 1]
  const shape = path([[line[0][0], zero], ...line, [end[0], zero]]) + 'Z'
  // 面积和曲线分开画，再按零线裁成两色。画在一起的话，两端会多出竖线
  ;[[colors[0], 0, zero], [colors[1], zero, H - zero]].forEach(([color, top, height], k) => {
    const clip = g.add('clipPath', { id: `${id}-${k}` }), box = document.createElementNS(NS, 'rect')
    for (const [name, v] of [['x', 0], ['y', top], ['width', g.W], ['height', height]]) box.setAttribute(name, v)
    clip.append(box)
    g.add('path', { d: shape, fill: `var(--${color})`, 'fill-opacity': 0.2, 'clip-path': `url(#${id}-${k})` })
    g.add('path', { d: path(line), fill: 'none', stroke: `var(--${color})`, 'stroke-width': 1.4, 'stroke-linejoin': 'round', 'clip-path': `url(#${id}-${k})` })
  })
  g.add('line', { x1: L, x2: g.W - g.R, y1: zero, y2: zero, stroke: 'var(--ink)', 'stroke-opacity': 0.55 })
  if (limit) {
    g.add('line', { x1: L, x2: g.W - g.R, y1: y(limit), y2: y(limit), stroke: 'var(--ink)', 'stroke-opacity': 0.8, 'stroke-dasharray': '4 4' })
    g.add('text', { x: 0, y: y(limit) + 4, class: 'mark' }, limit)
  }
  const side = v => colors[v > 0 ? 0 : 1]
  g.add('circle', { cx: end[0], cy: end[1], r: 3.5, fill: `var(--${side(view[view.length - 1][field])})`, stroke: 'var(--paper)', 'stroke-width': 1.5 })
  g.dots = [['ink', i => y(view[i][field])]]
  return g
}
// 手机上月度表、信号图、规则和说明先收起，电脑上一直展开
const phone = matchMedia('(max-width:760px)'), folds = document.querySelectorAll('details')
const fold = () => folds.forEach(d => { d.open = !phone.matches })
fold(); phone.addEventListener('change', fold)
$('signalFold').addEventListener('toggle', () => { if ($('signalFold').open) draw() })
let width = 0
function draw() {
  view = rows.slice(RANGES[pick][1]); base = view[0].nav
  const top = base.slice()
  dd = view.map(r => r.nav.map((v, k) => v / (top[k] = Math.max(top[k], v)) - 1))
  width = $('navPlot').clientWidth
  lead(); names(); scrub(drawNav(), drawDd()); scrub(drawWeights())
  const rate = drawSides('ratePlot', 'spread', [[-2, -1, 0, 1, 2]], v => v, ['brk', 'nq'], v => num(v, 0), '利差', 0.5)
  const dear = drawSides('gapPlot', 'gap', [[-0.5, -0.25, 0, 0.5, 1, 2], [-0.4, -0.2, 0, 0.2, 0.4, 0.6]], v => Math.log(1 + v), ['brk', 'nq'], v => signed(v, 0), '相对伯克希尔的贵贱')
  scrub([rate, i => $('rateRead').replaceChildren(el('span', view[i].d), el('span', ['利差 ', el('b', num(view[i].spread, 2))]))],
    [dear, i => $('gapRead').replaceChildren(el('span', view[i].d), el('span', ['比中位数 ', el('b', signed(view[i].gap))]))])
}
draw()
addEventListener('resize', () => { if ($('navPlot').clientWidth !== width) draw() })

// 每年、每月收益，都从上一期最后一个交易日算起。
const heat = (v, full, text) => el('td', text, { style: `background:rgba(var(--${v >= 0 ? 'gain' : 'loss'}),${(Math.min(1, Math.abs(v) / full) * 0.46).toFixed(3)})` })
const ends = new Map()
rows.forEach(r => { ends.set(r.d.slice(0, 4), r.nav); ends.set(r.d.slice(0, 7), r.nav) })
const step = keys => { let prior = rows[0].nav; return keys.map(k => { const v = ends.get(k), out = v.map((x, i) => x / prior[i] - 1); prior = v; return [k, out] }) }
const keys = [...ends.keys()], years = step(keys.filter(k => k.length === 4)).reverse(), months = new Map(step(keys.filter(k => k.length === 7)))
$('wins').textContent = `${years.length} 个年份里，UR30 跑赢 QQQ ${years.filter(y => y[1][0] > y[1][1]).length} 年、伯克希尔 ${years.filter(y => y[1][0] > y[1][2]).length} 年，亏钱 ${years.filter(y => y[1][0] < 0).length} 年。2000 年从 9 月起算，${years[0][0]} 年到 ${live.asof.slice(5)}。`
let full = false
function calendar() {
  const part = full ? years : years.slice(0, 12)
  $('yearTable').replaceChildren(row(['', ...LINES.map(l => l[0])], 'th'), ...part.map(([y, v]) => el('tr', [el('td', y), ...LINES.map((_, k) => heat(v[k], 0.4, signed(v[k])))])))
  $('monthTable').replaceChildren(row(['', ...Array.from({ length: 12 }, (_, i) => i + 1)], 'th'), ...part.map(([y]) => el('tr', [el('td', y), ...Array.from({ length: 12 }, (_, i) => { const m = months.get(`${y}-${String(i + 1).padStart(2, '0')}`); return m ? heat(m[0], 0.12, num(Math.round(m[0] * 100) || 0, 0)) : el('td', '') })])))
  $('more').textContent = full ? '只看近 12 年' : `显示全部 ${years.length} 年`
}
$('more').onclick = () => { full = !full; calendar() }
calendar()

const points = v => (v < 0 ? '−' : '+') + Math.abs(v * 100).toFixed(1)
$('log').append(...(live.trades.length ? live.trades.slice().reverse().map(t => el('li', [el('time', t.date), el('span', t.reason), el('span', Object.entries(t.moves).map(([a, v]) => `${ASSET[a][0]} ${points(v)}`).join('，'))])) : [el('li', '还没有建仓')]))

const root = document.documentElement, label = () => { document.querySelector('meta[name=theme-color]').content = getComputedStyle(root).getPropertyValue('--navy').trim(); $('theme').textContent = root.dataset.theme === 'dark' ? '浅色' : '深色' }
label()
$('theme').onclick = () => { root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'; label(); try { localStorage.setItem('ur30-theme', root.dataset.theme) } catch { /* 隐私模式 */ } }

// 顶栏标出正在看的分区
const parts = [...document.querySelectorAll('.parts a')].map(a => [a, document.querySelector(a.hash)])
const spy = () => {
  const end = innerHeight + scrollY >= root.scrollHeight - 2, at = end ? parts.at(-1) : parts.map(p => [p, p[1].getBoundingClientRect().top]).filter(q => q[1] < 160).sort((a, b) => a[1] - b[1]).at(-1)?.[0]
  $('bar').classList.toggle('stuck', scrollY > 4)
  parts.forEach(p => p === at ? p[0].setAttribute('aria-current', 'true') : p[0].removeAttribute('aria-current'))
}
addEventListener('scroll', spy, { passive: true })
spy()
