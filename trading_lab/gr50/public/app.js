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
// 净值图只有 GR50 和价值100 有颜色，其余是灰线，点名字点亮其中一条
const LINES = [['GR50', 'line', 2.6], ['价值100', 'hl', 1.8], ['中证红利', 'mute', 1.2], ['沪深300', 'mute', 1.2], ['标普500', 'mute', 1.2]]
let lit = 0
const hue = k => k && k === lit ? 'lit' : LINES[k][1]
const N = LINES.length, OTHERS = LINES.map((_, k) => k).slice(1), RIVAL = 1 // 首屏那句话里比的是价值100
const { signal: s, position: t, china: c, account: acc } = D
const goal = t.weights
// 日期、“价值100”、“标普 25%”这类词不拆到两行
const WHOLE = /(\d{4}-\d{2}-\d{2}[，。、；]?|(?:价值|沪深|标普|科创)\d+|(?:纳指|标普|成长|国债和货币|价值100|A 股部分|A 股) \d+%?[，。、；]?|\d[\d,.]* (?:元|天|年|条)|倍数从 [\d.]+ [升降]到 [\d.]+)/
const tidy = node => {
  const walk = document.createTreeWalker(node, NodeFilter.SHOW_TEXT), list = []
  while (walk.nextNode()) if (!walk.currentNode.parentNode.closest('.nb')) list.push(walk.currentNode)
  list.forEach(n => { const parts = n.data.split(WHOLE); if (parts.length > 1) n.replaceWith(...parts.map((x, i) => i % 2 ? el('span', x, { class: 'nb' }) : x)) })
}
const row = (cells, tag = 'td') => el('tr', cells.map(x => el(tag, x)))
const rows = D.days.map(r => ({ d: r[0], nav: r.slice(1, 1 + N), w: r.slice(1 + 2 * N, 8 + 2 * N), x: r[8 + 2 * N], relay: r[9 + 2 * N] }))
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
const key = k => el('span', null, { class: 'key', style: `background:var(--${hue(k)})` })
function matrix() {
  const head = el('tr', [el('th', ''), ...RANGES.map(([name], i) => { const b = el('button', name, { type: 'button', 'aria-pressed': i === pick }); b.onclick = () => choose(i, 'matrix'); return el('th', b, i === pick ? { class: 'on' } : {}) })])
  $('matrix').replaceChildren(head, ...LINES.map((l, k) => el('tr', [el('td', [...(k === 1 ? [el('small', '比较基准', { class: 'vs' })] : []), key(k), l[0]]), ...ALL.map((m, i) => el('td', k ? pct(m[k].year) : [num(m[0].year * 100, 1), el('small', '%')], i === pick ? { class: 'on' } : {}))])))
  $('matrix').querySelectorAll('td:not(:first-child)').forEach(cell => { cell.onclick = () => choose(cell.cellIndex - 1, 'matrix') })
}
// 仓位图离首屏很远，旁边再放一排同样的年限按钮
function ranges() {
  const list = RANGES.map(([name], i) => [name, i])
  if (!$('since').hidden) list.push(['上线后', -1])
  $('range').replaceChildren(...list.map(([name, i]) => { const b = el('button', name, { type: 'button', 'aria-pressed': i === pick }); b.onclick = () => choose(i, 'range'); return b }))
}
// 换年限后，点的那一排留在原来的位置，键盘焦点也不丢
function choose(i, from) {
  const top = $(from).getBoundingClientRect().top, focus = $(from).contains(document.activeElement)
  pick = i; draw()
  if (focus) $(from).querySelector('[aria-pressed=true]').focus({ preventScroll: true })
  scrollBy(0, $(from).getBoundingClientRect().top - top)
}
function score() {
  const since = pick < 0, m = since ? measure(live) : ALL[pick], a = m[0], one = a.year == null, first = view[0].d, last = view[view.length - 1].d
  $('heroLabel').textContent = since ? '上线后累计收益' : pick === 4 ? '近 1 年收益' : pick ? `近 ${RANGES[pick][0]}，年化收益` : '2014 年以来，年化收益'
  const big = num((one ? a.total : a.year) * 100, 1)
  $('hero').className = big.length > 4 ? 'hero long' : 'hero'
  $('hero').replaceChildren(big, el('small', '%'))
  $('heroNote').replaceChildren('1 万元变成 ', el('b', money(1e4 * (1 + a.total))), ` 元，同期价值100 是 ${money(1e4 * (1 + m[RIVAL].total))} 元。`, el('br'), `中途最多跌过 ${pct(-a.dd)}，价值100 跌过 ${pct(-m[RIVAL].dd)}。`)
  $('stats').replaceChildren(el('caption', el('span', '比较基准')), row(['', ...LINES.map((l, k) => [key(k), l[0]])], 'th'),
    row(['最大回撤', ...m.map(x => pct(x.dd))]), row(['波动', ...m.map(x => pct(x.vol))]), row(['收益回撤比', ...m.map(x => one || !x.dd ? '—' : num(x.year / -x.dd, 2))]))
  $('period').replaceChildren(el('span', first), ' 至 ', el('span', last), `。${first >= D.base ? '这段是模拟账户。' : last > D.base ? `${D.base} 及以前是回测，应打折看。` : '全部是回测，应打折看。'}${first < REVISED ? '价值100 在 2024 年 10 月以前的走势是倒推的。' : ''}`)
  tidy($('period'))
}
if (rows.length - live > 5) { $('since').hidden = false; $('since').onclick = () => { pick = pick < 0 ? 0 : -1; draw() } }
$('account').textContent = acc.invested ? '' : `${D.next} 是正式运行第一天。`
if (acc.invested) $('sofar').replaceChildren(el('caption', `${D.base} 上线以来`), el('tbody', [acc.nav, acc.val, acc.div, acc.csi, acc.spx].map((v, k) => row([LINES[k][0], signed(v - 1, 2)]))))
const age = (Date.now() - Date.parse(D.asof + 'T08:00:00Z')) / 864e5
$('account').prepend(D.asof === D.usAsof ? `A 股、美股都到 ${D.asof} 收盘。` : `A 股到 ${D.asof} 收盘，美股到 ${D.usAsof}。`)
if (age > 5) $('account').after(el('p', `已有 ${Math.floor(age)} 天没有更新，遇长假属正常。`, { class: 'warn' }))

