/* CR18 historical transactions. Explicit row selections also move the review date. */
;(() => {
  'use strict'
  const assets = [
    ['创业板指', ''],
    ['科创50', ''],
    ['上证红利', '510880'],
    ['国债 ETF', '511260'],
    ['银华日利', '511880'],
    ['短融 ETF', '511360'],
    ['控波现金', ''],
  ]
  const num = (v, n = 2) => Number(v).toFixed(n)
  const pct = (v, n = 2) => num(v * 100, n) + '%'
  const escape = (s) =>
    String(s).replace(
      /[&<>"']/g,
      (c) =>
        ({
          '&': '&amp;',
          '<': '&lt;',
          '>': '&gt;',
          '"': '&quot;',
          "'": '&#39;',
        })[c],
    )
  const state = (d) => (d[12] ? '上证红利' : '防守仓')
  const arrow =
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M3 8h10m-4-4 4 4-4 4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
  const undo =
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M13 8H3m4-4L3 8l4 4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
  const download =
    '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true"><path d="M8 1.8v8M5 7l3 3 3-3M2.5 10.5V14h11v-3.5" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.45"/></svg>'
  const css = `
    #ledger{container:lg / inline-size;font-variant-numeric:tabular-nums}
    #ledger *{box-sizing:border-box}
    #ledger .lg-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.08fr);align-items:start;gap:18px}
    #ledger .panel{min-width:0;margin:0}
    #ledger .lg-head,#ledger .lg-page,#ledger .lg-date,#ledger .lg-toolbar,#ledger .lg-line{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
    #ledger h2{margin:0;line-height:1.4}
    #ledger .lg-caption,#ledger .lg-date,#ledger .lg-note{font-size:12px;line-height:1.65;color:var(--muted)}
    #ledger .lg-caption{margin:3px 0 0}
    #ledger .lg-grid button,#ledger .lg-grid select,#ledger .lg-grid input{font-family:inherit;cursor:pointer}
    #ledger button:disabled{opacity:.44;cursor:default}
    #ledger .btn,#ledger .lg-link{display:inline-flex;align-items:center;justify-content:center;gap:6px;font-size:13px;white-space:nowrap}
    #ledger .lg-link{border:0;background:transparent;color:var(--accent);padding:6px 0;border-radius:4px}
    #ledger .lg-link:hover{ text-decoration:underline;text-underline-offset:3px}
    #ledger :is(button,summary,select,input):focus-visible{outline:2px solid var(--accent);outline-offset:2px}
    #ledger .lg-toolbar{margin:18px 0 10px;gap:8px;flex-wrap:nowrap}
    #ledger .lg-toolbar select,#ledger .lg-date input{color:var(--text);background-color:var(--card);border:1px solid var(--line);border-radius:9px;font-size:13px;line-height:1.4;min-width:0;padding:7px 8px;height:37px}
    #ledger .lg-toolbar select{flex:1 1 30%}
    #ledger .lg-toolbar select:nth-child(2){flex-basis:48%}
    #ledger .lg-date{padding:0 0 10px;display:grid;grid-template-columns:1fr 1fr auto;gap:8px;align-items:end}
    #ledger .lg-date[hidden],#ledger [hidden]{display:none}
    #ledger .lg-date label{min-width:0}
    #ledger .lg-date input{width:100%;margin-top:3px}
    #ledger .lg-toolbar button[aria-expanded=true]{color:var(--accent);background:var(--tint)}
    #ledger .lg-grid table{display:table;width:100%;min-width:0;border-collapse:collapse;table-layout:auto;color:var(--text);font-size:13px;line-height:1.45;margin:0;white-space:nowrap}
    #ledger .lg-grid th,#ledger .lg-grid td{background:none;text-align:right;padding:10px 6px;border:0;border-bottom:1px solid var(--line);vertical-align:middle}
    #ledger .lg-grid th{font-weight:500;font-size:12px;color:var(--muted)}
    #ledger .lg-grid tr>:first-child{text-align:left;padding-left:0}
    #ledger .lg-grid tr>:last-child{padding-right:0}
    #ledger .lg-grid .lg-list tr>:first-child{padding-left:8px}
    #ledger .lg-grid .lg-list tr>:last-child{padding-right:8px}
    #ledger .lg-grid .lg-list tr>:nth-child(2){text-align:left}
    #ledger .lg-grid .lg-list td{height:59px;padding-block:7px}
    #ledger .lg-grid .lg-list td:nth-child(2){font-weight:550}
    #ledger .lg-grid .lg-list td small{display:block;font-weight:400;font-size:11px;margin-top:2px;line-height:1.4;color:var(--muted)}
    #ledger .lg-list tr[data-id]{cursor:pointer}
    #ledger .lg-list tr[data-id]:hover{background:var(--soft)}
    #ledger .lg-grid .lg-list tr[aria-current=true]{background:var(--tint)}
    #ledger .lg-list [aria-current=true] td:first-child{box-shadow:inset 3px 0 var(--accent)}
    #ledger .lg-pick{background:none;color:var(--text);font-size:13px;border:0;padding:9px 0;letter-spacing:0;font-weight:500}
    #ledger [aria-current=true] .lg-pick{color:var(--accent);font-weight:700}
    #ledger .lg-page{margin-top:16px;font-size:12px;color:var(--muted)}
    #ledger .lg-page .btn{width:34px;height:34px;padding:0;min-width:0}
    #ledger .lg-pager{display:flex;align-items:center;gap:10px}
    #ledger .lg-page output{color:var(--text);font-size:13px}
    #ledger .lg-empty{padding:38px 0;text-align:center;font-size:14px;color:var(--muted)}
    #ledger .lg-empty button{margin:16px auto 0}
    #ledger .lg-detail{scroll-margin-top:92px}
    #ledger .lg-detail h2{letter-spacing:0}
    #ledger .lg-left{scroll-margin-top:92px}
    #ledger .lg-reason{margin:15px 0 14px;padding:12px 14px;border-radius:12px;background:var(--soft);font-size:13px;line-height:1.7;white-space:normal}
    #ledger .lg-reason strong{font-size:14px;color:var(--text)}
    #ledger .lg-reason p{margin:4px 0 0;color:var(--muted)}
    #ledger .lg-detail td small{color:var(--muted);font-size:11px;padding-left:7px}
    #ledger .lg-detail td:first-child{font-weight:500}
    #ledger .lg-grid .lg-detail tr>td{padding-block:10px}
    #ledger .lg-grid .lg-detail td:last-child{font-weight:600}
    #ledger .lg-plain{color:var(--muted)}
    #ledger .lg-fees{margin:15px 0 0;display:grid;grid-template-columns:1fr 1fr;gap:10px 18px}
    #ledger .lg-fees div{min-width:0;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:4px 10px}
    #ledger .lg-fees dt{font-size:12px;color:var(--muted)}
    #ledger .lg-fees dd{margin:0;font-weight:600;font-size:14px}
    #ledger .lg-note{margin:14px 0 0;white-space:normal}
    #ledger .lg-return{display:none}
    @container lg (max-width:1050px){
      #ledger .lg-grid .lg-list .lg-colfee{display:none}
      #ledger .lg-detail td small{display:block;padding:0}
    }
    @container lg (max-width:820px){
      #ledger .lg-grid{grid-template-columns:minmax(0,1fr);gap:14px}
      #ledger .lg-grid .lg-list .lg-colfee{display:table-cell}
      #ledger .lg-return{display:inline-flex;margin-top:10px}
      #ledger .lg-detail td small{display:inline;padding-left:6px}
    }
    @container lg (max-width:470px){
      #ledger .lg-grid .lg-list .lg-colfee{display:none}
      #ledger .lg-grid td,#ledger .lg-grid th{padding-inline:3px;font-size:12px}
      #ledger .lg-grid th{font-size:11px}
      #ledger .lg-toolbar{gap:5px}
      #ledger .lg-toolbar select,#ledger .lg-date input{padding-inline:5px;font-size:12px}
      #ledger .lg-toolbar .btn{padding-inline:8px;font-size:12px}
      #ledger .lg-grid .lg-list tr>:first-child{padding-left:6px}
      #ledger .lg-grid .lg-list tr>:last-child{padding-right:4px}
      #ledger .lg-grid .lg-list td small{white-space:normal;max-width:116px}
      #ledger .lg-pick{font-size:12px}
      #ledger .lg-grid .lg-detail td small{display:block;padding:0}
      #ledger .lg-fees div{display:block}
      #ledger .lg-fees dd{margin-top:3px}
      #ledger .lg-grid .lg-date{grid-template-columns:1fr 1fr}
      #ledger .lg-date .lg-link{justify-self:start}
      #ledger .lg-grid .lg-date[hidden]{display:none}
    }
    @container lg (max-width:340px){
      #ledger .lg-grid .panel{padding:13px}
      #ledger .lg-grid .lg-list tr>:first-child{padding-left:5px}
      #ledger .lg-grid td,#ledger .lg-pick{font-size:11.5px}
      #ledger .lg-grid .lg-list td small{font-size:10.5px}
      #ledger .lg-grid .lg-list td:nth-child(2){white-space:normal}
      #ledger .lg-grid th{font-size:10.5px}
      #ledger .lg-grid td,#ledger .lg-grid th{padding-inline:2px}
      #ledger .lg-toolbar select{font-size:11px}
      #ledger .lg-head{gap:6px}
      #ledger .lg-head .btn{font-size:12px;padding:7px 8px}
    }
  `

  function events(days, months) {
    const schedule = new Map(months.map((m) => [m.exec, m]))
    const records = []
    let previousSide = ''
    days.forEach((d, i) => {
      const month = schedule.get(d[0]),
        initial = i === 0
      const prev = days[i - 1]
      const flip = !initial && d[12] !== prev[12]
      if (!month && !flip && !initial) return
      const joint = Boolean(month && flip)
      const rotation = Boolean(month && !initial && previousSide !== month.side)
      const type = initial ? '初始建仓' : joint ? '月调与红利切换' : month ? '月度调仓' : '红利切换'
      const action = initial
        ? month.side + '建仓'
        : rotation
          ? previousSide + ' → ' + month.side
          : month
            ? '维持' + month.side
            : state(prev) + ' → ' + state(d)
      const why = []
      if (month) {
        const relation = month.p < 0.5 ? '低于' : month.p > 0.5 ? '高于' : '等于'
        why.push(
          '成长比值 Q 为 ' +
            num(month.q, 4) +
            '，' +
            relation +
            '近 121 日中位数 ' +
            num(month.median, 4) +
            '，分位为 ' +
            pct(month.p) +
            '。成长目标 ' +
            pct(month.growth) +
            '。',
        )
        if (!flip)
          why.push(
            '红利预算 ' +
              pct(month.budget) +
              ' 配置于' +
              state(d) +
              (month.cash > 1e-8 ? '，另留控波现金 ' + pct(month.cash) : '') +
              '。',
          )
      }
      if (flip) {
        const reason = []
        if (d[12]) {
          if (prev[10] < -0.025) reason.push('250 日均线偏离率 ' + pct(prev[10]) + ' 低于 −2.5%')
          if (prev[11] < 30) reason.push('RSI14 为 ' + num(prev[11]) + '，低于 30')
        } else {
          reason.push('250 日均线偏离率 ' + pct(prev[10]) + ' 达到 6% 卖出条件')
        }
        why.push(
          reason.join('，且 ') + '。' + (d[12] ? '从防守仓转入上证红利。' : '从上证红利转入防守仓。'),
        )
      }
      const caption = rotation ? '成长换边' : month ? (initial ? '首次配置' : '月度调仓') : '红利切换'
      const brief = joint
        ? '转入' + state(d)
        : month && !rotation
          ? month.side + ' ' + pct(month.growth)
          : action
      records.push({
        i,
        d,
        month,
        flip,
        initial,
        joint,
        rotation,
        type,
        action,
        why,
        caption,
        brief,
        signal: month ? month.signal : prev[0],
        pre: d[18],
        after: d.slice(3, 10),
        beforeNav: d[1] / (1 - d[17]),
      })
      if (month) previousSide = month.side
    })
    return records.reverse()
  }

  function exportRows(records) {
    const header = [
      '执行日',
      '信号日',
      '调仓类型',
      '配置变化',
      '红利状态',
      '触发依据',
      '调仓前净值',
      '计费双边换手',
      '计费成交额（净值单位）',
      '费用占调仓前净值',
      '费用（净值单位）',
      '调仓后净值',
    ]
    for (const [name, code] of assets) {
      const label = name + (code ? ' ' + code : '')
      header.push(label + '调前', label + '调后', label + '变动（百分点）')
    }
    const rows = records.map((e) => {
      const r = [
        e.d[0],
        e.signal,
        e.type,
        e.action,
        state(e.d),
        e.why.join(''),
        num(e.beforeNav, 12),
        pct(e.d[16], 8),
        num(e.beforeNav * e.d[16], 12),
        pct(e.d[17], 8),
        num(e.beforeNav * e.d[17], 12),
        num(e.d[1], 12),
      ]
      e.after.forEach((v, j) => {
        r.push(e.pre ? pct(e.pre[j], 8) : '', pct(v, 8), e.pre ? num(100 * (v - e.pre[j]), 8) : '')
      })
      return r
    })
    const csv = [header, ...rows]
      .map((r) => r.map((x) => '"' + String(x).replace(/"/g, '""') + '"').join(','))
      .join('\r\n')
    const uri = URL.createObjectURL(new Blob(['\ufeff', csv], { type: 'text/csv;charset=utf-8' }))
    const a = document.createElement('a')
    a.href = uri
    a.download = 'CR18-调仓记录-' + records.at(-1).d[0] + '_' + records[0].d[0] + '.csv'
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(uri), 3000)
  }

  function change(v) {
    const points = Math.abs(v) * 100
    if (points < 0.000002) return '<span class="lg-plain">—</span>'
    const digits = points < 0.005 ? 4 : 2
    return (
      '<span class="' +
      (v > 0 ? 'pos' : 'neg') +
      '">' +
      (v > 0 ? '+' : '−') +
      (points < 0.00005 ? '&lt;0.0001' : num(points, digits)) +
      '</span>'
    )
  }

  function detail(e) {
    const d = e.d
    const redOnly = e.flip && !e.month
    const intro = e.joint ? e.action + '，红利预算转入' + state(d) : e.action
    const note = e.initial
      ? '初始建仓免收交易费，未设调前持仓。'
      : '调前按执行日收盘价估值，变动按权重百分点计。' +
        (redOnly
          ? '本次仅切换红利预算。成长份额未变，费用会影响持仓占比。'
          : e.joint
            ? '月调和红利切换合并，按各资产净变动计费。'
            : '') +
        '单边费率 0.10%，成交额和费用以净值为单位，费用占比以调前净值为分母。'
    return `<div class="lg-head"><div><h2 tabindex="-1" id="lg-detail-title">${d[0]}</h2>
      <p class="lg-caption">${e.type} · ${e.signal} 发出信号</p></div>
      <button type="button" data-do="overview" class="lg-link">查看当日组合 ${arrow}</button></div>
      <div class="lg-reason"><strong>${escape(intro)}</strong>${e.why.map((v) => '<p>' + escape(v) + '</p>').join('')}</div>
      <table aria-label="执行前后各资产占总账户的权重"><thead><tr><th>资产</th><th>调前</th><th>调后</th><th>变动<span> (百分点)</span></th></tr></thead><tbody>
      ${assets
        .map(
          ([name, code], j) => `<tr><td>${name}${code ? '<small>' + code + '</small>' : ''}</td>
      <td>${e.pre ? pct(e.pre[j]) : '—'}</td><td>${pct(e.after[j])}</td><td>${e.pre ? change(e.after[j] - e.pre[j]) : '—'}</td></tr>`,
        )
        .join('')}
      </tbody></table>
      <dl class="lg-fees"><div><dt>计费双边换手</dt><dd>${pct(d[16])}</dd></div>
      <div><dt>费用占比</dt><dd>${pct(d[17], 4)}</dd></div>
      <div><dt>计费成交额</dt><dd>${num(e.beforeNav * d[16], 6)}</dd></div>
      <div><dt>交易费用</dt><dd>${num(e.beforeNav * d[17], 6)}</dd></div>
      <div><dt>调前净值</dt><dd>${num(e.beforeNav, 6)}</dd></div>
      <div><dt>调后净值</dt><dd>${num(d[1], 6)}</dd></div></dl>
      <p class="lg-note">${note}</p>
      <button type="button" data-do="return" class="lg-link lg-return">${undo} 回到列表</button>`
  }

  let owner, cursor
  window.renderLedger = function (i) {
    const root = document.getElementById('ledger')
    if (!root) return
    const days = DATA.days,
      monthRows = DATA.months
    const idx = Number.isInteger(i) ? Math.max(0, Math.min(i, days.length - 1)) : days.length - 1
    if (root === owner && idx === cursor && root.querySelector('#lg-results')) return
    owner = root
    cursor = idx
    const all = events(days, monthRows)
    const years = [...new Set(all.map((e) => e.d[0].slice(0, 4)))]
    const choices = [
      ['all', '全部类型', () => true],
      ['month', '月调（含合并）', (e) => e.month && !e.initial],
      ['div', '红利切换（含合并）', (e) => e.flip],
      ['joint', '同日合并', (e) => e.joint],
      ['rotation', '成长换边', (e) => e.rotation],
      ['init', '初始建仓', (e) => e.initial],
    ]
    const nearest = all.find((e) => e.i <= idx) || all.at(-1)
    let filtered = all,
      current = nearest,
      page = 0
    const size = 8
    const first = days[0][0],
      last = days.at(-1)[0]
    const options = choices
      .map(([id, name]) => '<option value="' + id + '">' + name + '</option>')
      .join('')
    root.innerHTML = `<style>${css}</style><div class="lg-grid">
      <section class="panel lg-left" aria-label="交易列表">
        <div class="lg-head"><div><h2>调仓记录</h2><p class="lg-caption">${all.length - 1} 次调仓 · 1 次建仓</p></div>
        <button type="button" class="btn" data-do="export" title="导出全部筛选记录">${download} 导出 CSV</button></div>
        <div class="lg-toolbar">
          <select aria-label="按执行年份筛选" id="lg-year"><option value="">全部年份</option>${years.map((y) => '<option>' + y + '</option>').join('')}</select>
          <select aria-label="按调仓类型筛选" id="lg-kind">${options}</select>
          <button type="button" data-do="dates" class="btn" aria-controls="lg-dates" aria-expanded="false">日期范围</button>
        </div>
        <div id="lg-dates" class="lg-date" hidden>
          <label>起始执行日<input type="date" id="lg-from" min="${first}" max="${last}"></label>
          <label>截止执行日<input type="date" id="lg-to" min="${first}" max="${last}"></label>
          <button type="button" class="lg-link" data-do="clear">清除筛选</button>
        </div>
        <div class="lg-line" id="lg-range" hidden><span class="lg-caption"></span><button type="button" class="lg-link" data-do="clear">清除筛选</button></div>
        <div id="lg-results"></div>
        <div class="lg-page"><span id="lg-count" aria-live="polite"></span>
          <div class="lg-pager"><button type="button" class="btn" data-do="prev" aria-label="上一页">${undo}</button>
          <output id="lg-page" aria-label="页码"></output>
          <button type="button" class="btn" data-do="next" aria-label="下一页">${arrow}</button></div>
        </div>
      </section>
      <section class="panel lg-detail" aria-label="单次调仓明细"></section></div>`
    const get = (sel) => root.querySelector(sel)
    const left = get('.lg-left'),
      right = get('.lg-detail')
    const year = get('#lg-year'),
      kind = get('#lg-kind'),
      from = get('#lg-from'),
      to = get('#lg-to')
    const btn = (name) => get('[data-do="' + name + '"]')
    function show() {
      root.querySelectorAll('tr[data-id]').forEach((tr) => {
        const selected = Number(tr.dataset.id) === current.i
        tr.setAttribute('aria-current', String(selected))
        tr.querySelector('button').setAttribute('aria-pressed', String(selected))
      })
      right.innerHTML = current ? detail(current) : '<div class="lg-empty">请选择有效的调仓日期</div>'
    }
    function draw() {
      const dates = get('#lg-range')
      dates.hidden = !get('#lg-dates').hidden || (!from.value && !to.value)
      dates.firstElementChild.textContent = (from.value || first) + ' 至 ' + (to.value || last)
      const numPages = Math.ceil(filtered.length / size)
      const range = filtered.slice(page * size, (page + 1) * size)
      const empty =
        from.value && to.value && from.value > to.value
          ? '起始日期应早于或等于截止日期'
          : '所选条件下没有调仓记录'
      get('#lg-results').innerHTML = !range.length
        ? '<div class="lg-empty">' +
          empty +
          '<br><button class="btn" type="button" data-do="clear">清除筛选</button></div>'
        : `<table class="lg-list" aria-label="按收盘执行日倒序的调仓记录"><thead>
           <tr><th>执行日</th><th>事项</th><th>双边换手</th><th class="lg-colfee">费用占比</th></tr></thead>
           <tbody>${range
             .map(
               (
                 e,
               ) => `<tr data-id="${e.i}"><td><button type="button" class="lg-pick" aria-label="查看 ${e.d[0]} ${e.type}">${e.d[0]}</button></td>
             <td>${e.joint ? '同日合并' : e.caption}<small>${escape(e.brief)}</small></td>
             <td>${e.initial ? '—' : pct(e.d[16])}</td><td class="lg-colfee">${e.initial ? '免收' : pct(e.d[17], 4)}</td></tr>`,
             )
             .join('')}</tbody></table>`
      get('#lg-count').textContent = range.length
        ? page * size + 1 + '–' + (page * size + range.length) + ' / ' + filtered.length + ' 条'
        : '0 条记录'
      get('#lg-page').textContent = numPages ? page + 1 + ' / ' + numPages : '0 / 0'
      btn('prev').disabled = page === 0
      btn('next').disabled = page + 1 >= numPages
      btn('export').disabled = !range.length
      show()
    }
    function filter(updateDate = true) {
      const test = choices.find((c) => c[0] === kind.value)[2]
      filtered = all.filter(
        (e) =>
          (!year.value || e.d[0].startsWith(year.value)) &&
          test(e) &&
          (!from.value || e.d[0] >= from.value) &&
          (!to.value || e.d[0] <= to.value),
      )
      current = filtered.includes(current) ? current : filtered[0]
      if (current && updateDate) {
        cursor = current.i
        window.CR.reflectOrder(current.i)
      }
      page = current ? Math.floor(filtered.indexOf(current) / size) : 0
      draw()
    }
    root.onchange = (e) => {
      if (e.target === year) from.value = to.value = ''
      if (e.target === from || e.target === to) year.value = ''
      filter()
    }
    root.onclick = (e) => {
      const row = e.target.closest('tr[data-id]')
      if (row) {
        current = all.find((x) => x.i === Number(row.dataset.id))
        cursor = current.i
        window.CR.reflectOrder(current.i)
        show()
        if (right.getBoundingClientRect().top > left.getBoundingClientRect().top + 40) {
          get('#lg-detail-title').focus({ preventScroll: true })
          right.scrollIntoView({ block: 'start' })
        }
        return
      }
      const button = e.target.closest('[data-do]')
      if (!button || button.disabled) return
      switch (button.dataset.do) {
        case 'dates': {
          const fields = get('#lg-dates')
          fields.hidden = !fields.hidden
          button.setAttribute('aria-expanded', String(!fields.hidden))
          get('#lg-range').hidden = !fields.hidden || (!from.value && !to.value)
          break
        }
        case 'clear':
          year.value = from.value = to.value = ''
          kind.value = 'all'
          current = nearest
          filter()
          break
        case 'export':
          exportRows(filtered)
          break
        case 'overview':
          window.CR.go('overview', current.i)
          break
        case 'return':
          left.scrollIntoView({ block: 'start' })
          get('tr[aria-current=true] button').focus({ preventScroll: true })
          break
        case 'prev':
        case 'next':
          page += button.dataset.do === 'prev' ? -1 : 1
          current = filtered[page * size]
          cursor = current.i
          window.CR.reflectOrder(current.i)
          draw()
          break
      }
    }
    // Visiting the log should not replace the latest signal date with an older execution.
    filter(false)
  }
})()
