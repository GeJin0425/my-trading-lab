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
  // 每行：日期、趋势版、中证红利、CR18、五项仓位、偏离、RSI、红利状态、三条均线距离、费用、沪深300全收益、旧规则净值、
  // 5 天涨幅、急涨门槛、急涨是否有效
  const [NAV, DIV, CR18, W, DEV, RSI, STATE, GATE, CSI, OLD, GAIN, NEED, SURGE] = [1, 2, 3, 4, 9, 10, 11, 12, 16, 17, 18, 19, 20]
  const assets = [
    { name: '创业板', etf: '159915', c: 'accent' },
    { name: '科创50', etf: '588000', c: 'violet' },
    { name: '红利', etf: '515180', c: 'orange' },
    { name: '十年国债', etf: '511260', c: 'blue' },
    { name: '货币基金', etf: '511880', c: 'cash' },
  ]
  const lines = [
    { name: '趋势版', k: NAV, c: 'accent' },
    { name: 'CR18 原版', k: CR18, c: 'violet' },
    { name: '中证红利', k: DIV, c: 'orange' },
    { name: '沪深300全收益', k: CSI, c: 'blue' },
    { name: '旧规则', k: OLD, c: 'cash' },
  ]
  const titles = {
    overview: '创业板与红利轮动',
    signals: '信号',
    ledger: '调仓记录',
    returns: '收益分析',
    guide: '策略说明',
  }
  const pct = (v, n = 1, plus = false) => {
    const text = (Math.abs(v) * 100).toFixed(n) + '%'
    if (!Number(text.slice(0, -1))) return text
    return (v < 0 ? '−' : plus ? '+' : '') + text
  }
  // 只要数字，不带百分号。四舍五入后是 0 就不带负号。
  const num = (v, n) => pct(v, n).slice(0, -1)
  const sign = (v) => (v > 0.00005 ? 'pos' : v < -0.00005 ? 'neg' : '')
  const growth = (w) => w[0] + w[1]
  const guard = (w) => w[3] + w[4]
  const weights = (d) => d.slice(W, W + 5)
  const span = (a, b) => (Date.parse(dates[b]) - Date.parse(dates[a])) / 86400000 / 365.25
  const find = (iso) => Math.max(0, dates.findLastIndex((d) => d <= iso))
  const launch = find(live.launch)

  let i = last
  let a = 0
  let range = 'all'
  let plot = 'nav'
  let tab = 'overview'
  let timer

  function toast(text) {
    $('toast').textContent = text
    $('toast').hidden = false
    clearTimeout(timer)
    timer = setTimeout(() => ($('toast').hidden = true), 2200)
  }
  function press(id, key, value) {
    for (const b of $(id).querySelectorAll('button'))
      b.setAttribute('aria-pressed', b.dataset[key] === value)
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

  function showPlan() {
    const p = live.pending
    const box = $('plan')
    const when = live.next.slice(5).replace('-', ' 月 ').replace(/^0/, '').replace(/ 0/, ' ') + ' 日'
    box.classList.toggle('act', !!p)
    if (p) {
      const now = weights(days[last])
      const move = (name, x, y) => `<div><span class="muted small">${name}</span><b>${pct(x, 0)} → ${pct(y, 0)}</b></div>`
      box.innerHTML = `<div><h2>${when}收盘前调仓</h2><p class="muted">${p.why.join('；')}。</p></div>
        <div class="moves">${move('成长', growth(now), growth(p.weights))}${move('红利', now[2], p.weights[2])}${move('防守', guard(now), guard(p.weights))}</div>`
    } else {
      const m = live.nextMonthEnd.slice(5).replace(/^0/, '').replace('-0', '-').replace('-', ' 月 ')
      box.innerHTML = `<div><h2>${when}不用调仓</h2><p class="muted">下一次月底定仓看 ${m} 日收盘。急涨、站满三条线和红利信号每天都看。</p></div><a href="#signals">看信号离触发多远 →</a>`
    }
    // 最近一次收盘后过了太久还没更新，就提醒。
    const late = Date.now() > Date.parse(live.next + 'T15:00:00+08:00') + 18 * 3600000
    $('stale').hidden = !late
    $('stale').textContent = late ? `　数据可能没更新，下一个交易日 ${live.next} 已经过了` : ''
  }

  function metrics() {
    const [s, , d, h] = lines.map((l) => stats(l.k, a, last))
    const long = s.cagr !== null
    const card = (name, value, cls, note) =>
      `<div class="kpi"><span>${name}</span><b class="${cls}">${value}</b>${note.map((n) => `<span>${n}</span>`).join('')}</div>`
    const both = (f) => [`中证红利 ${f(d)}`, `沪深300 ${f(h)}`]
    const ahead = (x) => (long ? s.cagr - x.cagr : s.gain - x.gain)
    $('metrics').innerHTML =
      card('趋势版收益', pct(s.gain, 1, true), sign(s.gain), both((x) => pct(x.gain, 1, true))) +
      card('年化收益', long ? pct(s.cagr, 1, true) : '—', long ? sign(s.cagr) : 'muted',
        long ? both((x) => pct(x.cagr, 1, true)) : ['不满一年不算']) +
      card(long ? '每年比红利多' : '比红利多', num(ahead(d), 1) + ' 点', sign(ahead(d)),
        [`比沪深300多 ${num(ahead(h), 1)} 点`]) +
      card('最大回撤', pct(s.dd), '', both((x) => pct(x.dd))) +
      card('年化波动', s.vol === null ? '—' : pct(s.vol), s.vol === null ? 'muted' : '',
        s.vol === null ? ['天数太少'] : both((x) => pct(x.vol)))
    $('period').textContent = `${dates[a]} 至 ${dates[last]}，${last - a} 个交易日`
  }

  function chart() {
    const part = days.slice(a)
    const pick = (j) => select(a + j)
    const base = { dates: dates.slice(a), idx: i - a, pick }
    const flag = launch > a ? { i: launch - a, name: '上线' } : null
    let list
    let options
    if (plot === 'weight') {
      list = assets.map((s, k) => ({ ...s, v: part.map((d) => d[W + k]) }))
      options = { stack: true, fmt: (v) => pct(v, 1), axis: (v) => pct(v, 0) }
    } else if (plot === 'dd') {
      list = lines.map((l) => ({ ...l, v: drawdown(part.map((d) => d[l.k])) }))
      options = { fmt: (v) => pct(v), axis: (v) => pct(v, 0) }
    } else if (plot === 'rel') {
      const b = part[0]
      const over = (name, c, k, base) => ({ name, c, v: part.map((d) => d[k] / b[k] / (d[base] / b[base])) })
      list = [
        over('趋势版 ÷ 中证红利', 'orange', NAV, DIV),
        over('趋势版 ÷ 沪深300', 'blue', NAV, CSI),
        over('CR18 ÷ 中证红利', 'violet', CR18, DIV),
        over('趋势版 ÷ 旧规则', 'cash', NAV, OLD),
      ]
      options = { fmt: (v) => v.toFixed(3), axis: (v) => v.toFixed(2), refs: [{ value: 1, c: 'muted', name: '和基准一样' }] }
    } else {
      list = lines.map((l) => ({ ...l, v: part.map((d) => d[l.k] / part[0][l.k]) }))
      list[0].fill = true
      options = { log: true, fmt: (v) => v.toFixed(3), axis: (v) => String(+v.toFixed(2)) }
    }
    series = { list, fmt: options.fmt }
    window.drawChart($('chart'), { ...base, lines: list, flag, ...options })
  }
  let series
  function legend() {
    const j = i - a
    $('legend').innerHTML = series.list
      .map((s) => `<span><i style="background:var(--${s.c})"></i>${s.name} <b>${series.fmt(s.v[j])}</b></span>`)
      .join('')
  }

  function mix() {
    const d = days[i]
    const w = weights(d)
    $('holdDate').textContent = dates[i]
    $('mix').innerHTML =
      `<div class="bar" role="img" aria-label="${assets.map((s, k) => s.name + pct(w[k], 0)).join('，')}">${assets.map((s, k) => (w[k] > 0.0005 ? `<i style="width:${w[k] * 100}%;background:var(--${s.c})"></i>` : '')).join('')}</div>` +
      assets
        .map((s, k) => `<div class="asset ${w[k] < 0.0005 ? 'off' : ''}"><i class="key" style="background:var(--${s.c})"></i>${s.name}<b>${pct(w[k])}</b></div>`)
        .join('') +
      `<p class="why">${reason(d)}</p>`
  }
  function reason(d) {
    const n = d.slice(GATE, GATE + 3).filter((g) => g > 0).length
    const t = DATA.trades.findLast((x) => x.exec <= d[0])
    return `创业板站上 ${n} 条均线，${d[SURGE] ? '急涨还在有效期，' : ''}红利信号那一半${d[STATE] ? '持有中' : '已卖出'}。${t ? `上次调仓 ${t.exec}。` : ''}`
  }
  function allocation() {
    const cash = Number($('cash').value)
    const ok = Number.isFinite(cash) && cash > 0 && cash <= 1e12
    const w = weights(days[i])
    const money = (v) => v.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
    $('allocation').innerHTML =
      `<thead><tr><th>资产</th><th>示例 ETF</th><th>占比</th><th>金额（元）</th></tr></thead><tbody>` +
      assets
        .map((s, k) => `<tr><td><i class="key" style="background:var(--${s.c})"></i>${s.name}</td><td>${s.etf}</td><td>${pct(w[k])}</td><td>${ok ? money(cash * w[k]) : '—'}</td></tr>`)
        .join('') +
      '</tbody>'
  }

  function readDay() {
    const d = days[i]
    const move = i ? d[NAV] / days[i - 1][NAV] - 1 : 0
    $('date').value = dates[i]
    $('prev').disabled = i === 0
    $('next').disabled = $('latest').disabled = i === last
    $('scrub').min = a
    $('scrub').max = last
    $('scrub').value = i
    $('dayRead').innerHTML = `${dates[i]}　当天 <b class="${sign(move)}">${pct(move, 2, true)}</b>　点图或拖动滑块可以看任何一天`
    if (tab !== 'overview') return
    mix()
    allocation()
    legend()
    $('quick').innerHTML = window.TrendViews.growthCard(i) + window.TrendViews.dividendCard(i)
    $('chart').selectIndex?.(i - a)
  }

  function render() {
    for (const v of document.querySelectorAll('.view')) v.hidden = v.id !== 'view-' + tab
    for (const t of $('tabs').children)
      t.hash === '#' + tab ? t.setAttribute('aria-current', 'page') : t.removeAttribute('aria-current')
    $('title').textContent = titles[tab]
    document.title = tab === 'overview' ? '趋势版 · 创业板与红利轮动' : `${titles[tab]} · 趋势版`
    $('cal').hidden = !['overview', 'signals'].includes(tab)
    if (tab === 'overview') {
      press('ranges', 'r', range)
      press('plots', 'p', plot)
      const early = $('ranges').querySelector('[data-r=launch]')
      early.disabled = launch >= last
      early.title = launch >= last ? '下一个交易日收盘后就有' : ''
      showPlan()
      metrics()
      chart()
    } else window.TrendViews[tab](i)
    readDay()
  }
  function select(j) {
    i = Math.min(last, Math.max(0, j))
    if (tab === 'signals') return render()
    if (i < a) {
      a = 0
      range = 'all'
      render()
    } else readDay()
  }
  function setRange(r) {
    range = r
    const year = { '1y': 1, '3y': 3, '5y': 5 }[r]
    if (r === 'launch') a = launch
    else if (year) a = find(`${+dates[last].slice(0, 4) - year}${dates[last].slice(4)}`)
    else a = 0
    if (i < a) i = last
    render()
  }

  window.Trend = { num, days, dates, live, last, launch, lines, assets, pct, sign, growth, guard, weights, stats, span, find, drawdown, NAV, DIV, CR18, CSI, W, DEV, RSI, STATE, GATE, GAIN, NEED, SURGE, select }

  $('asof').textContent = dates[last]
  $('date').min = dates[0]
  $('date').max = dates[last]
  $('prev').onclick = () => select(i - 1)
  $('next').onclick = () => select(i + 1)
  $('latest').onclick = () => select(last)
  $('date').onchange = (e) => {
    const v = e.target.value
    if (!v || v < dates[0] || v > dates[last]) {
      toast('这一天没有数据')
      return readDay()
    }
    const j = find(v)
    if (dates[j] !== v) toast(`${v} 不是交易日，显示 ${dates[j]}`)
    select(j)
  }
  $('scrub').oninput = (e) => select(+e.target.value)
  $('cash').oninput = allocation
  $('ranges').onclick = (e) => e.target.dataset.r && setRange(e.target.dataset.r)
  $('plots').onclick = (e) => {
    if (!e.target.dataset.p) return
    plot = e.target.dataset.p
    render()
  }
  $('export').title = '下载每日净值、仓位和信号（CSV）'
  $('export').onclick = () => {
    const head = ['交易日', '趋势版净值', '中证红利净值', 'CR18原版净值', ...assets.map((s) => s.name + '仓位'), '510880偏离250日均线', 'RSI14', '红利信号(0卖出 1持有 2认错买回)', '创业板距120日线', '创业板距200日线', '创业板距300日线', '当日费用占比', '沪深300全收益净值', '旧规则净值', '创业板5天涨幅', '急涨门槛', '急涨有效']
    const url = URL.createObjectURL(new Blob(['\ufeff' + [head, ...days].map((r) => r.join(',')).join('\r\n')], { type: 'text/csv;charset=utf-8' }))
    const link = Object.assign(document.createElement('a'), { href: url, download: `趋势版_${dates[last]}.csv` })
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 5000)
  }
  const label = () => ($('theme').textContent = document.documentElement.dataset.theme === 'dark' ? '浅色' : '深色')
  $('theme').onclick = () => {
    const mode = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'
    document.documentElement.dataset.theme = mode
    try {
      localStorage.setItem('trend-theme', mode)
    } catch {}
    label()
  }
  label()
  const route = () => {
    const want = location.hash.slice(1)
    tab = Object.hasOwn(titles, want) ? want : 'overview'
    render()
  }
  window.addEventListener('hashchange', () => {
    route()
    window.scrollTo(0, 0)
  })
  let width = innerWidth
  window.addEventListener('resize', () => {
    if (innerWidth === width) return
    width = innerWidth
    render()
  })
  route()
})()