// 当前仓位
const moved = t.before ? goal.map((v, i) => [FULL[i], t.before[i], v]).filter(x => Math.abs(x[2] - x[1]) >= 0.005) : []
$('change').textContent = (!t.before ? '' : t.changed && moved.length ? '和上个交易日比：' + moved.map(([n, a, b]) => `${n} 从 ${pct(a, 0)} 到 ${pct(b, 0)}`).join('，') + '。' : '和上个交易日比没有调整。')
  + (D.plan.locked ? '' : '美股部分要等下一次美股收盘后才定。')
const us = goal[0] + goal[1], relay = D.relay, SHORT = ['纳指', '标普', '创业板', '科创50', '价值100', '国债', '货币']
// 各项先取一位小数再相加，页面上的数字才加得起来
const three = [us, goal[2] + goal[3] + goal[4]].map(v => Math.round(v * 1000) / 1000)
$('usNow').textContent = pct(three[0]); $('cnNow').textContent = pct(three[1]); $('safeNow').textContent = pct(1 - three[0] - three[1]); $('equityNow').textContent = pct(three[0] + three[1])
goal.forEach((v, i) => { if (i === 2 && us >= 0.0005) $('split').append(el('i', null, { class: 'gap' })); if (v >= 0.0005) $('split').append(el('i', el('span', [SHORT[i] + ' ', el('b', pct(v, 0))]), { class: KEYS[i], style: `flex:${v} 0 0;background:var(--${KEYS[i]})` })) })
$('split').setAttribute('aria-label', '仓位：' + goal.map((v, i) => `${FULL[i]} ${pct(v)}`).join('，'))
// 色块够宽才写名字
const names = () => $('split').querySelectorAll('span').forEach(x => { x.style.visibility = x.offsetLeft + x.offsetWidth + 2 > x.parentNode.clientWidth ? 'hidden' : '' })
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
  $('lots').textContent = p ? `按 ${D.asof} 收盘价算，100 份一手，约剩 ${money(left)} 元。` : '今天没取到全部现价，暂不显示份数。'
  tidy($('lots'))
  planTable(total)
}
// 下一个交易日的计划。金额和份数按下面填的本金算，卖出在前
const plan = D.plan, dayName = d => `${+d.slice(5, 7)} 月 ${+d.slice(8)} 日（周${'日一二三四五六'[new Date(time(d)).getUTCDay()]}）`
function planTable(total) {
  const cells = plan.moves.map(([name, code, from, to, price]) => {
    const i = D.assets.indexOf(name), sum = total * Math.abs(to - from), n = price ? Math.floor(sum / price / LOT) * LOT : null
    return row([[el('span', null, { class: 'dot', style: `background:var(--${KEYS[i]})` }), FULL[i], el('small', code)], `${pct(from)} → ${pct(to)}`, `${to > from ? '买' : '卖'} ${n == null ? money(sum) + ' 元' : n ? money(n) + ' 份' : '不到一手'}`])
  })
  $('planMoves').hidden = !cells.length
  $('planMoves').replaceChildren(row(['', '仓位', '操作'], 'th'), ...cells)
}
$('planHead').textContent = `${dayName(D.next)}${plan.moves.length ? '要调仓' : '不用调仓'}${plan.locked ? '' : '，美股部分待定'}`
$('planWhen').textContent = plan.locked ? '计划已锁定，当天的涨跌不会再改。' : '计划还没锁定，最后一次美股收盘后才定。'
$('planNote').textContent = (plan.moves.length ? `先卖后买。份数按 ${D.asof} 收盘价和下面“现在的仓位”里填的本金估算。` : t.gap ? `美股、A 股离目标最多差 ${pct(t.gap)}，超过 8 个百分点才调。` : '')
  + '模拟账户按当天收盘价记账。'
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
  step(s.bear ? 'QQQ 跌破 200 日线，减半' : 'QQQ 没有跌破 200 日线，不减', `现在${s.close < s.ma200 ? '低于' : '高于'}均线 ${pct(Math.abs(s.close / s.ma200 - 1))}`, a1 * a2, s.lever, s.lever.toFixed(2)))
