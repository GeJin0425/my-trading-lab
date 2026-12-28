/* CR18 · calendar returns and time under water. All returns use close-to-close NAV. */
;(() => {
  'use strict'
  const css = `
  #returns .rt-wrap {display:grid; gap:18px; grid-template-columns:minmax(0,1fr); font-variant-numeric:tabular-nums}
  #returns .rt-wrap * {box-sizing:border-box}
  #returns .rt-wrap .panel {min-width:0; margin:0}
  #returns .rt-header {display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
  #returns .rt-header h2 {margin:0;line-height:1.5}
  #returns .rt-header .seg {max-width:100%;flex-wrap:wrap}
  #returns .rt-header .seg button {font-size:13px;white-space:normal;line-height:1.45}
  #returns .rt-note {color:var(--muted);font-size:12px;line-height:1.7;margin:10px 0 0}
  #returns .rt-legend {display:flex;gap:12px;align-items:center;font-size:12px;color:var(--muted);line-height:1.45;flex-wrap:wrap;margin:14px 0 10px}
  #returns .rt-scale {display:inline-flex;gap:3px;align-items:center;margin-left:auto}
  #returns .rt-scale i {width:16px;height:11px;border-radius:3px}
  #returns .rt-calendar {width:100%;min-width:0;table-layout:fixed;border-collapse:separate;border-spacing:4px;background:transparent}
  #returns .rt-calendar :is(td,th) {text-align:center;background:none;border:0;padding:0;white-space:nowrap;line-height:1.25}
  #returns .rt-calendar th {font-size:12px;font-weight:500;color:var(--muted);height:24px}
  #returns .rt-calendar th:first-child {width:52px}
  #returns .rt-calendar th:last-child {width:8.5%}
  #returns .rt-calendar tbody th {font-size:14px;font-weight:650;color:var(--text)}
  #returns .rt-cell {display:flex;width:100%;align-items:center;justify-content:center;line-height:1.2;min-width:0;min-height:44px;padding:4px 0;font:inherit;font-size:clamp(12px,1.04vw,14px);font-weight:550;color:var(--text);cursor:pointer;border:0;border-radius:7px;position:relative;background-color:var(--soft)}
  #returns .rt-cell[data-type="annual"] {font-weight:750}
  #returns .rt-cell:hover {box-shadow:inset 0 0 0 1px var(--text)}
  #returns .rt-cell[aria-pressed="true"] {box-shadow:inset 0 0 0 2px var(--accent)}
  #returns .rt-cell:focus-visible, #returns .rt-link:focus-visible {outline:2px solid var(--blue);outline-offset:1px}
  #returns .rt-cell .rt-star {font-size:12px;line-height:1;top:5px;right:5px;position:absolute}
  #returns .rt-empty {color:var(--muted);background:var(--soft);cursor:default;font-weight:400}
  #returns .rt-cell.rt-empty:hover {box-shadow:none}
  #returns .rt-mob, #returns .rt-mob-year {display:none}
  #returns .rt-info {display:grid;grid-template-columns:minmax(155px,1.45fr) minmax(150px,1.6fr) minmax(255px,3.1fr) auto;align-items:center;gap:20px;margin-top:13px;padding:16px 18px;background:var(--soft);border-radius:14px}
  #returns .rt-info h3 {font-size:16px;font-weight:680;line-height:1.5;margin:0 0 3px;color:var(--text)}
  #returns .rt-dates {font-size:12px;line-height:1.5;color:var(--muted);display:block}
  #returns .rt-info svg {width:100%;height:62px;display:block}
  #returns .rt-values {display:grid;gap:12px;grid-template-columns:repeat(3,minmax(0,1fr))}
  #returns .rt-values span {font-size:12px;color:var(--muted);display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
  #returns .rt-values strong {display:block;font-size:clamp(16px,1.45vw,21px);letter-spacing:-.02em;line-height:1.5;white-space:nowrap}
  #returns .rt-dot {display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--accent)}
  #returns .rt-dot.rt-bench {background:var(--blue)}
  #returns .rt-info .btn {font-size:13px;white-space:nowrap;justify-self:end}
  #returns .rt-lower {display:grid;gap:18px;grid-template-columns:minmax(0,.82fr) minmax(0,1.18fr);align-items:start}
  #returns .rt-risk {width:100%;min-width:0;border-collapse:collapse;table-layout:fixed;margin-top:14px}
  #returns .rt-risk th, #returns .rt-risk td {font-size:13px;line-height:1.5;padding:11px 4px;color:var(--text);background:none;text-align:right;vertical-align:middle;border:0;border-bottom:1px solid var(--line);white-space:normal}
  #returns .rt-risk th:first-child {width:38%;text-align:left;color:var(--muted);font-weight:400}
  #returns .rt-risk th[scope="col"] {font-size:12px;font-weight:550}
  #returns .rt-risk th[scope="col"]:nth-child(2) {color:var(--accent)}
  #returns .rt-risk td {font-weight:600}
  #returns .rt-risk td:nth-child(2) {background:var(--tint)}
  #returns .rt-risk tr:last-child td, #returns .rt-risk tr:last-child th {border-bottom:0}
  #returns .rt-current {margin:14px 0 12px;padding:12px 14px;border-radius:12px;background:var(--soft);display:flex;gap:12px;align-items:center;justify-content:space-between}
  #returns .rt-current strong {font-size:22px;line-height:1.4}
  #returns .rt-current p {line-height:1.65;color:var(--muted);font-size:12px;margin:0}
  #returns .rt-current b {font-size:13px;line-height:1.6;display:block;color:var(--text);font-weight:600}
  #returns .rt-guide {display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:15px 0 6px;color:var(--muted);font-size:12px}
  #returns .rt-guide i {display:inline-block;width:13px;height:7px;margin-right:5px;border-radius:3px;vertical-align:1px}
  #returns .rt-guide span:first-child {margin-right:auto}
  #returns .rt-cycle {display:grid;align-items:center;grid-template-columns:72px 1fr 80px;gap:12px;padding:12px 0;border-bottom:1px solid var(--line);color:var(--text)}
  #returns .rt-cycle:last-child {border:0}
  #returns .rt-loss {font-weight:650;font-size:15px;color:var(--down)}
  #returns .rt-times {font-size:12px;line-height:1.5;color:var(--muted);display:flex;gap:5px;justify-content:space-between;flex-wrap:wrap}
  #returns .rt-times b {font-weight:550;color:var(--text)}
  #returns .rt-band {display:flex;height:7px;border-radius:3px;overflow:hidden;background:var(--soft);margin:7px 0}
  #returns .rt-fall {background:var(--down)}
  #returns .rt-rec {background:var(--blue)}
  #returns .rt-pending {background:repeating-linear-gradient(120deg,var(--blue) 0 3px,transparent 3px 5px)}
  #returns .rt-link {color:var(--accent);font:inherit;font-size:13px;font-weight:600;background:none;border:0;padding:5px 0;min-height:36px;line-height:1.4;cursor:pointer;text-align:right;white-space:nowrap}
  #returns .rt-link:hover {text-decoration:underline}
  #returns .rt-stamp {display:block;font-size:11px;color:var(--muted);margin-top:3px;font-weight:400}
  #returns .rt-foot {border-top:1px solid var(--line);margin-top:12px;padding-top:12px}
  @media (max-width:1080px) {
    #returns .rt-info {grid-template-columns:1fr 1fr 2.2fr auto;gap:14px;padding:14px}
    #returns .rt-calendar {border-spacing:3px}
    #returns .rt-calendar th:first-child {width:46px}
    #returns .rt-cell {font-size:12px}
    #returns .rt-cell .rt-star {top:3px;right:3px}
    #returns .rt-lower {grid-template-columns:minmax(0,1fr)}
  }
  @media (max-width:900px) {
    #returns .rt-calendar {display:none}
    #returns .rt-mob {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px;margin:9px 0 0}
    #returns .rt-mob-year {display:grid;grid-template-columns:repeat(auto-fit,minmax(80px,1fr));gap:5px;padding-top:6px}
    #returns .rt-cell {font-size:14px;flex-direction:column;padding:8px 0;gap:3px;min-height:52px}
    #returns .rt-cell small {font-size:11px;color:var(--text);font-weight:450}
    #returns .rt-mob-year .rt-cell[data-current="true"] {outline:1px solid var(--accent);outline-offset:-1px}
    #returns .rt-info {grid-template-columns:1fr 1.25fr;gap:12px}
    #returns .rt-info .btn {grid-column:1/-1;width:100%}
    #returns .rt-info svg {height:48px}
    #returns .rt-values {grid-column:1/-1}
    #returns .rt-values strong {font-size:18px}
  }
  @media (max-width:570px) {
    #returns .rt-header .seg {display:flex;flex-wrap:nowrap;width:100%}
    #returns .rt-header .seg button {padding:7px 6px;flex:1 0 auto;font-size:12px;min-height:32px}
    #returns .rt-legend {gap:6px;margin:10px 0}
    #returns .rt-scale {margin-left:0}
    #returns .rt-mob-year {grid-template-columns:repeat(3,minmax(0,1fr))}
    #returns .rt-mob {grid-template-columns:repeat(3,minmax(0,1fr))}
    #returns .rt-cycle {grid-template-columns:1fr auto;gap:4px}
    #returns .rt-cycle > div:nth-child(2) {grid-area:2/1/3/3}
    #returns .rt-cycle .rt-stamp {display:inline;margin-left:6px}
    #returns .rt-loss {font-size:16px}
    #returns .rt-values {gap:5px}
    #returns .rt-info {grid-template-columns:1fr 1fr;padding:12px;gap:9px}
    #returns .rt-values strong {font-size:clamp(14px,4.1vw,18px)}
    #returns .rt-values span, #returns .rt-times {font-size:11px}
    #returns .rt-risk td, #returns .rt-risk th {font-size:12px;padding:10px 2px}
    #returns .rt-risk th:first-child {width:33%}
    #returns .rt-risk th[scope="col"]:last-child {width:36%;white-space:nowrap}
    #returns .rt-guide {gap:8px}
    #returns .rt-guide span:first-child {width:100%}
    #returns .rt-current {padding:10px;gap:7px}
    #returns .rt-current strong {font-size:19px}
  }
  `

  const iso = (s) => s.replace(/-/g, '.')
  const fmt = (x, signed = true, suffix = '%') => {
    if (!Number.isFinite(x)) return '—'
    const sign = x < -0.00005 ? '−' : signed && x >= 0.00005 ? '+' : ''
    return sign + (Math.abs(x) * 100).toFixed(2) + suffix
  }
  const tone = (x) => (x >= 0.00005 ? 'pos' : x < -0.00005 ? 'neg' : '')
  const shade = (x) => {
    if (Math.abs(x) < 0.00005) return 'var(--soft)'
    const amount = Math.round(7 + 39 * Math.min(1, Math.abs(x) / 0.08) ** 0.8)
    return `color-mix(in srgb, var(${x > 0 ? '--up' : '--down'}) ${amount}%, var(--card))`
  }
  const keys = ['CR18', '沪深300全收益', '收益差']
  const line = (a, b, col, days) => days[b][col] / days[a][col] - 1

  // Include the previous close so each first-session return enters exactly once.
  function periods(days) {
    const map = new Map()
    for (let i = 0; i < days.length; i++) {
      for (const n of [4, 7]) {
        const key = days[i][0].slice(0, n)
        if (!map.has(key)) map.set(key, { key, a: Math.max(0, i - 1), first: i })
        map.get(key).b = i
      }
    }
    for (const p of map.values()) {
      const first = line(p.a, p.b, 1, days),
        second = line(p.a, p.b, 2, days)
      p.values = [first, second, first - second]
      p.edge = p.first === 0 || p.b === days.length - 1
      p.label = p.key.slice(0, 4) + '年' + (p.key.length === 7 ? Number(p.key.slice(5)) + '月' : '')
    }
    return map
  }

  // A peak ends at the next close at or above it. Open drawdowns are censored.
  function profile(days, col) {
    const n = days.length - 1
    const span = (Date.parse(days[n][0]) - Date.parse(days[0][0])) / 86400000
    const episodes = [],
      daily = []
    let peak = 0,
      trough = 0
    for (let i = 1; i <= n; i++) {
      daily.push(line(i - 1, i, col, days))
      const done = days[i][col] >= days[peak][col]
      if (days[i][col] < days[trough][col]) trough = i
      if (done || i === n) {
        if (trough > peak)
          episodes.push({ peak, trough, end: i, done, depth: line(peak, trough, col, days) })
        if (done) peak = trough = i
      }
    }
    episodes.sort((a, b) => a.depth - b.depth)
    const mean = daily.reduce((a, v) => a + v, 0) / n
    const total = line(0, n, col, days)
    const vol =
      n > 1 ? Math.sqrt((daily.reduce((a, v) => a + (v - mean) ** 2, 0) * 242) / (n - 1)) : null
    return {
      total,
      cagr: span > 0 ? (1 + total) ** (365.25 / span) - 1 : null,
      vol,
      episodes,
      worst: daily.reduce((a, v) => Math.min(a, v), Infinity),
      dd: episodes[0]?.depth ?? 0,
      current: line(peak, n, col, days),
      peak,
      need: days[peak][col] / days[n][col] - 1,
      longest: episodes.reduce((a, e) => Math.max(a, e.end - e.peak), 0),
    }
  }

  function plot(days, p) {
    const data = [1, 2].map((c) => days.slice(p.a, p.b + 1).map((d) => d[c] / days[p.a][c] - 1))
    const min = Math.min(...data.flat()),
      max = Math.max(...data.flat())
    const y = (v) => 56 - (51 * (v - min)) / (max - min || 1)
    const coords = (arr) =>
      arr.map((v, i) => `${4 + (212 * i) / (arr.length - 1 || 1)},${y(v)}`).join(' ')
    return `<svg aria-label="本区间策略和沪深300全收益累计收益走势" role="img" viewBox="0 0 220 62" preserveAspectRatio="none">
      <line x1="4" x2="216" y1="${y(0)}" y2="${y(0)}" stroke="var(--muted)" stroke-opacity=".55" stroke-dasharray="3 4"/>
      ${[1, 0].map((c) => `<polyline points="${coords(data[c])}" fill="none" stroke="var(${c ? '--blue' : '--accent'})" stroke-width="${c ? 1.6 : 2.2}" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`).join('')}
    </svg>`
  }

  function detail(days, p) {
    return `<div><h3>${p.label}${p.edge ? ' *' : ''}</h3><span class="rt-dates">${iso(days[p.a][0])} 至 ${iso(days[p.b][0])}</span></div>
      ${plot(days, p)}
      <div class="rt-values">${p.values
        .map(
          (
            v,
            i,
          ) => `<div><span>${i < 2 ? `<i class="rt-dot ${i === 1 ? 'rt-bench' : ''}"></i>` : ''}${['CR18', '沪深300', '差值 · 百分点'][i]}</span>
      <strong class="${tone(v)}">${fmt(v, true, i === 2 ? '' : '%')}</strong></div>`,
        )
        .join('')}</div>
      <button type="button" class="btn" data-range="${p.a},${p.b}" ${p.a === p.b ? 'disabled' : ''}>总览查看 ↗</button>`
  }

  function risk(days, prof, complete) {
    const n = days.length - 1
    const item = (text, fn) =>
      `<tr><th scope="row">${text}</th>${prof.map((p, i) => `<td>${fn(p, i)}</td>`).join('')}</tr>`
    return `<section class="panel">
      <div class="rt-header"><h2>全期风险与收益</h2></div>
      <p class="rt-note">${iso(days[0][0])} — ${iso(days[n][0])} · ${days.length.toLocaleString('zh-CN')} 个交易日</p>
      <table class="rt-risk" aria-label="策略和沪深300全收益的全期表现">
        <thead><tr><th scope="col">指标</th><th scope="col">CR18</th><th scope="col">沪深300全收益</th></tr></thead>
        <tbody>
          ${item('累计收益', (p) => fmt(p.total))}
          ${item('年化收益', (p) => fmt(p.cagr))}
          ${item('年化波动', (p) => fmt(p.vol, false))}
          ${item('最大回撤', (p) => fmt(p.dd))}
          ${item('最差单日', (p) => fmt(p.worst))}
          ${item('当前回撤', (p) => fmt(p.current))}
          ${item('最长回撤期', (p) => p.longest + ' 日')}
          ${item('上涨月份', (p, i) => (complete.length ? `${complete.filter((m) => m.values[i] > 0).length} / ${complete.length}` : '—'))}
        </tbody>
      </table>
      <p class="rt-note rt-foot">年化收益按 365.25 天复利计算。波动率取日收益样本标准差乘 √242。最长回撤期按交易日计，含尚未修复的区间。上涨月份剔除首尾月。</p>
    </section>`
  }

  function recovery(days, p) {
    const n = days.length - 1
    const open = p.peak < n
    const shown = p.episodes.slice(0, 5)
    const bar = Math.max(1, ...shown.map((d) => d.end - d.peak))
    const stamp = (i) => days[i][0].slice(2).replace(/-/g, '.')
    return `<div class="rt-current">
      <div><b>${open ? `距 ${iso(days[p.peak][0])} 前高已过 ${n - p.peak} 个交易日` : '最新净值已达到全期高点'}</b>
      <p>${open ? `还需上涨 ${fmt(p.need, false)} 才能回到前高` : '当前没有待修复的回撤'}</p></div>
      <strong class="${tone(p.current)}">${fmt(p.current)}</strong></div>
      ${
        shown.length
          ? `<div class="rt-guide"><span>按回撤深度排列 · 交易日</span>
        <span><i class="rt-fall"></i>下跌</span><span><i class="rt-rec"></i>修复</span><span><i class="rt-pending"></i>未修复</span></div>`
          : ''
      }
      ${shown
        .map((e) => {
          const fall = e.trough - e.peak,
            heal = e.end - e.trough
          return `<div class="rt-cycle">
          <div class="rt-loss">${fmt(e.depth)}<span class="rt-stamp">${e.done ? '已修复' : '未修复'}</span></div>
          <div><div class="rt-times"><span>峰 ${stamp(e.peak)}</span><span>谷 ${stamp(e.trough)}</span><span>${e.done ? '复' : '至'} ${stamp(e.end)}</span></div>
          <div class="rt-band"><i class="rt-fall" style="width:${(100 * fall) / bar}%"></i><i class="${e.done ? 'rt-rec' : 'rt-pending'}" style="width:${(100 * heal) / bar}%"></i></div>
          <div class="rt-times"><span>下跌 <b>${fall}</b> 日</span><span>${e.done ? '修复' : '谷底后已过'} <b>${heal}</b> 日</span></div></div>
          <button type="button" class="rt-link" data-range="${e.peak},${e.end}" aria-label="在总览查看 ${days[e.peak][0]} 至 ${days[e.end][0]} 的回撤">${e.end - e.peak} 日 ↗</button>
        </div>`
        })
        .join('')}
      <p class="rt-note">列出最深的五段独立回撤。净值首次回到前高即为修复。条长表示从前高到修复日或样本末的交易日数。</p>`
  }

  function segment(name, choices, active) {
    return `<div class="seg" role="group" aria-label="${name === 'metric' ? '收益类型' : '回撤分析标的'}">${choices
      .map(
        (label, i) =>
          `<button type="button" data-${name}="${i}" class="${active === i ? 'active' : ''}" aria-pressed="${active === i}">${label}</button>`,
      )
      .join('')}</div>`
  }

  let mounted
  window.renderReturns = function renderReturns(i) {
    const root = document.getElementById('returns')
    if (!root) return
    const days = DATA.days
    if (mounted === days && root.querySelector('.rt-wrap')) return
    if (days.length < 2) {
      root.innerHTML = '<p class="muted">至少需要两个交易日才能计算收益。</p>'
      return
    }
    const map = periods(days),
      list = [...map.values()]
    const complete = list.filter((p) => p.key.length === 7 && !p.edge)
    const years = list.filter((p) => p.key.length === 4).reverse()
    const prof = [profile(days, 1), profile(days, 2)]
    let selected = map.get(days[days.length - 1][0].slice(0, 7)),
      metric = 0
    const find = (s) => root.querySelector(s)
    root.innerHTML = `<style>${css}</style><div class="rt-wrap">
      <section class="panel">
        <div class="rt-header"><h2>月度与年度收益</h2>${segment('metric', keys, 0)}</div>
        <div class="rt-legend"><span class="rt-hint"></span><span class="rt-scale">负
          ${[-0.08, -0.045, -0.015, 0, 0.015, 0.045, 0.08].map((v) => `<i style="background:${shade(v)}"></i>`).join('')}正</span></div>
        <div class="rt-heat"></div>
        <div class="rt-info" aria-live="polite"></div>
        <p class="rt-note">点选月份或年度查看明细。月收益从上月末收盘起算，年度收益按净值复合计算。* 首尾月和首尾年按样本实际起止日计算，可能不完整。基准为沪深300全收益。</p>
      </section>
      <div class="rt-lower">${risk(days, prof, complete)}
        <section class="panel"><div class="rt-header"><h2>回撤与修复</h2>${segment('draw', keys.slice(0, 2), 0)}</div>
        <div class="rt-recovery">${recovery(days, prof[0])}</div></section></div></div>`

    const monthKey = (year, m) => year + '-' + String(m + 1).padStart(2, '0')
    function cell(key, mobile = false) {
      const p = map.get(key),
        yr = key.length === 4
      const text = yr ? key + '年' : Number(key.slice(5)) + '月'
      const small = mobile ? `<small>${text}</small>` : ''
      if (!p) return `<span class="rt-cell rt-empty">${small}—</span>`
      const v = p.values[metric],
        value = fmt(v, true, '')
      const label =
        p.label +
        ' ' +
        keys[metric] +
        ' ' +
        value +
        (metric === 2 ? ' 个百分点' : '%') +
        (p.edge ? '，样本边界' : '')
      return `<button type="button" class="rt-cell" data-key="${p.key}" data-type="${yr ? 'annual' : 'monthly'}"
        aria-pressed="${selected === p}" title="${label}" aria-label="${label}" style="background-color:${shade(v)}">
        ${small}${value}${p.edge ? '<span class="rt-star" aria-hidden="true">*</span>' : ''}</button>`
    }

    function selectPeriod(p, refresh = false) {
      const prev = selected.key.slice(0, 4)
      selected = p
      const year = p.key.slice(0, 4)
      if (refresh || year !== prev) {
        find('.rt-mob').innerHTML = Array.from({ length: 12 }, (_, m) =>
          cell(monthKey(year, m), true),
        ).join('')
      }
      root.querySelectorAll('[data-key]').forEach((el) => {
        el.setAttribute('aria-pressed', String(el.dataset.key === p.key))
        el.dataset.current = String(el.dataset.key === year)
      })
      find('.rt-info').innerHTML = detail(days, p)
    }

    function paint() {
      find('.rt-hint').textContent =
        metric === 2 ? 'CR18 减沪深300全收益 · 单位为百分点' : keys[metric] + ' · 单位为 %'
      find('.rt-heat').innerHTML =
        `<table class="rt-calendar" aria-label="${keys[metric]}各月及各年收益">
        <thead><tr><th scope="col">年份</th>${Array.from({ length: 12 }, (_, m) => `<th scope="col">${m + 1}月</th>`).join('')}<th scope="col">年度</th></tr></thead>
        <tbody>${years.map((y) => `<tr><th scope="row">${y.key}</th>${Array.from({ length: 12 }, (_, m) => `<td>${cell(monthKey(y.key, m))}</td>`).join('')}<td>${cell(y.key)}</td></tr>`).join('')}</tbody></table>
        <div class="rt-mob-year" role="group" aria-label="年度收益，点选年份查看各月">${years.map((y) => cell(y.key, true)).join('')}</div>
        <div class="rt-mob" role="group" aria-label="所选年份的月份"></div>`
      selectPeriod(selected, true)
    }

    find('.rt-wrap').addEventListener('click', (event) => {
      const el = event.target.closest('button')
      if (!el) return
      const a = el.dataset
      if (a.range) {
        const [start, end] = a.range.split(',').map(Number)
        window.CR.focusRange(start, end)
      } else if (a.key) {
        selectPeriod(map.get(a.key))
      } else if ('metric' in a || 'draw' in a) {
        for (const other of el.parentElement.querySelectorAll('button')) {
          other.classList.toggle('active', other === el)
          other.setAttribute('aria-pressed', String(other === el))
        }
        if ('metric' in a) {
          metric = Number(a.metric)
          paint()
        } else {
          find('.rt-recovery').innerHTML = recovery(days, prof[Number(a.draw)])
        }
      }
    })
    paint()
    mounted = days
  }
})()
