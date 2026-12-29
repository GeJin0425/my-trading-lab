;(() => {
  const $ = (id) => document.getElementById(id)
  if (typeof DATA === 'undefined') {
    $('error').hidden = false
    $('error').textContent = '没读到数据，请刷新页面。'
    return
  }
  const { days, live } = DATA
  const last = days.length - 1
  const dates = days.map((d) => d[0])
  // 每行：日期、CR18、中证红利、沪深300全收益、五项仓位、偏离、RSI、红利状态、三条均线距离、费用、
  // 5 天涨幅、急涨门槛、急涨是否有效
  const [NAV, DIV, CSI, W, DEV, RSI, STATE, GATE, GAIN, NEED, SURGE] = [1, 2, 3, 4, 9, 10, 11, 12, 16, 17, 18]
  const assets = [
    { name: '创业板', etf: '159915', c: 'cy' },
    { name: '科创50', etf: '588000', c: 'kc' },
    { name: '红利', etf: '515180', c: 'red' },
    { name: '十年国债', short: '国债', etf: '511260', c: 'bond' },
    { name: '货币基金', short: '货币', etf: '511880', c: 'cash' },
  ]
  const lines = [
    { name: 'CR18', short: 'CR18', k: NAV, c: 'cr', w: 2.4 },
    { name: '中证红利', short: '中证红利', k: DIV, c: 'red', w: 1.5 },
    { name: '沪深300全收益', short: '沪深300', k: CSI, c: 'csi', w: 1.5 },
  ]
  const pct = (v, n = 1, plus = false) => {
    const text = (Math.abs(v) * 100).toFixed(n) + '%'
    if (!Number(text.slice(0, -1))) return text
    return (v < 0 ? '−' : plus ? '+' : '') + text
  }
  // 只要数字，不带百分号。四舍五入后是 0 就不带负号。
  const num = (v, n) => pct(v, n).slice(0, -1)
  const cn = (d) => `${+d.slice(5, 7)} 月 ${+d.slice(8)} 日`
  const growth = (w) => w[0] + w[1]
  const guard = (w) => w[3] + w[4]
  const weights = (d) => d.slice(W, W + 5)
  const span = (a, b) => (Date.parse(dates[b]) - Date.parse(dates[a])) / 86400000 / 365.25
  const find = (iso) => Math.max(0, dates.findLastIndex((d) => d <= iso))
  const back = (years) => find(`${+dates[last].slice(0, 4) - years}${dates[last].slice(4)}`)
  const launch = find(live.launch)
  const money = (v) => Math.round(v).toLocaleString('en-US')

  let i = last // 正在看哪一天的仓位和信号
  let a = 0 // 图从哪天开始
  let plot = 'nav'
  let timer

  function toast(text) {
    $('toast').textContent = text
    $('toast').hidden = false
    clearTimeout(timer)
    timer = setTimeout(() => ($('toast').hidden = true), 2200)
  }
  function press(id, key, value) {
    for (const b of $(id).querySelectorAll('button')) b.setAttribute('aria-pressed', b.dataset[key] === value)
  }
  function drawdown(v) {
    let peak = v[0]
    return v.map((x) => x / (peak = Math.max(peak, x)) - 1)
  }
  function stats(k, from, to) {
    const v = days.slice(from, to + 1).map((d) => d[k])
    const r = v.slice(1).map((x, j) => x / v[j] - 1)
    const gain = v.at(-1) / v[0] - 1
    const avg = r.reduce((s, x) => s + x, 0) / r.length
    const years = span(from, to)
    return {
      gain,
      cagr: years >= 0.95 ? (1 + gain) ** (1 / years) - 1 : null,
      dd: drawdown(v).reduce((m, x) => Math.min(m, x), 0),
      vol: r.length > 20 ? Math.sqrt((r.reduce((s, x) => s + (x - avg) ** 2, 0) / (r.length - 1)) * 244) : null,
    }
  }
  window.Trend = { days, dates, live, last, lines, assets, pct, num, cn, growth, guard, weights, stats, span, find, press, NAV, DIV, CSI, DEV, RSI, STATE, GATE, GAIN, NEED, SURGE }
  const { holding, triggers, returns, yearChart, ledger, GATES, BUY, SELL } = window.TrendViews
  const { plot: draw } = window.TrendCharts

  function next() {
    const p = live.pending
    $('next').classList.toggle('act', !!p)
    if (p) {
      const now = weights(days[last])
      const move = (name, x, y) => `<div><span>${name}</span><b>${pct(x, 0)} 到 ${pct(y, 0)}</b></div>`
      $('next').innerHTML = `<h2>${cn(live.next)}收盘前调仓</h2><p>${p.why.join('；')}。</p>
        <div class="moves">${move('成长', growth(now), growth(p.weights))}${move('红利', now[2], p.weights[2])}${move('防守', guard(now), guard(p.weights))}</div>`
    } else $('next').innerHTML = `<h2>${cn(live.next)}不用调仓</h2><p>红利是底仓，成长走强才上车，市场太颠就减仓。下一次月底定仓看 ${cn(live.nextMonthEnd)}收盘。急涨、站满三条线和红利信号每天都看。</p>`
    // 最近一次收盘后过了太久还没更新，就提醒。
    const late = Date.now() > Date.parse(live.next + 'T15:00:00+08:00') + 18 * 3600000
    $('next').insertAdjacentHTML('beforeend', `<p>截至 ${live.asof} 收盘。${late ? `<span class="warn">下一个交易日 ${live.next} 已经过了，数据可能没更新。</span>` : ''}</p>`)
  }

  // 封面：左边是选中那段时间的年化，右边每列是一段时间，点一列，大数字和下面的图都跟着换。
  const periods = [['全部', 0], ['10 年', back(10)], ['5 年', back(5)], ['3 年', back(3)], ['1 年', back(1)]].map(([name, from]) => ({ name, from, s: lines.map((l) => stats(l.k, from, last)) }))
  function score() {
    const on = (p) => (p.from === a ? ' class="on"' : '')
    const key = (l) => `<i class="key" style="background:var(--${l.c})"></i>${l.short}`
    $('score').innerHTML =
      `<tr><th></th>${periods.map((p, k) => `<th scope="col" data-i="${k}"${on(p)}><button type="button" aria-pressed="${p.from === a}">${p.name}</button></th>`).join('')}</tr>` +
      lines.map((l, k) => `<tr><td>${key(l)}</td>${periods.map((p, n) => `<td data-i="${n}"${on(p)}>${k ? pct(p.s[k].cagr) : `${num(p.s[0].cagr, 1)}<small>%</small>`}</td>`).join('')}</tr>`).join('')
    const now = periods.find((p) => p.from === a)
    const s = now ? now.s : lines.map((l) => stats(l.k, a, last))
    const long = s[0].cagr !== null
    const big = num(long ? s[0].cagr : s[0].gain, 1)
    $('heroLabel').textContent = a === launch ? '上线后累计收益' : a === 0 ? '2012 年以来，年化收益' : now.name === '1 年' ? '近 1 年收益' : `近 ${now.name}，年化收益`
    $('hero').className = big.length > 4 ? 'hero long' : 'hero'
    $('hero').innerHTML = `${big}<small>%</small>`
    $('heroNote').innerHTML = `1 万元变成 <b>${money(1e4 * (1 + s[0].gain))}</b> 元，同期中证红利是 ${money(1e4 * (1 + s[1].gain))} 元。<br />中途最多跌过 ${pct(-s[0].dd)}，中证红利跌过 ${pct(-s[1].dd)}。`
    const cells = (name, get) => `<tr><td>${name}</td>${s.map((x) => `<td>${get(x)}</td>`).join('')}</tr>`
    $('stats').innerHTML = `<tr><th></th>${lines.map((l) => `<th>${key(l)}</th>`).join('')}</tr>` + cells('最大回撤', (x) => pct(x.dd)) + cells('波动', (x) => (x.vol === null ? '—' : pct(x.vol))) +
      cells('收益回撤比', (x) => (x.cagr === null || !x.dd ? '—' : (x.cagr / -x.dd).toFixed(2).replace('-', '−')))
  }
  // 封面下面的色带永远是最新仓位；查历史某一天时，那天的仓位在“仓位”一节里
  function band() {
    const w = weights(days[last])
    $('band').innerHTML = assets.map((s, k) => (w[k] > 0.0005 ? `<i class="${s.c}" style="flex:${w[k]} 0 0;background:var(--${s.c})"><span>${s.short ?? s.name} <b>${pct(w[k], 0)}</b></span></i>` : '')).join('')
    $('band').setAttribute('aria-label', '现在的仓位：' + assets.map((s, k) => `${s.name} ${pct(w[k])}`).join('，'))
    $('lands').innerHTML = [['成长', growth(w)], ['红利', w[2]], ['防守', guard(w)]].map(([name, v]) => `<p>${name} <b>${pct(v, 0)}</b></p>`).join('')
  }
  const fit = () => $('band').querySelectorAll('span').forEach((x) => (x.style.visibility = x.offsetLeft + x.offsetWidth + 1 > x.parentNode.clientWidth ? 'hidden' : ''))
  $('score').onclick = (e) => {
    const cell = e.target.closest('[data-i]')
    if (!cell) return
    const k = +cell.dataset.i
    range(periods[k].from)
    if (e.target.tagName === 'BUTTON') $('score').querySelectorAll('button')[k].focus()
  }

  function charts() {
    const part = days.slice(a)
    const base = { dates: dates.slice(a), idx: i < last ? i - a : -1, pick: (j) => select(a + j) }
    const flag = launch > a && last - launch > 20 ? launch - a : -1
    const [s, d, h] = lines.map((l) => stats(l.k, a, last))
    const long = s.cagr !== null
    const lead = (x) => (long ? s.cagr - x.cagr : s.gain - x.gain)
    const more = (x) => `${lead(x) < 0 ? '少' : '多'} ${num(Math.abs(lead(x)), 1)} 个百分点`
    $('period').innerHTML = `${dates[a]} 至 ${dates[last]}，CR18 累计 ${pct(s.gain, Math.abs(s.gain) < 1 ? 1 : 0, true)}，${long ? '每年' : ''}比红利${more(d)}，比沪深300${more(h)}。`
    press('plots', 'p', plot)
    const right = innerWidth > 760 ? 72 : 62
    if (plot === 'nav') {
      $('navTitle').textContent = '投入 1 元，变成多少'
      draw($('navPlot'), { ...base, flag, right, ends: true, log: true, label: '净值', fmt: (v) => v.toFixed(2), axis: (v) => String(+v.toFixed(2)),
        lines: lines.map((l) => ({ ...l, v: part.map((x) => x[l.k] / part[0][l.k]) })) })
    } else {
      $('navTitle').textContent = '同样的钱，CR18 是基准的几倍'
      draw($('navPlot'), { ...base, flag, right, ends: true, label: '和基准比', fmt: (v) => v.toFixed(3), axis: (v) => v.toFixed(2), refs: [{ v: 1, name: '一样' }],
        lines: lines.slice(1).map((l) => ({ ...l, w: 2, name: '÷ ' + l.short, short: '÷ ' + l.short.slice(-5), v: part.map((x) => x[NAV] / part[0][NAV] / (x[l.k] / part[0][l.k])) })) })
    }
    const falls = lines.map((l) => ({ ...l, w: l.k === NAV ? 1.7 : 1, area: l.k === NAV, v: drawdown(part.map((x) => x[l.k])) }))
    draw($('ddPlot'), { ...base, right, top: 0, label: '回撤', fmt: (v) => pct(v), axis: (v) => pct(v, 0), lines: falls })
    draw($('weightPlot'), { ...base, stack: true, label: '各资产仓位', fmt: (v) => pct(v), axis: (v) => pct(v, 0), lines: assets.map((s, k) => ({ ...s, v: part.map((x) => x[W + k]) })) })
    draw($('gatePlot'), { ...base, left: 62, rowH: 26, label: '成长信号', read: (j) => [...GATES.map((g, k) => [`离 ${g} 日线`, pct(part[j][GATE + k], 1, true)]), ['急涨', part[j][SURGE] ? '有效' : '没有']],
      rows: [{ name: '急涨', c: 'cr', on: part.map((x) => x[SURGE]) }, ...GATES.map((g, k) => ({ name: `${g} 日线`, c: 'cy', on: part.map((x) => x[GATE + k] > 0) }))] })
    draw($('devPlot'), { ...base, right: 66, label: '红利信号', fmt: (v) => pct(v, 1, true), axis: (v) => pct(v, 0), refs: [{ v: SELL, name: '+6% 卖' }, { v: BUY, name: '−2.5% 买' }],
      lines: [{ name: '离 250 日线', c: 'red', v: part.map((x) => x[DEV]) }], rows: [{ c: 'red', on: part.map((x) => x[STATE] > 0) }],
      read: (j) => [['离 250 日线', pct(part[j][DEV], 1, true)], ['RSI', part[j][RSI].toFixed(0)], ['信号那一半', part[j][STATE] ? '拿着' : '已卖出']] })
    yearChart()
  }

  function day() {
    $('date').value = dates[i]
    $('prev').disabled = i === 0
    $('after').disabled = i === last
    const move = i ? days[i][NAV] / days[i - 1][NAV] - 1 : 0
    const since = stats(NAV, launch, last)
    $('picked').innerHTML = i < last
      ? `选中 ${dates[i]}，CR18 当天 ${pct(move, 2, true)}。下面的仓位和买卖距离都是那一天的。<button type="button" class="more" data-latest>回到最新</button>`
      : `点图可以看任何一天的仓位和信号。${live.launch} 以前是回测，之后每天用真实收盘往后算${last > launch ? `，到现在 ${pct(since.gain, 2, true)}，同期红利 ${pct(stats(DIV, launch, last).gain, 2, true)}。${a === launch ? '' : '<button type="button" class="more" data-launch>只看上线以来</button>'}` : '。'}`
    holding(i)
    triggers(i)
    for (const id of ['navPlot', 'ddPlot', 'weightPlot', 'gatePlot', 'devPlot']) $(id).mark?.(i < last ? i - a : -1)
  }
  function select(j) {
    i = Math.min(last, Math.max(0, j))
    if (i < a) return range(0)
    day()
  }
  function range(from) {
    a = from
    if (i < a) i = last
    score()
    fit()
    charts()
    day()
  }

  $('date').min = dates[0]
  $('date').max = dates[last]
  $('prev').onclick = () => select(i - 1)
  $('after').onclick = () => select(i + 1)
  $('date').onchange = (e) => {
    const v = e.target.value
    if (!v || v < dates[0] || v > dates[last]) {
      toast('这一天没有数据')
      return day()
    }
    const j = find(v)
    if (dates[j] !== v) toast(`${v} 不是交易日，显示 ${dates[j]}`)
    select(j)
  }
  $('picked').onclick = (e) => {
    if ('latest' in e.target.dataset) select(last)
    if ('launch' in e.target.dataset) range(launch)
  }
  $('cash').oninput = () => holding(i)
  $('plots').onclick = (e) => {
    if (!e.target.dataset.p) return
    plot = e.target.dataset.p
    charts()
  }
  $('export').onclick = () => {
    const head = ['交易日', 'CR18净值', '中证红利净值', '沪深300全收益净值', ...assets.map((s) => s.name + '仓位'), '510880偏离250日均线', 'RSI14', '红利信号(0卖出 1持有 2认错买回)', '创业板距120日线', '创业板距200日线', '创业板距300日线', '当日费用占比', '创业板5天涨幅', '急涨门槛', '急涨有效']
    const url = URL.createObjectURL(new Blob(['\ufeff' + [head, ...days].map((r) => r.join(',')).join('\r\n')], { type: 'text/csv;charset=utf-8' }))
    const link = Object.assign(document.createElement('a'), { href: url, download: `CR18_趋势版_${dates[last]}.csv` })
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 5000)
  }
  const root = document.documentElement
  const label = () => {
    $('theme').textContent = root.dataset.theme === 'dark' ? '浅色' : '深色'
    document.querySelector('meta[name=theme-color]').content = getComputedStyle(root).getPropertyValue('--field').trim()
  }
  label()
  $('theme').onclick = () => {
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'
    label()
    try {
      localStorage.setItem('trend-theme', root.dataset.theme)
    } catch {}
  }

  next()
  band()
  $('weightLegend').innerHTML = assets.map((s) => `<span><i class="dot" style="background:var(--${s.c})"></i>${s.name}</span>`).join('')
  returns()
  ledger()
  // 手机上先收起几块，电脑上一直展开
  const phone = matchMedia('(max-width: 760px)')
  const folds = document.querySelectorAll('.fold')
  const fold = () => folds.forEach((d) => (d.open = !phone.matches))
  fold()
  phone.addEventListener('change', fold)
  range(0)
  $('signalFold').addEventListener('toggle', () => {
    if (!$('signalFold').open) return
    charts()
    day()
  })
  // 内容是脚本填的，填完再跳到链接指定的分区。旧链接 #signals、#ledger、#returns、#guide 都还能用。
  const target = location.hash.length > 1 && $(location.hash.slice(1))
  if (target) target.scrollIntoView()
  let width = innerWidth
  addEventListener('resize', () => {
    if (innerWidth === width) return
    width = innerWidth
    charts()
    day()
  })

  // 顶栏标出正在看的分区
  const parts = [...document.querySelectorAll('.parts a')].map((x) => [x, document.querySelector(x.hash)])
  const spy = () => {
    const bottom = innerHeight + scrollY >= root.scrollHeight - 2
    const near = parts.filter(([, box]) => box.getBoundingClientRect().top < 160).at(-1)
    const at = bottom ? parts.at(-1) : near
    $('bar').classList.toggle('stuck', scrollY > 4)
    for (const p of parts) p === at ? p[0].setAttribute('aria-current', 'true') : p[0].removeAttribute('aria-current')
  }
  addEventListener('scroll', spy, { passive: true })
  spy()

  // 宝相花：和 UR30 封面同一种细线网。每片花瓣由两组线交叉绕着瓣身织成，不描轮廓，边上线自然变密，看着就鼓起来。
  const TAU = 2 * Math.PI
  const steps = (n, f) => Array.from({ length: n }, (_, k) => f(k))
  const trace = (p) => 'M' + p.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join('L')
  const curve = (p, q, r, s) => steps(24, (k) => [0, 1].map((c) => {
    const [t, u] = [k / 24, 1 - k / 24]
    return u * u * u * p[c] + 3 * u * u * t * q[c] + 3 * u * t * t * r[c] + t * t * t * s[c]
  }))
  // 半边花瓣：[离中线多宽, 离瓣根多高]，按长度均匀取 60 个点
  const raw = [...curve([0, 0], [0.5, 0.06], [0.82, 0.4], [0.6, 0.7]), ...curve([0.6, 0.7], [0.42, 0.9], [0.13, 0.9], [0, 1.1]), [0, 1.1]]
  const along = raw.reduce((sum, p, i) => [...sum, i ? sum[i - 1] + Math.hypot(p[0] - raw[i - 1][0], p[1] - raw[i - 1][1]) : 0], [])
  const leaf = steps(60, (k) => {
    const d = (k / 59) * along.at(-1)
    const j = Math.max(1, along.findIndex((v) => v >= d - 1e-9))
    const t = (d - along[j - 1]) / (along[j] - along[j - 1])
    return [0, 1].map((c) => raw[j - 1][c] + (raw[j][c] - raw[j - 1][c]) * t)
  })
  // 一圈花瓣：瓣数、错开多少、瓣根离中心多远、多长、多宽、线数、绕多紧、深浅
  const petals = (n, turn, root, length, width, count, twist, o) => {
    const rib = leaf.map(([x, y]) => [x * width, root + y * length])
    let d = ''
    for (const dir of [1, -1])
      for (let k = 0; k < count; k++) {
        let run = []
        const flush = () => {
          if (run.length > 1) d += trace(run)
          run = []
        }
        rib.forEach(([x, y], i) => {
          const q = ((((k / count) * TAU + (dir * i * twist) / 59 + Math.PI) % TAU) + TAU) % TAU - Math.PI
          Math.abs(q) <= Math.PI / 2 ? run.push([x * Math.sin(q), y + 0.1 * x * Math.cos(q)]) : flush()
        })
        flush()
      }
    const edge = trace([...rib, ...rib.toReversed().map(([x, y]) => [-x, y])])
    return steps(n, (k) => `<g transform="rotate(${((k + turn) / n) * 360})"><path d="${edge}Z" fill="var(--field)" stroke="none"/><path d="${d}" opacity="${o}"/></g>`).join('')
  }
  const lace = (R, a, n, count, o, m) => `<path d="${steps(count, (k) => trace(steps(721, (i) => {
    const q = (i / 720) * TAU
    const r = R + a * Math.sin(n * q + (k / count) * TAU) * (0.72 + 0.28 * Math.cos(m * q))
    return [r * Math.cos(q), r * Math.sin(q)]
  }))).join('')}" opacity="${o}"/>`
  $('engraving').innerHTML = lace(456, 22, 56, 10, 0.5, 16) + petals(24, 0.5, 290, 128, 58, 20, 3, 0.5) + petals(16, 0, 236, 152, 82, 26, 3.2, 0.62) + petals(16, 0.5, 184, 152, 78, 26, 3.2, 0.74) +
    petals(8, 0, 112, 176, 126, 38, 3.4, 0.85) + petals(8, 0.5, 72, 164, 104, 34, 3.4, 0.95) + petals(8, 0, 38, 116, 60, 26, 3.2, 1) + '<circle r="54" fill="var(--field)" stroke="none"/>' + lace(44, 10, 16, 10, 1, 12) + lace(18, 10, 8, 8, 1, 12)
})()