const above = c.gates.filter(v => v > 0).length
;[
  s.lever < 0.995 ? `纳指和标普各拿 25% 的 ${pct(s.lever, 0)}，减下来的转进 A 股部分。` : s.lever < 1.995 ? '核心拿满 50%，标普正逐步换成纳指。' : '核心拿满 50%，全是纳指。',
  ...(t.gap >= 0.01 ? [`离目标最多差 ${pct(t.gap)}，不到 8 个百分点，所以没动。`] : []),
  above ? `创业板站上三条均线中的 ${above} 条，按比例拿创业板和科创50。` : '创业板在三条均线下方，创业板和科创50 都不拿。',
  c.state === 0 ? '红利 ETF（510880）之前涨到位，一半价值100 卖出后成了闲钱。510880 只看信号，不持有。' : '价值100 两半都拿着。'
].forEach(x => $('because').append(el('li', x)))

// 闲钱在哪，差哪一条
const rich = relay.premium, gate = (ok, name, now) => el('li', [el('b', name), el('span', now)], { class: ok == null ? 'skip' : ok ? 'yes' : 'no', 'aria-label': `${name}，${ok == null ? '不用看' : ok ? '满足' : '不满足'}，${now}` })
$('relayHead').textContent = relay.idle < 0.0005 ? '现在没有闲钱' : `闲钱 ${pct(relay.idle)}，${relay.on ? '正在接力纳指' : '现在放国债和货币'}`
$('relayNote').textContent = relay.on ? '前两条有一条不满足，就换回国债和货币。' : '三条都满足，就全部换成纳指 ETF。'
$('gates').append(
  gate(relay.above, 'QQQ 在 200 日线上方', relay.above ? `高出 ${pct(s.close / s.ma200 - 1)}` : s.close < s.ma200 ? `还差 ${pct(s.ma200 / s.close - 1)}` : `已连续 ${s.run} 天，满 3 天才算`),
  gate(relay.calm, 'QQQ 波动不超过 36%', `现在 ${pct(s.vol, 0)}`),
  gate(relay.on ? null : relay.cheap, `纳指 ETF 溢价不超过 ${pct(relay.limit, 0)}`, relay.on ? '已经进场，不再看' : rich == null ? '今天没有净值' : `${D.funds['纳指'].code} 现在 ${pct(rich)}`))
const pricey = Object.entries(D.funds).map(([n, f]) => !f.least || f.least[1] === f.code || f.premium - f.least[0] < 0.0005 ? `${n} ${f.code} 溢价 ${pct(f.premium)}，已是同类最低` : `${n} ${f.code} 溢价 ${pct(f.premium)}，同类最低 ${pct(f.least[0])}（${f.least[1]}）`)
$('cheaper').textContent = pricey.join('；') + '。贵 3 个百分点以上才换。'

// 触发条件
const safe = g => g[5] + g[6], alloc = g => `纳指 ${pct(g[0], 0)}、标普 ${pct(g[1], 0)}、A 股 ${pct(g[2] + g[3] + g[4], 0)}${safe(g) >= 0.005 ? `、国债和货币 ${pct(safe(g), 0)}` : ''}`
const meter = (lo, hi, now, marks, label) => {
  const at = v => Math.max(1, Math.min(99, (v - lo) / (hi - lo) * 100)), m = el('div', null, { class: 'meter', role: 'img', 'aria-label': label })
  marks.forEach(([v, text]) => m.append(el('u', null, { style: `left:${at(v)}%`, 'data-at': text })))
  m.append(el('i', null, { style: `left:${at(now)}%` }))
  return m
}
const trigger = (name, when, now, then, bar) => $('triggers').append(el('div', [el('dt', name), el('dd', [when, ...(bar ? [bar] : [])]), el('dd', [el('span', '现在'), el('span', now)], { class: 'kv' }), el('dd', [el('span', '之后'), el('span', then)], { class: 'kv' })]))
const side = s.close / s.ma200 - 1, span = Math.max(0.06, Math.abs(side) * 1.4)
trigger(s.bear ? 'QQQ 站回 200 日线' : 'QQQ 跌破 200 日线', `连续 3 天收在 ${s.ma200.toFixed(0)} ${s.bear ? '上方' : '下方'}`,
  s.below === s.bear ? `${s.close.toFixed(2)}，${s.bear ? '还差' : '高出'} ${pct(Math.abs(s.bear ? s.ma200 / s.close - 1 : side))}` : `${s.close.toFixed(2)}，已连续 ${s.run} 天`,
  `倍数到 ${s.flipped.toFixed(2)}，${alloc(s.flippedGoal)}${s.bear && relay.calm && !relay.cheap ? '。溢价回到 10% 以下，闲钱再进纳指' : ''}`, meter(-span, span, side, [[0, s.ma200.toFixed(0)]], `QQQ 离 200 日线 ${signed(side)}`))
