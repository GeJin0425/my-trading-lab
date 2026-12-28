;(() => {
  const $ = (id) => document.getElementById(id)
  if (typeof DATA === 'undefined') {
    $('error').hidden = false
    $('error').textContent = '未能读取研究数据。请刷新页面，离线使用时请保留全部文件。'
    return
  }
  const { days, months } = DATA,
    last = days.length - 1,
    dates = days.map((d) => d[0])
  const { draw, spark } = window.CRCharts
  const views = {
    overview: '中国轮动 18',
    signals: '轮动信号',
    ledger: '调仓记录',
    returns: '收益分析',
    guide: '策略手册',
  }
  const assets = [
    ['创业板指', '399606', 'accent'],
    ['科创 50', '000688CNY01', 'violet'],
    ['上证红利 ETF', '510880', 'orange'],
    ['国债 ETF', '511260', 'blue'],
    ['银华日利', '511880', 'cyan'],
    ['短融 ETF', '511360', 'cash'],
    ['控波现金', '零收益', 'muted'],
  ]
  const pct = (v, signed = false, n = 2) => (signed && v > 0 ? '+' : '') + (v * 100).toFixed(n) + '%'
  const sign = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '')
  const dec = (v) => v.toFixed(4)
  const key = (c) => `<i class="key" style="background:var(--${c})"></i>`
  const legend = (s, j, f) =>
    s.map((l) => `<span>${key(l.c)}${l.name} <b>${f(l.v[j])}</b></span>`).join('')
  const idxOf = (iso) =>
    Math.max(
      0,
      dates.findLastIndex((x) => x <= iso),
    )
  const plan = (d) => months.findLast((m) => m.exec <= d[0])
  const nextState = (d) =>
    d[0] === DATA.live?.asof
      ? DATA.live.nextState
      : d[12]
        ? +(d[10] < 0.06)
        : +(d[10] < -0.025 || d[11] < 30)
  const action = (d) =>
    d[12] ? (nextState(d) ? '继续持有红利' : '触发转防守') : nextState(d) ? '触发转红利' : '维持防守'
  const orders = days.map((d, i) => (i === 0 || d[18] ? i : -1)).filter((i) => i >= 0)
  let i = last,
    a = 0,
    b = last,
    tab = 'overview',
    plot = 'nav',
    range = 'all',
    series,
    fmt,
    changeTimer
  let toastTimer
  function toast(txt) {
    $('toast').textContent = txt
    $('toast').hidden = false
    clearTimeout(toastTimer)
    toastTimer = setTimeout(() => ($('toast').hidden = true), 2300)
  }
  const active = (id, attr, value) =>
    $(id)
      .querySelectorAll('button')
      .forEach((el) => {
        const on = el.dataset[attr] === value
        el.classList.toggle('active', on)
        el.setAttribute('aria-pressed', on)
      })
  function drawdowns(v) {
    let peak = v[0]
    return v.map((x) => x / (peak = Math.max(peak, x)) - 1)
  }
  function stats(v, years) {
    const r = v.slice(1).map((x, j) => x / v[j] - 1)
    const mean = r.reduce((a, x) => a + x, 0) / r.length
    const vol =
      r.length < 2
        ? null
        : Math.sqrt((r.reduce((a, x) => a + (x - mean) ** 2, 0) * 242) / (r.length - 1))
    return { gain: v.at(-1) - 1, cagr: v.at(-1) ** (1 / years) - 1, dd: Math.min(...drawdowns(v)), vol }
  }
  // Price P&L belongs to the incoming holdings. A change of weights at close
  // transfers capital between sleeves and is not a gain for either sleeve.
  function attribution(slice) {
    const start = slice[0][1],
      sum = Array(8).fill(0),
      exposure = Array(7).fill(0)
    let events = 0
    for (let j = 1; j < slice.length; j++) {
      const prev = slice[j - 1],
        row = slice[j],
        gross = row[1] / (1 - row[17])
      const pre = row[18] || row.slice(3, 10)
      if (row[18]) events++
      for (let k = 0; k < 7; k++) {
        exposure[k] += prev[k + 3] / (slice.length - 1)
        if (k !== 6) sum[k] += (pre[k] * gross - prev[k + 3] * prev[1]) / start
      }
      sum[7] -= (gross * row[17]) / start
    }
    const max = Math.max(0.00001, ...sum.map(Math.abs))
    const label = (v) => (Math.abs(v) < 0.000005 ? '0.000' : (v > 0 ? '+' : '') + (v * 100).toFixed(3))
    const sorted = sum.map((v, k) => ({ v, k })).sort((x, y) => y.v - x.v)
    const gain = slice.at(-1)[1] / start - 1
    $('attribution').innerHTML =
      `<div class="panelhead"><h2>区间收益贡献</h2><span class="meta">${slice[0][0]}　–　${slice.at(-1)[0]}</span></div>
    <div class="attrib-row attrib-head"><span>资产</span><span>平均仓位</span><span></span><span>贡献（百分点）</span></div>
    ${sorted
      .map(
        ({ v, k }) => `<div class="attrib-row">
      <span>${assets[k]?.[0] || '交易费用'}</span><span class="muted">${k === 7 ? events + ' 次' : pct(exposure[k])}</span>
      <div class="attrib-track"><i style="${v < 0 ? 'right' : 'left'}:50%;width:${Math.abs(v / max) * 50}%;background:var(--${v < 0 ? 'down' : 'up'})"></i></div>
      <b class="${Math.abs(v) < 0.000005 ? '' : sign(v)}" data-asset="${k}">${label(v)}</b></div>`,
      )
      .join('')}
    <div class="row attrib-foot"><strong>费后区间收益</strong><strong class="${sign(gain)}">${pct(gain, true)}</strong></div>
    <p class="trace">按上方所选区间计算。每天用调仓前市值减去前一日收盘持仓市值，累加后除以区间起始净值。调仓日涨跌归原持仓，交易费单列。平均仓位取各收益日的前一交易日收盘权重。披露精度及四舍五入可能产生尾差。</p>`
  }
  function summary() {
    const slice = days.slice(a, b + 1),
      norm = (k) => slice.map((x) => x[k] / days[a][k])
    const nav = norm(1),
      bench = norm(2),
      years = (Date.parse(dates[b]) - Date.parse(dates[a])) / 86400000 / 365.25
    const p = stats(nav, years),
      q = stats(bench, years)
    attribution(slice)
    const diff = p.gain - q.gain
    const item = (s, v, t, cl = '', graph = '') =>
      `<div class="kpi"><label>${s}</label><b class="${cl}">${v}</b><small>${t}</small>${graph}</div>`
    $('period').innerHTML =
      `<strong>${dates[a]}　–　${dates[b]}</strong>${slice.length.toLocaleString('zh-CN')} 个交易日`
    $('metrics').innerHTML =
      item(
        '策略收益 · 费后',
        pct(p.gain, true),
        '基准 ' + pct(q.gain, true),
        sign(p.gain),
        spark(nav, 'accent'),
      ) +
      (years >= 0.999
        ? item('年化收益', pct(p.cagr, true), '基准 ' + pct(q.cagr, true), sign(p.cagr))
        : item('区间末净值', dec(nav.at(-1)), '区间首日 1.0000')) +
      item(
        '收益差',
        (diff > 0 ? '+' : '') + (diff * 100).toFixed(2) + '<em>百分点</em>',
        '相对沪深 300 全收益',
        sign(diff),
      ) +
      item('最大回撤', pct(p.dd), '基准 ' + pct(q.dd), 'neg', spark(drawdowns(nav), 'blue')) +
      item(
        '年化波动率',
        p.vol === null ? '—' : pct(p.vol),
        q.vol === null ? '区间样本不足' : '基准 ' + pct(q.vol),
      )
    active('ranges', 'r', range)
    active('plots', 'plot', plot)
    $('from').value = dates[a]
    $('until').value = dates[b]
    $('scrub').min = a
    $('scrub').max = b
    const dd = plot === 'dd',
      stack = plot === 'weight'
    fmt = dd || stack ? (v) => pct(v) : dec
    if (stack)
      series = [
        ['成长', 'accent', (d) => d[3] + d[4]],
        ['红利', 'orange', (d) => d[5]],
        ['防守', 'blue', (d) => d[6] + d[7] + d[8]],
        ['控波现金', 'cash', (d) => d[9]],
      ].map(([name, c, f]) => ({ name, c, v: slice.map(f) }))
    else if (plot === 'rel')
      series = [
        { name: '策略 ÷ 沪深 300 全收益', c: 'accent', v: nav.map((x, k) => x / bench[k]), fill: true },
      ]
    else
      series = [
        { name: 'CR18', c: 'accent', v: dd ? drawdowns(nav) : nav, fill: !dd },
        { name: '沪深 300 全收益', c: 'blue', v: dd ? drawdowns(bench) : bench, dash: true },
      ]
    $('legend').innerHTML = legend(series, i - a, fmt)
    const vals = series.flatMap((s) => s.v)
    const spread = Math.max(...vals) - Math.min(...vals)
    const axis =
      dd || stack
        ? (v) => pct(v, false, spread < 0.02 ? 2 : spread < 0.1 ? 1 : 0)
        : (v) => v.toFixed(spread < 0.02 ? 4 : spread < 0.1 ? 3 : 2)
    draw($('chart'), {
      dates: dates.slice(a, b + 1),
      lines: series,
      idx: i - a,
      fmt,
      axis,
      stack,
      pick: (j) => select(a + j),
      refs: plot === 'rel' ? [{ value: 1, c: 'muted' }] : [],
    })
  }
  function allocation() {
    const capital = Number($('cash').value)
    if (!(capital >= 1 && capital <= 1e12)) {
      $('allocation').innerHTML = '<p class="note">请输入 1 到 1 万亿元之间的组合市值。</p>'
      return
    }
    const d = days[i],
      money = (v) => v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    $('allocation').innerHTML =
      `<div class="scroll"><table class="alloc"><thead><tr><th>持仓 · ${d[0]}</th><th>收盘占比</th><th>模拟金额（元）</th></tr></thead><tbody>${assets.map(([name, code, c], k) => `<tr><td>${key(c)}${name} <small>${code}</small></td><td>${pct(d[3 + k])}</td><td>${money(capital * d[k + 3])}</td></tr>`).join('')}</tbody></table></div><p class="trace">按当日收盘权重估算，四舍五入可能产生尾差。成长仓使用全收益指数，代码为指数代码。金额仅在此设备计算，不保存或上传。</p>`
  }
  function mix(d) {
    const weight = d.slice(3, 10)
    let offset = 0
    const circles = weight
      .map((v, k) => {
        if (v <= 0) return ''
        const value = `<circle cx="80" cy="80" r="68" pathLength="100" fill="none" stroke="var(--${assets[k][2]})" stroke-width="16" stroke-dasharray="${Math.max(0.01, v * 100 - 0.55)} 100" stroke-dashoffset="${-offset}"/>`
        offset += 100 * v
        return value
      })
      .join('')
    $('holdDate').textContent = d[0]
    $('mix').innerHTML =
      `<div class="ring"><svg aria-hidden="true" viewBox="0 0 160 160"><g transform="rotate(-90 80 80)">${circles}</g></svg><div><small>权益仓位</small><strong>${pct(d[3] + d[4] + d[5])}</strong></div></div>
      <div class="assets">${assets.map(([name, code, c], k) => `<div class="asset${weight[k] ? '' : ' muted'}">${key(c)}${name} <small>${code}</small><b>${pct(weight[k])}</b></div>`).join('')}</div>
      <div class="hold-foot"><span>上次调仓　${dates[orders.findLast((j) => j <= i)]}</span><button class="link" data-open="ledger">查看明细 ↗</button></div>`
  }
  const pendingFor = (d) =>
    months.find((m) => m.signal === d[0]) ||
    (DATA.live?.pending?.signal === d[0] ? DATA.live.pending : null)

  // The published position is the closing mark. Tomorrow's instruction has no execution price yet.
  function showPlan() {
    const box = $('closePlan'),
      live = DATA.live
    if (!live || live.asof !== dates[last]) return
    const d = days[i],
      pending = pendingFor(d),
      flip = nextState(d) !== d[12]
    const today = i === last
    const when = today ? live.next : dates[i + 1]
    const stale = today && Date.now() >= Date.parse(when + 'T15:00:00+08:00')
    const changes = []
    if (pending) changes.push('月调至' + pending.side + ' ' + pct(pending.growth))
    if (flip) changes.push(nextState(d) ? '防守转上证红利' : '上证红利转防守')
    if (!changes.length) changes.push('无调仓 · ' + action(d))
    const precision = live.origin === 'tencent' ? '　创业板采用腾讯两位小数收盘，待国证复核' : ''
    const check = live.updated.slice(5, 16).replace('T', ' ')
    const info = stale
      ? '新收盘数据尚未通过核验，请以标注日期为准。'
      : today
        ? '北京 ' + check + ' 核验' + precision
        : '历史复盘 · ' + d[0] + ' 信号'
    box.hidden = !['overview', 'signals'].includes(tab)
    box.classList.toggle('late', stale)
    box.innerHTML = `<span><b>${when} 收盘</b>　${changes.join('，')}</span><small>${info}</small>`
  }
  function quick(d, m) {
    const row = (name, v) => `<div><small>${name}</small><b>${v}</b></div>`
    const pending = pendingFor(d)
    const next = pending
      ? `${pending.exec} 收盘将执行新目标 ${pct(pending.growth)}，标的为${pending.side}。`
      : DATA.preview?.date === d[0]
        ? `当日试算 ${pct(DATA.preview.growth)}，尚未生效。`
        : '仓位随价格漂移，月末才重新计算目标。'
    $('quick').innerHTML =
      `<section class="panel"><div class="panelhead"><h2>成长轮动 <span class="pill">月度</span></h2><button class="link" data-open="signals">预算拆解 ↗</button></div>
      <div class="summary">${row('已选标的', m.side)}${row('生效目标', pct(m.growth))}${row('收盘仓位', pct(d[3] + d[4]))}</div>
      <p class="note">${m.exec} 生效。${next}</p></section>
      <section class="panel"><div class="panelhead"><h2>红利择时 <span class="pill">每日</span></h2><button class="link" data-open="signals">查看信号 ↗</button></div>
      <div class="summary">${row('收盘信号', action(d))}${row('偏离 MA250', pct(d[10], true))}${row('RSI 14', d[11].toFixed(2))}</div>
      <p class="note">${d[12] ? '现持上证红利，偏离率达到 6% 时触发退出。' : '现持防守组合，偏离率低于 −2.5% 或 RSI 低于 30 时触发买入。'}信号于次交易日收盘执行。</p></section>`
  }
  function readDay() {
    const d = days[i],
      m = plan(d)
    $('scrub').value = i
    $('scrub').setAttribute('aria-valuetext', d[0])
    $('chart').selectIndex?.(i - a)
    $('legend').innerHTML = legend(series, i - a, fmt)
    $('backTrade').disabled = !orders.some((j) => j < i && j >= a)
    $('nextTrade').disabled = !orders.some((j) => j > i && j <= b)
    $('dayRead').innerHTML =
      `${d[0]}　${i ? '日涨跌 <b class="' + sign(d[1] - days[i - 1][1]) + '">' + pct(d[1] / days[i - 1][1] - 1, true) + '</b>' : '初始建仓'}<span class="optional">　·　${d[18] ? '当日调仓' : '点选图表或拖动滑块复盘'}</span>`
    mix(d)
    quick(d, m)
    allocation()
  }

  function sync(push = false) {
    const u = new URL(location.href)
    u.search = ''
    if (i !== last) u.searchParams.set('date', dates[i])
    if (range === 'custom' || a || b !== last) {
      u.searchParams.set('from', dates[a])
      u.searchParams.set('to', dates[b])
      u.searchParams.set('period', range)
    }
    if (plot !== 'nav') u.searchParams.set('plot', plot)
    u.hash = tab === 'overview' ? '' : tab
    try {
      history[push ? 'pushState' : 'replaceState'](null, '', u.href)
    } catch {
      /* file:// on restricted browsers */
    }
    return u.href
  }
  function controls() {
    showPlan()
    $('date').value = dates[i]
    $('nDays').innerHTML =
      tab === 'overview'
        ? '<button id="snaplink" data-open="signals">复盘日 · ' +
          plan(days[i]).side +
          ' ' +
          pct(days[i][3] + days[i][4]) +
          '　/　' +
          action(days[i]) +
          ' ↗</button>'
        : ''
    $('prev').disabled = i === 0
    $('next').disabled = i === last
    $('latest').disabled = i === last
  }
  function render() {
    controls()
    for (const el of document.querySelectorAll('.view')) el.hidden = el.id !== tab
    for (const el of $('tabs').querySelectorAll('a')) {
      if (el.hash === '#' + tab) el.setAttribute('aria-current', 'page')
      else el.removeAttribute('aria-current')
    }
    $('title').textContent = views[tab]
    document.title = `${views[tab]} · CR18 进取增强 V3`
    $('cal').hidden = ['guide', 'returns'].includes(tab)
    if (tab === 'overview') {
      mix(days[i])
      summary()
      readDay()
    }
    if (tab === 'signals') window.renderSignals(i)
    if (tab === 'ledger') window.renderLedger(i)
    if (tab === 'returns') window.renderReturns(i)
  }
  function expand() {
    if (i < a || i > b) {
      a = 0
      b = last
      range = 'all'
      $('custom').hidden = true
    }
  }
  function select(index) {
    i = Math.min(last, Math.max(0, index))
    controls()
    if (tab === 'overview' && i >= a && i <= b) readDay()
    else {
      expand()
      render()
    }
    clearTimeout(changeTimer)
    changeTimer = setTimeout(() => sync(), 120)
  }
  function go(view, index = i) {
    if (!Object.hasOwn(views, view)) return
    i = index
    tab = view
    expand()
    sync(true)
    render()
    window.scrollTo(0, 0)
  }
  function reflectOrder(index) {
    i = index
    expand()
    controls()
    sync()
  }
  function focusRange(lo, hi) {
    if (hi <= lo) {
      toast('区间内至少需要两个交易日')
      return
    }
    a = lo
    b = hi
    range = 'custom'
    plot = 'nav'
    $('custom').hidden = false
    go('overview', hi)
  }
  function restore() {
    const p = new URLSearchParams(location.search)
    tab = location.hash.slice(1)
    if (!Object.hasOwn(views, tab)) tab = 'overview'
    plot = ['nav', 'dd', 'rel', 'weight'].includes(p.get('plot')) ? p.get('plot') : 'nav'
    a = dates.includes(p.get('from')) ? idxOf(p.get('from')) : 0
    b = dates.includes(p.get('to')) ? idxOf(p.get('to')) : last
    if (a >= b) {
      a = 0
      b = last
    }
    i = dates.includes(p.get('date')) ? idxOf(p.get('date')) : b
    range =
      !a && b === last && p.get('period') !== 'custom'
        ? 'all'
        : ['1m', '1y', '3y', '5y', 'ytd'].includes(p.get('period'))
          ? p.get('period')
          : 'custom'
    expand()
    $('custom').hidden = range !== 'custom'
    render()
  }
  window.CR = {
    go,
    focusRange,
    reflectOrder,
    select,
    idxOf,
    pct,
    dec,
    key,
    plan,
    legend,
    nextState,
    pendingFor,
    action,
    toast,
  }
  for (const id of ['date', 'from', 'until']) {
    $(id).min = dates[0]
    $(id).max = dates[last]
  }
  $('asof').textContent = dates[last]
  if (DATA.live) {
    $('modeLabel').textContent = '收盘模拟'
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden) showPlan()
    })
    setInterval(showPlan, 60000)
  }

  $('prev').onclick = () => select(i - 1)
  $('next').onclick = () => select(i + 1)
  $('latest').onclick = () => select(last)
  $('date').onchange = (e) => {
    const v = e.target.value
    if (!v || v < dates[0] || v > dates[last]) {
      controls()
      toast('日期超出研究样本')
      return
    }
    const j = idxOf(v)
    if (dates[j] !== v) toast('已回到前一交易日 ' + dates[j])
    select(j)
  }
  $('scrub').oninput = (e) => select(Number(e.target.value))
  $('backTrade').onclick = () => select(orders.findLast((j) => j < i && j >= a) ?? i)
  $('nextTrade').onclick = () => select(orders.find((j) => j > i && j <= b) ?? i)
  $('showTrade').onclick = () => go('ledger')
  $('cash').oninput = allocation
  $('ranges').onclick = (e) => {
    const r = e.target.dataset.r
    if (!r) return
    $('custom').hidden = r !== 'custom'
    if (r === 'custom') {
      active('ranges', 'r', r)
      $('from').focus()
      return
    }
    range = r
    b = last
    i = b
    const end = new Date(dates[b])
    const monthsBack = r === '1m' ? 1 : 12 * parseInt(r, 10)
    const when = new Date(Date.UTC(end.getUTCFullYear(), end.getUTCMonth() - monthsBack, 1))
    if (!isNaN(monthsBack))
      when.setUTCDate(
        Math.min(
          end.getUTCDate(),
          new Date(Date.UTC(when.getUTCFullYear(), when.getUTCMonth() + 1, 0)).getUTCDate(),
        ),
      )
    a =
      r === 'all'
        ? 0
        : idxOf(r === 'ytd' ? end.getUTCFullYear() - 1 + '-12-31' : when.toISOString().slice(0, 10))
    render()
    sync()
  }
  $('custom').onsubmit = (e) => {
    e.preventDefault()
    const low = dates.findIndex((x) => x >= $('from').value)
    const high = idxOf($('until').value)
    if (low < 0 || low >= high) {
      toast('区间内至少需要两个交易日')
      return
    }
    a = low
    b = high
    i = b
    range = 'custom'
    render()
    sync()
  }
  $('plots').onclick = (e) => {
    if (e.target.dataset.plot) {
      plot = e.target.dataset.plot
      summary()
      readDay()
      sync()
    }
  }
  document.addEventListener('click', (e) => {
    const target = e.target.closest('[data-open],a[href^="#"]')
    if (!target || e.ctrlKey || e.metaKey || e.shiftKey) return
    const view = target.dataset.open || target.hash.slice(1)
    if (Object.hasOwn(views, view)) {
      e.preventDefault()
      go(view)
    }
  })
  window.addEventListener('popstate', restore)
  let resizeTimer
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer)
    resizeTimer = setTimeout(() => {
      if (tab === 'overview' || tab === 'signals') render()
    }, 100)
  })
  const media = matchMedia('(prefers-color-scheme: light)')
  const themes = ['dark', 'light', 'auto'],
    titles = ['深色', '浅色', '跟随系统']
  let mode = 0
  try {
    mode = Math.max(0, themes.indexOf(localStorage.getItem('cr18-public-theme')))
  } catch {}
  function theme() {
    document.documentElement.dataset.theme =
      mode === 2 ? (media.matches ? 'light' : 'dark') : themes[mode]
    const title = '当前' + titles[mode] + '，切换至' + titles[(mode + 1) % 3]
    $('theme').title = title
    $('theme').setAttribute('aria-label', title)
    $('theme').innerHTML =
      '<svg viewBox="0 0 24 24">' +
      [
        '<path d="M20.7 14A9 9 0 0 1 10 3.3 9 9 0 1 0 20.7 14Z"/>',
        '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5m11-11L19 5"/>',
        '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M12 17v4m-5 0h10"/>',
      ][mode] +
      '</svg>'
    document.querySelector('meta[name="theme-color"]').content = getComputedStyle(
      document.documentElement,
    )
      .getPropertyValue('--bg')
      .trim()
  }
  $('theme').onclick = () => {
    mode = (mode + 1) % 3
    theme()
    try {
      localStorage.setItem('cr18-public-theme', themes[mode])
    } catch {}
    toast('主题已切换为' + titles[mode])
  }
  media.addEventListener('change', theme)
  $('share').onclick = async () => {
    const u = sync()
    try {
      await navigator.clipboard.writeText(u)
      toast('已复制页面与复盘日期链接')
    } catch {
      prompt('复制当前链接', u)
    }
  }
  $('export').title = '下载全样本每日数据（CSV）'
  $('export').onclick = () => {
    const head = [
      '交易日',
      'CR18费后净值',
      '沪深300全收益归一净值',
      '策略回撤',
      '基准回撤',
      ...assets.map((a) => a[0] + '权重'),
      '510880偏离率',
      'RSI14',
      '收盘持有红利',
      'R',
      'Q',
      'Q的121日分位',
      '双边成交额占比',
      '费用占比',
      '已生效成长目标',
      '已选指数',
      '月调执行日',
      '红利下一交易日目标状态',
    ]
    const dd = drawdowns(days.map((d) => d[1])),
      bd = drawdowns(days.map((d) => d[2]))
    const rows = days.map((d, j) => {
      const m = plan(d)
      return [d[0], d[1], d[2], dd[j], bd[j], ...d.slice(3, 18), m.growth, m.side, m.exec, nextState(d)]
    })
    const data = '\ufeff' + [head, ...rows].map((row) => row.join(',')).join('\r\n')
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([data], { type: 'text/csv;charset=utf-8;' }))
    link.download = 'CR18_V3_' + dates[last] + '.csv'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 10000)
  }
  theme()
  restore()
  if (location.hash && Object.hasOwn(views, location.hash.slice(1)))
    window.addEventListener('load', () => window.scrollTo(0, 0), { once: true })
})()
