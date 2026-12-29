// 仓位、触发距离、收益统计和调仓表。共用数据和格式函数在 app.js 的 window.Trend 里。
;(() => {
  const $ = (id) => document.getElementById(id)
  const T = () => window.Trend
  const dot = (c) => `<i class="dot" style="background:var(--${c})"></i>`
  const GATES = [120, 200, 300]
  const [BUY, SELL] = [-0.025, 0.06]

  function terms(list, signs) {
    return `<div class="terms">${list.map(([v, note], k) => `${k ? `<i>${k === list.length - 1 ? '=' : signs}</i>` : ''}<div class="${k === list.length - 1 ? 'out' : ''}"><b>${v}</b><span>${note}</span></div>`).join('')}</div>`
  }

  function holding(i) {
    const t = T()
    const d = t.days[i]
    const w = t.weights(d)
    const latest = i === t.last
    const cash = Number($('cash').value)
    const ok = Number.isFinite(cash) && cash > 0 && cash <= 1e12
    const money = (v) => (ok ? (cash * v).toLocaleString('zh-CN', { maximumFractionDigits: 0 }) : '—')
    $('holdTitle').textContent = latest ? '现在的仓位' : `${t.dates[i]} 的仓位`
    $('split').hidden = latest
    $('split').setAttribute('aria-label', t.assets.map((s, k) => `${s.name} ${t.pct(w[k])}`).join('，'))
    $('split').innerHTML = t.assets.map((s, k) => (w[k] > 0.0005 ? `<i style="flex:${w[k]};background:var(--${s.c})"></i>` : '')).join('')

    const plan = DATA.months.findLast((m) => m.signal <= t.dates[i])
    const n = plan.surge ? 3 : plan.above.filter(Boolean).length
    const half = d[t.STATE] > 0 ? 1 : 0.5
    const red = plan.dividend * half
    const rest = 1 - plan.growth - red
    const bond = Math.min(0.2, rest)
    const bucket = (name, picks, formula) => `<div class="bucket"><h3>${name}</h3><b>${t.pct(picks.reduce((s, k) => s + w[k], 0))}</b>
      <div class="assets">${picks.map((k) => `<div class="asset ${w[k] < 0.0005 ? 'off' : ''}"><span>${dot(t.assets[k].c)}${t.assets[k].name}<small>${t.assets[k].etf}</small></span><span>${t.pct(w[k])}</span><span>${money(w[k])}${ok ? ' 元' : ''}</span></div>`).join('')}</div>${formula}</div>`
    $('buckets').innerHTML =
      bucket('成长', [0, 1], terms([[t.pct(plan.base, 0), '按波动分到'], [`${n}/3`, plan.surge ? '急涨算站满' : '站上均线'], [plan.k.toFixed(2), '控波动'], [t.pct(plan.growth), '目标']], '×')) +
      bucket('红利', [2], terms([[t.pct(plan.dividend, 0), '红利预算'], [t.pct(half, 0), half < 1 ? '信号那半已卖出' : '两半都拿着'], [t.pct(red), '目标']], '×')) +
      bucket('防守', [3, 4], terms([[t.pct(bond, 0), '国债，最多 20%'], [t.pct(rest - bond, 0), '货币基金'], [t.pct(rest), '目标']], '+'))
    const trade = DATA.trades.findLast((x) => x.exec <= t.dates[i])
    $('holdNote').textContent = `算式用的是 ${plan.signal} 那次定仓。实际仓位会随涨跌漂移，目标变动不到 3 个百分点也不调。${trade ? `上次调仓 ${trade.exec}。` : ''}ETF 只是示例，金额只在你的浏览器里算，不保存也不上传。`
  }

  // 每个触发条件换算成同一个单位：价格还要涨跌多少。
  function triggers(i) {
    const t = T()
    const d = t.days[i]
    const latest = i === t.last
    const gate = d.slice(t.GATE, t.GATE + 3)
    const n = gate.filter((g) => g > 0).length
    const surge = !!d[t.SURGE]
    const all = gate.map((g, k) => ({ name: `${GATES[k]} 日均线`, need: 1 / (1 + g) - 1, c: 'cy' }))
    const rise = all.filter((x) => x.need >= 0).sort((a, b) => a.need - b.need)
    const fall = all.filter((x) => x.need < 0).sort((a, b) => b.need - a.need)
    rise.forEach((x, k) => {
      const c = n + k + 1
      x.name = '涨过 ' + x.name
      x.then = c === 3 ? '站满三条，当天就重算' : surge ? '急涨有效期内不影响' : `月底成长拿到份额的 ${c}/3`
    })
    fall.forEach((x, k) => {
      const c = n - k - 1
      x.name = '跌破 ' + x.name
      x.then = surge ? '急涨有效期内不影响' : c ? `月底成长降到份额的 ${c}/3` : '月底成长清零'
    })
    const p = t.live.price
    const state = d[t.STATE]
    const at = (line) => (1 + line) / (1 + d[t.DEV]) - 1
    const price = (v) => (latest && v ? ` ${v.toFixed(3)}` : '')
    const red = []
    if (state === 0) {
      red.push({ name: `跌到买入线${price(p.buy)}`, need: at(BUY), then: '买回信号那一半' })
      if (latest && p.rebuy) red.push({ name: `涨到认错线${price(p.rebuy)}`, need: p.rebuy / p.now - 1, then: '卖早了，认错买回' })
    } else if (state === 1) red.push({ name: `涨到卖出线${price(p.sell)}`, need: at(SELL), then: '卖出信号那一半' })
    else if (latest && p.trail) red.push({ name: `回落到${price(p.trail)}`, need: p.trail / p.now - 1, then: '卖出信号那一半' })
    red.forEach((x) => (x.c = 'red'))

    const rows = [...rise, ...fall, ...red]
    const needs = rows.map((x) => x.need)
    const room = Math.max(0.06, Math.max(0, ...needs) - Math.min(0, ...needs)) * 0.06
    const lo = Math.min(0, ...needs) - room
    const hi = Math.max(0, ...needs) + room
    const x = (v) => ((v - lo) / (hi - lo)) * 100
    const near = rows.reduce((a, b) => (Math.abs(b.need) < Math.abs(a.need) ? b : a))
    const row = (r) => `<div class="trig"><span>${r.name}</span><div class="track"><i class="${r.need < 0 ? 'back' : ''}" style="left:${Math.min(x(0), x(r.need))}%;width:${Math.abs(x(r.need) - x(0))}%;background:var(--${r.c})"></i></div><b class="${r === near ? 'close' : ''}">${t.pct(r.need, 1, true)}</b><span>${r.then}</span></div>`
    const head = (name, note, gap) => `<div class="trig head ${gap}"><span>${name}</span><div class="track"><em>${note}</em></div><b></b><span></span></div>`
    $('triggers').style.setProperty('--zero', x(0) + '%')
    $('triggers').innerHTML =
      head('创业板', latest ? '现在' : '当天', '') + [...rise, ...fall].map(row).join('') +
      (red.length ? head(`510880${latest ? `，现价 ${p.now.toFixed(3)} 元` : ''}`, latest ? '现在' : '当天', 'gap') + red.map(row).join('') : '')
    $('triggerTitle').textContent = latest ? '离下次买卖还有多远' : `${t.dates[i]} 离买卖有多远`
    $('triggerNote').textContent = `最近的是${near.c === 'red' ? ' 510880 ' : '创业板'}${near.name.split(/ \d\.\d/)[0]}，还差 ${t.pct(near.need, 1, true)}。`

    const fact = (b, text) => `<div><b>${b}</b>${text}</div>`
    const plan = DATA.months.findLast((m) => m.signal <= t.dates[i])
    $('facts').innerHTML =
      fact(surge ? '急涨信号有效' : n === 3 ? '已经站满，不用看急涨' : '急涨没触发', `门槛是 5 天涨 ${t.pct(d[t.NEED])}，${latest ? '现在' : '当天'}是 ${t.pct(d[t.GAIN], 1, true)}。`) +
      fact(`510880 的 RSI 是 ${d[t.RSI].toFixed(0)}`, state === 0 ? '跌破 30 也会买入。' : '信号那一半已经拿着，只看什么时候卖。') +
      (latest ? fact(`${t.cn(t.live.monthEnd ? t.dates[i] : t.live.nextMonthEnd)}收盘定仓`, '每月最后一个交易日算一次。510880 的线跟着均线走，每天会变。') : fact(`上次定仓 ${plan.signal}`, `${plan.why}。`))
  }

  function yearRows() {
    const t = T()
    const ends = []
    t.dates.forEach((d, j) => {
      if (j === t.last || t.dates[j + 1].slice(0, 4) !== d.slice(0, 4)) ends.push(j)
    })
    return ends.map((e, k) => ({ name: t.dates[e].slice(0, 4), v: t.lines.map((l) => t.days[e][l.k] / t.days[k ? ends[k - 1] : 0][l.k] - 1) }))
  }
  function yearChart() {
    const t = T()
    window.TrendCharts.bars($('yearPlot'), {
      groups: yearRows(), series: t.lines, label: '每年收益', fmt: (v, n) => t.pct(v, n), short: (g, wide) => (wide ? g.name : `’${g.name.slice(2)}`),
    })
  }
  let heat = 'nav'
  function returns() {
    const t = T()
    const years = yearRows()
    const wins = (k) => years.filter((y) => y.v[0] > y.v[k]).length
    $('yearNote').textContent = `${years.length} 个年份里，${wins(1)} 年跑赢红利，${wins(2)} 年跑赢沪深300，${years.filter((y) => y.v[0] < 0).length} 年亏钱。${years.at(-1).name} 年截至 ${t.dates[t.last]}。`
    $('yearLegend').innerHTML = t.lines.map((l) => `<span>${dot(l.c)}${l.name}</span>`).join('')

    const turn = t.find('2021-08-02')
    const spans = [
      ['2012 到 2016', 0, t.find('2016-12-30')],
      ['2017 到 2021 年 7 月', t.find('2016-12-30'), turn],
      ['2021 年 8 月至今', turn, t.last],
      ['全部', 0, t.last],
    ]
    $('spans').innerHTML = `<thead><tr><th></th>${t.lines.map((l) => `<th>${l.short}</th>`).join('')}</tr></thead><tbody>` +
      spans.map(([name, x, y]) => `<tr><td>${name}</td>${t.lines.map((l) => t.stats(l.k, x, y)).map((s) => `<td>${t.pct(s.cagr)}<small>(${t.pct(s.dd, 0)})</small></td>`).join('')}</tr>`).join('') + '</tbody>'
    const rows = [1, 3, 5].map((n) => {
      const size = n * 243
      const against = (k) => {
        let win = 0
        let worst = Infinity
        for (let j = size; j <= t.last; j++) {
          const [p, q] = [t.days[j - size], t.days[j]]
          const rel = q[t.NAV] / p[t.NAV] / (q[k] / p[k])
          win += rel > 1
          worst = Math.min(worst, rel)
        }
        return `<td>${t.pct(win / (t.last - size + 1), 0)}</td><td>${t.pct(worst ** (1 / n) - 1, 1, true)}</td>`
      }
      return `<tr><td>${n} 年</td>${against(t.DIV)}${against(t.CSI)}</tr>`
    })
    $('hold').innerHTML = `<thead><tr><th>拿满</th><th>跑赢红利</th><th>最差</th><th>跑赢沪深300</th><th>最差</th></tr></thead><tbody>${rows.join('')}</tbody>`
    $('heats').onclick = (e) => {
      if (!e.target.dataset.h) return
      heat = e.target.dataset.h
      heatmap(years)
    }
    heatmap(years)
  }
  function heatmap(years) {
    const t = T()
    t.press('heats', 'h', heat)
    const [base, slot] = { nav: [null, 0], div: [t.DIV, 1], csi: [t.CSI, 2] }[heat]
    const ends = {}
    t.dates.forEach((d, j) => (ends[d.slice(0, 7)] = j))
    const keys = Object.keys(ends)
    const value = {}
    keys.forEach((k, n) => {
      const [p, q] = [t.days[n ? ends[keys[n - 1]] : 0], t.days[ends[k]]]
      value[k] = q[t.NAV] / p[t.NAV] - 1 - (base ? q[base] / p[base] - 1 : 0)
    })
    const cell = (v, scale) => (v === undefined ? '<td></td>' : `<td style="background:rgba(var(--${v > 0 ? 'up' : 'down'}),${Math.min(0.5, 0.05 + Math.abs(v) * scale).toFixed(2)})">${t.num(v, 1)}</td>`)
    $('heat').innerHTML = `<thead><tr><th>%</th>${Array.from({ length: 12 }, (_, m) => `<th>${m + 1}月</th>`).join('')}<th>全年</th></tr></thead><tbody>` +
      [...years].reverse().map((y) => `<tr><td>${y.name}</td>${Array.from({ length: 12 }, (_, m) => cell(value[`${y.name}-${String(m + 1).padStart(2, '0')}`], 4)).join('')}${cell(y.v[0] - (base ? y.v[slot] : 0), 1)}</tr>`).join('') + '</tbody>'
  }

  let filter = 'all'
  const FEW = innerWidth > 760 ? 12 : 5
  let shown = FEW
  const KINDS = {
    all: () => true,
    month: (x) => x.why.includes('月底定仓'),
    early: (x) => x.why.some((w) => w.includes('提前定仓')),
    red: (x) => x.why.some((w) => w.startsWith('红利')),
  }
  function ledger() {
    const t = T()
    const rows = DATA.trades.filter(KINDS[filter]).reverse()
    const cell = (x, y) => (Math.abs(x - y) < 0.0005 ? `<td class="was">${t.pct(y, 0)}</td>` : `<td><span class="was">${t.pct(x, 0)} 到</span> ${t.pct(y, 0)}</td>`)
    t.press('kinds', 'k', filter)
    $('tradeTitle').textContent = `一共调了 ${DATA.trades.length} 次，平均每年 ${(DATA.trades.length / t.span(0, t.last)).toFixed(0)} 次`
    $('trades').innerHTML = `<thead><tr><th>执行日</th><th class="left">原因</th><th>成长</th><th>红利</th><th>防守</th><th>买卖合计</th></tr></thead><tbody>` +
      rows.slice(0, shown).map((x) => `<tr><td>${x.exec}</td><td class="left">${x.why.join('；')}</td>${cell(t.growth(x.before), t.growth(x.after))}${cell(x.before[2], x.after[2])}${cell(t.guard(x.before), t.guard(x.after))}<td>${t.pct(x.turnover, 0)}</td></tr>`).join('') + '</tbody>'
    $('more').hidden = rows.length <= FEW
    $('more').textContent = shown > FEW ? '收起' : `显示全部 ${rows.length} 次`
    $('more').onclick = () => {
      shown = shown > FEW ? FEW : Infinity
      ledger()
    }
    $('kinds').onclick = (e) => {
      if (!e.target.dataset.k) return
      filter = e.target.dataset.k
      shown = FEW
      ledger()
    }
    $('plans').innerHTML = `<thead><tr><th>收盘日</th><th class="left">为什么算</th><th>按波动分到</th><th>站上均线</th><th>组合波动</th><th>减仓后保留</th><th>成长目标</th><th>红利预算</th><th>结果</th></tr></thead><tbody>` +
      DATA.months.slice(-24).reverse().map((m) => `<tr><td>${m.signal}</td><td class="left">${m.why.replace('，提前定仓', '').replace('月底定仓', '月底')}${m.surge && !m.why.startsWith('急涨') ? '，急涨有效' : ''}</td><td>${t.pct(m.base)}</td><td class="dots" aria-label="${m.above.filter(Boolean).length} 条">${m.above.map((x) => `<i class="${x ? 'on' : ''}"></i>`).join('')}</td><td>${t.pct(m.vol)}</td><td>${t.pct(m.k, 0)}</td><td>${t.pct(m.growth)}</td><td>${t.pct(m.dividend)}</td><td>${m.exec ? m.exec.slice(5) + ' 调仓' : m.signal === t.live.asof && t.live.pending ? '等待执行' : '变动小，没调'}</td></tr>`).join('') + '</tbody>'
  }
  window.TrendViews = { holding, triggers, returns, yearChart, ledger, GATES, BUY, SELL }
})()