const pr = c.price
if (c.state === 0) trigger('价值100 买回另一半', `红利 ETF（510880）跌到 ${pr.buy.toFixed(2)} 附近${pr.rebuy ? `，或涨到 ${pr.rebuy.toFixed(2)}` : ''}`, `红利 ETF ${pr.now.toFixed(3)}（不持有）`, `${relay.on ? '接力纳指的闲钱' : '国债和货币'}换回价值100`,
  pr.rebuy ? meter(pr.buy * 0.98, pr.rebuy * 1.02, pr.now, [[pr.buy, pr.buy.toFixed(2)], [pr.rebuy, pr.rebuy.toFixed(2)]], `红利 ETF 510880 现价 ${pr.now}，买回价 ${pr.buy.toFixed(2)} 和 ${pr.rebuy.toFixed(2)}`) : null)
else trigger('价值100 卖出一半', '红利 ETF（510880）涨到位', `红利 ETF ${pr.now.toFixed(3)}（不持有）`, `一半价值100 ${relay.on ? '换成纳指' : '换成国债和货币'}`)
trigger('A 股部分月底定仓', `${c.monthEnd} 收盘后重算`, `创业板离 120 日线 ${signed(c.gates[0], 0)}`, above ? '成长和价值100 重新分配' : '成长大概率仍是 0')

if (!acc.invested) $('weightNote').textContent = `${D.next} 正式运行，以后按规则调。之前是回测。`
;['change', 'account', 'because', 'cheaper', 'gates', 'triggers', 'weightNote', 'rules', 'notes'].forEach(id => tidy($(id)))

// 图表
const NS = 'http://www.w3.org/2000/svg', small = () => innerWidth <= 760
let L = 44
const path = pts => pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('')
function frame(node, H, label, ticks, y, fmt, R = 8) {
  const W = Math.max(280, Math.round(node.clientWidth)), svg = document.createElementNS(NS, 'svg')
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', label)
  const t0 = time(view[0].d), t1 = time(view[view.length - 1].d)
  const x = d => L + (time(d) - t0) / (t1 - t0 || 1) * (W - L - R)
  const add = (tag, attrs, text) => { const n = document.createElementNS(NS, tag); for (const k in attrs) n.setAttribute(k, attrs[k]); if (text != null) n.textContent = text; svg.append(n); return n }
  // 横线从页边画起，刻度写在线的上方
  ticks.forEach(v => { add('line', { x1: 0, x2: W - R, y1: y(v), y2: y(v), stroke: 'var(--rule)' }); add('text', { x: 0, y: y(v) - 5 }, fmt(v)) })
  const first = view[0].d, final = view[view.length - 1].d, monthly = t1 - t0 < 5e10, daily = t1 - t0 < 1e10, marks = []
  for (let k = +first.slice(0, 4); k <= +final.slice(0, 4); k++)
    for (let m = 1; m <= (monthly ? 12 : 1); m++) for (const day of daily ? ['01', '11', '21'] : ['01']) { const d = `${k}-${String(m).padStart(2, '0')}-${day}`; if (d >= first && d <= final && x(d) > L + 12 && x(d) < W - R - 16) marks.push(d) }
  const step = Math.ceil(marks.length / Math.max(3, Math.floor(W / 80)))
  marks.filter((_, i) => i % step === 0).forEach(d => { add('line', { x1: x(d), x2: x(d), y1: H - 22, y2: H - 17, stroke: 'var(--sub)' }); add('text', { x: x(d), y: H - 3, 'text-anchor': 'middle' }, daily ? d.slice(5) : d.slice(0, monthly ? 7 : 4)) })
  node.replaceChildren(svg)
  return { svg, add, x, W, H, R }
}
// 手指或鼠标滑过时，读数写在图的上方，不挡住曲线。几张图时间轴相同，放在一起传进来，竖线就一起动。
function scrub(...plots) {
  const all = plots.map(plot => pointer(...plot))
  const at = i => all.forEach(show => show(i))
  plots.forEach(([g], k) => {
    const move = e => at(all[k].find(e))
    g.svg.addEventListener('pointermove', move); g.svg.addEventListener('pointerdown', move)
    ;['pointerleave', 'pointercancel', 'blur'].forEach(name => g.svg.addEventListener(name, () => at(-1)))
    // 键盘左右键逐日看，按住 Shift 一次走 20 天
    let i = -1
    g.svg.setAttribute('tabindex', 0)
    g.svg.addEventListener('focus', () => { i = view.length - 1 })
    g.svg.addEventListener('keydown', e => {
      const by = { ArrowLeft: -1, ArrowRight: 1 }[e.key]
      if (!by) return
      e.preventDefault(); i = Math.max(0, Math.min(view.length - 1, i + by * (e.shiftKey ? 20 : 1))); at(i)
    })
  })
  at(-1)
}
function pointer(g, read, dots) {
  // 底下垫一条浅线，竖线压在深色块上也看得见
  const halo = g.add('line', { y1: 4, y2: g.H - 22, stroke: dots ? 'none' : 'var(--paper)', 'stroke-width': 3.5, visibility: 'hidden' })
  const points = dots ? dots(0).map(([, color]) => g.add('circle', { r: 3.6, fill: `var(--${color})`, stroke: 'var(--paper)', 'stroke-width': 1.5, visibility: 'hidden' })) : []
  const mark = g.add('line', { y1: 4, y2: g.H - 22, stroke: 'var(--ink)', 'stroke-opacity': dots ? 0.55 : 1, visibility: 'hidden' }), xs = view.map(r => g.x(r.d))
  const show = i => {
    ;[halo, mark, ...points].forEach(n => n.setAttribute('visibility', i < 0 ? 'hidden' : 'visible'))
    if (i >= 0) {
      ;[halo, mark].forEach(n => { n.setAttribute('x1', xs[i]); n.setAttribute('x2', xs[i]) })
      if (dots) dots(i).forEach(([cy], k) => { points[k].setAttribute('cx', xs[i]); points[k].setAttribute('cy', cy) })
    }
    read(i < 0 ? view.length - 1 : i, i < 0)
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
const light = k => { lit = lit === k ? 0 : k; draw() }
const readNav = i => $('readout').replaceChildren(el('span', view[i].d), ...LINES.map((l, k) => {
  const n = item(hue(k), l[0], (view[i].nav[k] / base[k]).toFixed(pick < 0 ? 3 : 2))
  if (LINES[k][1] !== 'mute') return n
  n.className = 'tap'; n.tabIndex = 0; n.setAttribute('role', 'button'); n.setAttribute('aria-pressed', k === lit); n.title = '点亮这条线'
  n.onclick = () => light(k)
  n.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); light(k); $('readout').children[k + 1].focus() } }
  return n
}))
// 回撤图画 GR50 和一条基准：平时是价值100，点亮了别的就换成它
let versus = 1
const readDd = i => $('ddRead').replaceChildren(el('span', view[i].d), ...[0, versus].map(k => item(hue(k), LINES[k][0], pct(dd[i][k]))))
let TAIL = 66 // 右边留给线名
function drawNav() {
  const H = small() ? 330 : 440, val = r => r.nav.map((v, k) => v / base[k]), all = view.flatMap(val), lo = Math.min(...all) * 0.96, hi = Math.max(...all) * 1.04
  const y = v => 12 + (1 - Math.log(v / lo) / Math.log(hi / lo)) * (H - 38)
  const sets = [[0.25, 0.5, 1, 2, 4, 8, 16, 32], [0.5, 0.75, 1, 1.5, 2, 3, 4, 6], [0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2]].map(set => set.filter(v => v > lo && v < hi))
  let ticks = sets.find(set => set.length > 3)
  if (!ticks) { // 刚上线那几个月波动小，按等距画
    const gap = [0.01, 0.02, 0.05, 0.1].find(v => (hi - lo) / v < 7) || 0.2
    ticks = []
    for (let n = Math.ceil(lo / gap); n * gap < hi; n++) ticks.push(+(n * gap).toFixed(2))
  }
  const end = val(view[view.length - 1])
  const g = frame($('navPlot'), H, '净值，起点为 1，对数坐标。期末 ' + LINES.map((l, k) => `${l[0]} ${end[k].toFixed(2)}`).join('，'), ticks, y, v => v, TAIL)
  ;[...OTHERS].reverse().sort((a, b) => (a === lit) - (b === lit)).concat(0).forEach(k => g.add('path', { d: path(view.map(r => [g.x(r.d), y(r.nav[k] / base[k])])), fill: 'none', stroke: `var(--${hue(k)})`, 'stroke-width': (k && k === lit ? 1.8 : LINES[k][2]) * (small() ? 0.78 : 1), 'stroke-linejoin': 'round' }))
  if (view[view.length - 1].d > D.base && view[0].d < D.base) g.add('line', { x1: g.x(D.base), x2: g.x(D.base), y1: 6, y2: H - 22, stroke: 'var(--warn)', 'stroke-dasharray': '4 4' }), g.add('text', { x: g.x(D.base) - 6, y: H - 30, 'text-anchor': 'end', class: 'live' }, '上线')
  // 线尾写名字，太近就上下错开
  const tags = LINES.map((l, k) => ({ k, y: y(end[k]) + 4 })).sort((p, q) => p.y - q.y)
  tags.forEach((q, i) => { if (i) q.y = Math.max(q.y, tags[i - 1].y + 17) })
  const over = tags[N - 1].y - (H - 26)
  if (over > 0) tags.forEach((q, i) => { q.y = Math.min(q.y, H - 26 - (N - 1 - i) * 17) })
  tags.forEach(q => g.add('text', { x: g.W - g.R + 8, y: q.y, class: hue(q.k) === 'mute' ? 'end dim' : 'end', 'font-weight': q.k ? 400 : 700 }, LINES[q.k][0]))
  return [g, readNav, i => LINES.map((l, k) => [y(view[i].nav[k] / base[k]), hue(k)])]
}
function drawDd() {
  const H = small() ? 176 : 210, pair = [0, versus], lo = Math.min(...dd.flatMap(x => pair.map(k => x[k])), -0.05), step = lo < -0.45 ? 0.2 : lo < -0.2 ? 0.1 : 0.05, y = v => 18 + v / lo * (H - 46), ticks = []
  for (let v = 0; v >= lo; v -= step) ticks.push(+v.toFixed(2))
  const g = frame($('ddPlot'), H, '最大回撤：' + pair.map(k => `${LINES[k][0]} ${pct(Math.min(...dd.map(x => x[k])))}`).join('，'), ticks, y, v => pct(v, 0), TAIL)
  const line = k => path(view.map((r, i) => [g.x(r.d), y(dd[i][k])])), under = k => path([[L, y(0)], ...view.map((r, i) => [g.x(r.d), y(dd[i][k])]), [g.W - g.R, y(0)]]) + 'Z'
  // 基准只铺浅色面，GR50 用实线，两条叠在一起也分得清
  g.add('path', { d: under(versus), fill: `var(--${hue(versus)})`, 'fill-opacity': 0.17 })
  g.add('path', { d: line(versus), fill: 'none', stroke: `var(--${hue(versus)})`, 'stroke-width': 1.1, 'stroke-opacity': 0.95, 'stroke-linejoin': 'round' })
  g.add('path', { d: under(0), fill: 'var(--line)', 'fill-opacity': 0.16 })
  g.add('path', { d: line(0), fill: 'none', stroke: 'var(--line)', 'stroke-width': small() ? 1.3 : 1.7, 'stroke-linejoin': 'round' })
  return [g, readDd, i => pair.map(k => [y(dd[i][k]), hue(k)])]
}
// 接力纳指的闲钱从纳指里分出来，单独一块。平时合成四块，点开看八项
const split8 = (w, r) => [w[0] - r, w[1], r, ...w.slice(2)]
rows.forEach(r => { r.w8 = split8(r.w, r.relay) })
const GROUPS = [['美股核心', 'g-us', [0, 1]], ['闲钱接力', 'g-relay', [2]], ['A 股', 'g-cn', [3, 4, 5]], ['国债和货币', 'g-safe', [6, 7]]]
const KEYS8 = ['nq', 'sp', 'g-relay', ...KEYS.slice(2)], FULL8 = ['纳指', '标普', '闲钱接力', '创业板', '科创50', '价值100', '国债', '货币']
let detail = false
const sets = () => detail ? FULL8.map((n, i) => [n, KEYS8[i], [i]]) : GROUPS
// 没有滑动时，读数写下一个交易日的仓位和倍数，和“现在的仓位”一致
const ahead = { d: D.next, w8: split8(goal, relay.on ? relay.idle : 0), x: s.lever }
const share = (r, ks) => ks.reduce((a, k) => a + r.w8[k], 0)
$('detail').onclick = () => { detail = !detail; draw() }
function drawWeights() {
  const H = small() ? 290 : 330, y = v => 18 + (1 - v) * (H - 44), last = ahead, tail = acc.invested ? 0 : 14
  const g = frame($('weightPlot'), H, `${D.next} 的仓位：` + sets().map(([n, , ks]) => `${n} ${pct(share(last, ks), 0)}`).join('，'), [0, 0.25, 0.5, 0.75, 1], y, v => pct(v, 0), tail)
  const stair = (f, flip) => {
    const pts = []
    view.forEach((r, i) => { const a = g.x(r.d), b = i + 1 < view.length ? g.x(view[i + 1].d) : g.W - g.R; pts.push([a, y(f(r))], [b, y(f(r))]) })
    return flip ? pts.reverse() : pts
  }
  sets().forEach(([, color, ks]) => {
    const upto = n => r => Math.min(1, r.w8.slice(0, n).reduce((a, b) => a + b, 0))
    g.add('path', { d: path([...stair(upto(ks.at(-1) + 1)), ...stair(upto(ks[0]), true)]) + 'Z', fill: `var(--${color})` })
    // 正式运行第一天的仓位，单独画在最右边
    if (tail) g.add('rect', { x: g.W - tail + 3, width: tail - 3, y: y(upto(ks.at(-1) + 1)(ahead)), height: y(upto(ks[0])(ahead)) - y(upto(ks.at(-1) + 1)(ahead)), fill: `var(--${color})` })
  })
  g.add('line', { x1: L, x2: g.W - g.R, y1: y(0.5), y2: y(0.5), stroke: 'var(--paper)', 'stroke-opacity': 0.6 })
  return [g, (i, rest) => { const r = rest ? ahead : view[i]; $('weightRead').replaceChildren(el('span', r.d), ...sets().map(([n, color, ks]) => item(color, n, pct(share(r, ks), 0)))) }]
}
function drawLever() {
  const H = 184, y = v => 18 + (1 - v / 2) * (H - 44)
  const g = frame($('leverPlot'), H, `UR30 倍数，最新 ${s.lever.toFixed(2)}`, [0, 0.5, 1, 1.5, 2], y, v => v, acc.invested ? 0 : 14)
  g.add('line', { x1: L, x2: g.W - g.R, y1: y(1), y2: y(1), stroke: 'var(--warn)', 'stroke-dasharray': '4 4' })
  g.add('path', { d: path(view.map(r => [g.x(r.d), y(r.x)])), fill: 'none', stroke: 'var(--gr)', 'stroke-width': 1.8, 'stroke-linejoin': 'round' })
  return [g, (i, rest) => { const r = rest ? ahead : view[i]; $('leverRead').replaceChildren(el('span', r.d), el('span', ['倍数 ', el('b', r.x.toFixed(2))])) }]
}
// 手机上月度表、倍数、规则和说明先收起，电脑上一直展开
const phone = matchMedia('(max-width:760px)'), folds = document.querySelectorAll('details')
const fold = () => folds.forEach(d => { d.open = !phone.matches })
fold(); phone.addEventListener('change', fold)
$('leverFold').addEventListener('toggle', () => { if ($('leverFold').open) draw() })
let width = 0
function draw() {
  view = rows.slice(pick < 0 ? live : RANGES[pick][1]); base = view[0].nav
  const top = base.slice()
  dd = view.map(r => r.nav.map((v, k) => v / (top[k] = Math.max(top[k], v)) - 1))
  $('since').textContent = pick < 0 ? '看全部' : '只看上线后'
  width = $('navPlot').clientWidth; L = small() ? 36 : 44; TAIL = small() ? 58 : 66
  $('detail').textContent = detail ? '合成四块' : '看八项'; $('weightRead').className = detail ? 'readout many' : 'readout'
  matrix(); versus = lit || 1; ranges(); score(); names(); scrub(drawNav(), drawDd()); scrub(drawWeights(), drawLever())
}
draw()
addEventListener('resize', () => { if ($('navPlot').clientWidth !== width) draw() })

// 每年、每月收益。红涨绿跌，颜色深浅按幅度。
const heat = (v, full, text) => el('td', text, { style: `background:rgba(var(--${v >= 0 ? 'up' : 'down'}),${(Math.min(1, Math.abs(v) / full) * 0.42).toFixed(3)})` })
$('yearTable').replaceChildren(el('caption', el('span', '比较基准')), row(['', ...LINES.map(l => l[0])], 'th'), ...D.years.slice().reverse().map(y => el('tr', [el('td', y[0]), ...y.slice(1).map(v => heat(v, 0.4, signed(v)))])))
const beat = k => `${LINES[k][0]} ${D.years.filter(y => y[1] > y[k + 1]).length} 年`
$('wins').textContent = `${D.years.length} 年里，GR50 跑赢${OTHERS.map(beat).join('、')}。`
tidy($('wins'))
const ends = {}
rows.forEach(r => { ends[r.d.slice(0, 7)] = r.nav[0] })
const months = {}
let prior = rows[0].nav[0]
Object.entries(ends).forEach(([m, v]) => { (months[m.slice(0, 4)] ||= [])[+m.slice(5) - 1] = v / prior - 1; prior = v })
$('monthTable').replaceChildren(el('caption', '单位是百分比，红涨绿跌'), row(['', ...Array.from({ length: 12 }, (_, i) => i + 1), '全年'], 'th'), ...D.years.slice().reverse().map(([y, v]) => el('tr', [el('td', y), ...Array.from({ length: 12 }, (_, i) => { const x = months[y][i]; return x == null ? el('td', '') : heat(x, 0.12, num(Math.round(x * 100) || 0, 0)) }), heat(v, 0.4, num(Math.round(v * 100), 0))])))

// 调仓记录：调整前后整个账户的比例
const SAY = [['红利信号涨到位，卖出', '红利 ETF 涨到位，卖出一半价值100'], ['红利信号跌到位，买入', '红利 ETF 跌到位，买回一半价值100'], ['红利信号卖后又涨 10%，认错买回', '红利 ETF 卖后又涨 10%，买回一半价值100'], ['红利信号从高点回落 10%，卖出', '红利 ETF 从高点回落 10%，卖出一半价值100']]
const say = text => SAY.reduce((a, [from, to]) => a.replace(from, to), text)
if (plan.moves.length) $('planWhy').append(...plan.why.map(([kind, why]) => el('li', `${kind}：${say(why)}`)))
else $('planWhy').hidden = true
;['planWhy', 'planNote'].forEach(id => tidy($(id)))
const index = new Map(rows.map((r, i) => [r.d, i]))
const bar = r => el('div', r.w8.map((v, i) => v >= 0.003 ? el('i', null, { style: `flex:${v};background:var(--${KEYS8[i]})` }) : '').filter(Boolean))
const brief = w => [['纳指', w[0]], ['标普', w[1]], ['成长', w[2] + w[3]], ['价值100', w[4]], ['国债和货币', w[5] + w[6]]].map(([n, v]) => `${n} ${Math.round(v * 100)}`).join('，')
const ORDER = ['美股', '闲钱', 'A 股', '换 ETF']
const byDay = new Map()
D.trades.forEach(x => byDay.set(x[0], [...(byDay.get(x[0]) || []), x]))
const logs = [...byDay].reverse()
let open = false
const FEW = small() ? 3 : 8
function records() {
  $('log').replaceChildren(...logs.slice(0, open ? logs.length : FEW).map(([d, list], n, all) => {
    const i = index.get(d), after = rows[i], before = d > D.base && i === live + 1 ? null : i ? rows[i - 1] : null
    const lever = before && list.find(x => x[3])
    // 美股在前，闲钱在后；同一个原因只说一遍
    const parts = [...list].sort((a, b) => ORDER.indexOf(a[1]) - ORDER.indexOf(b[1])).map(x => {
      let text = say(x[2])
      if (x[1] === '闲钱') { const [cause, act] = text.split('，'); if (list.some(y => y !== x && y[2].includes(cause))) text = act }
      return `${x[1]}：${text}${x === lever && x[3][0] !== x[3][1] ? `，倍数从 ${x[3][0].toFixed(2)} ${x[3][1] > x[3][0] ? '升' : '降'}到 ${x[3][1].toFixed(2)}` : ''}`
    })
    const why = parts.join('；')
    const bars = el('div', [...(before ? [el('span', '前'), bar(before)] : []), el('span', '后'), bar(after)], { class: 'bars', role: 'img', 'aria-label': (before ? `调整前 ${brief(before.w)}；` : '') + `调整后 ${brief(after.w)}` })
    return el('li', [el('time', d, { datetime: d }), el('p', [why, el('span', `调后 ${brief(after.w)}`)]), bars], open && (!n || all[n - 1][0].slice(0, 4) !== d.slice(0, 4)) ? { 'data-year': d.slice(0, 4) + ' 年' } : {})
  }))
  tidy($('log'))
  $('more').textContent = open ? `只看最近 ${FEW} 天` : `显示全部 ${logs.length} 天`
}
$('tradeNote').textContent = `平均每年约 ${Math.round(logs.length / ((time(D.asof) - time(rows[0].d)) / 864e5 / 365.25))} 天有调整。${D.base} 及以前是回测。`
tidy($('tradeNote'))
$('more').onclick = () => { open = !open; records(); if (!open) $('ledger').scrollIntoView() }
records()
const root = document.documentElement, label = () => { document.querySelector('meta[name=theme-color]').content = getComputedStyle(root).getPropertyValue('--wine').trim(); $('theme').textContent = root.dataset.theme === 'dark' ? '浅色' : '深色' }
$('theme').onclick = () => { root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'; store.set('gr50-theme', root.dataset.theme); label() }
label()

// 顶栏标出正在看的分区
const parts = [...document.querySelectorAll('.parts a')].map(a => [a, document.querySelector(a.hash)])
const spy = () => {
  const end = innerHeight + scrollY >= root.scrollHeight - 2, now = end ? parts.at(-1) : parts.map(p => [p, p[1].getBoundingClientRect().top]).filter(q => q[1] < 160).sort((a, b) => a[1] - b[1]).at(-1)?.[0]
  $('bar').classList.toggle('stuck', scrollY > 4)
  parts.forEach(p => p === now ? p[0].setAttribute('aria-current', 'true') : p[0].removeAttribute('aria-current'))
}
addEventListener('scroll', spy, { passive: true })
spy()
