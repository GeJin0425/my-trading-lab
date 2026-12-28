// 信号、调仓、收益和说明四个分区。共用数据和格式函数在 app.js 的 window.Trend 里。
;(() => {
  const $ = (id) => document.getElementById(id)
  const T = () => window.Trend
  const NAMES = ['120 日均线', '200 日均线', '300 日均线']

  function growthCard(i) {
    const t = T()
    const gate = t.days[i].slice(t.GATE, t.GATE + 3)
    const n = gate.filter((g) => g > 0).length
    const max = Math.max(0.1, ...gate.map(Math.abs))
    const d = t.days[i]
    const surge = d[t.SURGE]
    const head = n === 3 ? '三条都站上，拿满' : surge ? '急涨有效期内，先拿满' : n ? `站上 ${n} 条，拿三分之${'零一二'[n]}` : '一条都没站上，不拿成长'
    return `<section class="panel"><div class="panelhead"><h2>成长：${head}</h2><span class="muted small">月底定，急涨或站满会提前</span></div>
      ${gate.map((g, k) => `<div class="gate"><span>${NAMES[k]}</span><div class="track"><i style="${g < 0 ? 'right' : 'left'}:50%;width:${(Math.abs(g) / max) * 48}%;background:var(--${g > 0 ? 'accent' : 'cash'})"></i></div><b>${t.pct(g, 1, true)}</b></div>`).join('')}
      <p class="why">创业板离均线多远，中线就是均线。${n ? '' : `要涨 ${t.pct(1 / (1 + Math.max(...gate)) - 1, 0)} 才能碰到最近的一条。`}</p>
      <p class="why">急涨门槛：5 天涨 ${t.pct(d[t.NEED])}，${i === t.last ? '现在' : '当天'}是 ${t.pct(d[t.GAIN], 1, true)}。${surge ? '急涨信号有效。' : ''}</p></section>`
  }

  function dividendCard(i) {
    const t = T()
    const d = t.days[i]
    const state = d[t.STATE]
    const head = ['信号那一半已经卖出', '信号那一半持有中', '认错买回，持有中'][state]
    let body
    if (i === t.last) {
      const p = t.live.price
      const points = [
        p.buy && { v: p.buy, n: '买入' },
        p.sell && { v: p.sell, n: '卖出' },
        p.trail && { v: p.trail, n: '回落卖出' },
        p.rebuy && { v: p.rebuy, n: '认错买回' },
      ].filter(Boolean)
      const all = [...points.map((x) => x.v), p.now]
      const lo = Math.min(...all)
      const size = Math.max(...all) - lo || 1
      const at = (v) => ((v - lo) / size) * 100
      const mark = (v, n, cls = '') => `<div class="${cls}" style="left:${at(v)}%"><b>${v.toFixed(3)}</b><span>${n}</span></div>`
      const far = points.map((x) => `${x.n}还差 ${t.pct(x.v / p.now - 1, 1, true)}`).join('，')
      body = `<div class="ruler">${points.map((x) => mark(x.v, x.n)).join('')}${mark(p.now, '现在', 'now')}</div>
        <p class="why">510880 的价格（元）。${far}。${state ? '' : `RSI 跌破 30 也会买入，现在 ${d[t.RSI].toFixed(0)}。`}买入线和卖出线跟着均线走，每天会变。</p>`
    } else {
      body = `<div class="gate"><span>离 250 日线</span><div class="track"><i style="${d[t.DEV] < 0 ? 'right' : 'left'}:50%;width:${Math.min(48, Math.abs(d[t.DEV]) * 240)}%;background:var(--orange)"></i></div><b>${t.pct(d[t.DEV], 1, true)}</b></div>
        <p class="why">低于 −2.5% 或 RSI 低于 30 买入，高于 +6% 卖出。当天 RSI ${d[t.RSI].toFixed(0)}。</p>`
    }
    return `<section class="panel"><div class="panelhead"><h2>红利：${head}</h2><span class="muted small">每天看</span></div>${body}</section>`
  }

  function signals(i) {
    const t = T()
    const from = Math.max(0, i - 730)
    const to = Math.min(t.last, Math.max(i, from + 240))
    const part = t.days.slice(from, to + 1)
    const dates = part.map((d) => d[0])
    const plans = DATA.months.filter((m) => m.signal <= t.dates[i]).slice(-24).reverse()
    $('view-signals').innerHTML = `<div class="grid">${growthCard(i)}${dividendCard(i)}</div>
      <section class="panel"><div class="panelhead"><h2>创业板离三条均线多远</h2><span class="muted small">最近三年，高于 0 就是站上</span></div>
        <div class="legend">${NAMES.map((n, k) => `<span><i style="background:var(--${['accent', 'blue', 'violet'][k]})"></i>${n}</span>`).join('')}</div><div class="graph" id="gateChart"></div></section>
      <section class="panel"><div class="panelhead"><h2>510880 离 250 日均线多远</h2><span class="muted small">最近三年，圆点是信号变化</span></div>
        <div class="legend"><span><i style="background:var(--up)"></i>买入</span><span><i style="background:var(--down)"></i>卖出</span></div><div class="graph" id="devChart"></div></section>
      <section class="panel"><div class="panelhead"><h2>每次怎么定的仓</h2><span class="muted small">最近 24 次</span></div><div class="scroll"><table>
        <thead><tr><th>收盘日</th><th class="left">为什么算</th><th>按波动，成长分到</th><th>站上几条均线</th><th>组合波动</th><th>减仓后保留</th><th>成长目标</th><th>红利预算</th><th>结果</th></tr></thead><tbody>
        ${plans.map((m) => `<tr><td>${m.signal}</td><td class="left">${m.why.replace('，提前定仓', '').replace('月底定仓', '月底')}</td><td>${t.pct(m.base)}</td><td class="dots">${m.above.map((x) => `<i class="${x ? 'on' : ''}"></i>`).join('')}</td><td>${t.pct(m.vol)}</td><td>${t.pct(m.k, 0)}</td><td>${t.pct(m.growth)}</td><td>${t.pct(m.dividend)}</td><td>${m.exec ? m.exec.slice(5) + ' 调仓' : m.signal === t.live.asof && t.live.pending ? '等待执行' : '变动小，没调'}</td></tr>`).join('')}
        </tbody></table></div><p class="why">红利预算里，一半一直拿着，另一半看每天的信号。</p></section>`
    window.drawChart($('gateChart'), {
      dates, idx: i - from, fmt: (v) => t.pct(v), axis: (v) => t.pct(v, 0), refs: [{ value: 0, c: 'muted', name: '均线' }], pick: (j) => t.select(from + j),
      lines: NAMES.map((name, k) => ({ name, c: ['accent', 'blue', 'violet'][k], v: part.map((d) => d[t.GATE + k]) })),
    })
    const marks = []
    for (let j = 1; j < part.length; j++) {
      const [x, y] = [part[j - 1][t.STATE] > 0, part[j][t.STATE] > 0]
      if (x !== y) marks.push({ i: j, v: part[j][t.DEV], c: y ? 'up' : 'down', title: `${dates[j]} ${y ? '买入' : '卖出'}信号` })
    }
    window.drawChart($('devChart'), {
      dates, idx: i - from, fmt: (v) => t.pct(v), axis: (v) => t.pct(v, 0), marks, pick: (j) => t.select(from + j),
      refs: [{ value: 0.06, c: 'down', name: '卖出线 +6%' }, { value: -0.025, c: 'up', name: '买入线 −2.5%' }],
      lines: [{ name: '偏离', c: 'orange', v: part.map((d) => d[t.DEV]) }],
    })
  }

  let filter = 'all'
  let shown = 30
  function ledger() {
    const t = T()
    const kinds = { all: () => true, month: (x) => x.why.includes('月底定仓'), early: (x) => x.why.some((w) => w.includes('提前定仓')), red: (x) => x.why.some((w) => w.startsWith('红利')) }
    const rows = DATA.trades.filter(kinds[filter]).reverse()
    const cell = (x, y) => (Math.abs(x - y) < 0.0005 ? `<td class="to">${t.pct(y, 0)}</td>` : `<td><span class="to">${t.pct(x, 0)} →</span> <b>${t.pct(y, 0)}</b></td>`)
    const years = t.span(0, t.last)
    $('view-ledger').innerHTML = `<section class="panel"><div class="panelhead"><h2>一共 ${DATA.trades.length} 次，平均每年 ${(DATA.trades.length / years).toFixed(0)} 次</h2>
      <div class="seg" id="kinds"><button data-k="all">全部</button><button data-k="month">月底定仓</button><button data-k="early">提前定仓</button><button data-k="red">红利信号</button></div></div>
      <div class="scroll"><table><thead><tr><th>执行日</th><th class="left">原因</th><th>成长</th><th>红利</th><th>防守</th><th>买卖合计</th></tr></thead><tbody>
      ${rows.slice(0, shown).map((x) => `<tr><td>${x.exec}</td><td class="left">${x.why.join('；')}</td>${cell(t.growth(x.before), t.growth(x.after))}${cell(x.before[2], x.after[2])}${cell(t.guard(x.before), t.guard(x.after))}<td>${t.pct(x.turnover, 0)}</td></tr>`).join('')}
      </tbody></table></div>${rows.length > shown ? `<p class="why"><button class="btn" id="more">显示全部 ${rows.length} 次</button></p>` : ''}
      <p class="why">前一个交易日收盘出信号，执行日收盘成交。买卖合计是买入加卖出占总资产的比例，费用按它的 0.1% 扣。</p></section>`
    for (const b of $('kinds').children) {
      b.setAttribute('aria-pressed', b.dataset.k === filter)
      b.onclick = () => {
        filter = b.dataset.k
        shown = 30
        ledger()
      }
    }
    if ($('more'))
      $('more').onclick = () => {
        shown = Infinity
        ledger()
      }
  }

  function yearRows() {
    const t = T()
    const ends = []
    t.dates.forEach((d, j) => {
      if (j === t.last || t.dates[j + 1].slice(0, 4) !== d.slice(0, 4)) ends.push(j)
    })
    return ends.map((e, k) => ({ year: t.dates[e].slice(0, 4), v: t.lines.map((l) => t.days[e][l.k] / t.days[k ? ends[k - 1] : 0][l.k] - 1) }))
  }
  let heat = 'nav'
  function returns() {
    const t = T()
    const years = yearRows()
    const wins = (k) => years.filter((y) => y.v[0] > y.v[k]).length
    const top = Math.max(...years.flatMap((y) => y.v))
    const low = Math.min(...years.flatMap((y) => y.v))
    const [w, h, base] = [1160, 300, 12 + (top / (top - low)) * 236]
    const scale = 236 / (top - low)
    const step = w / years.length
    const bars = years
      .map((y, k) => {
        const x = k * step + step * 0.1
        const bw = step * 0.2
        const label = y.year + (y.year === t.dates[t.last].slice(0, 4) ? ' 至今' : '')
        return y.v.slice(0, 4).map((v, j) => `<rect x="${x + j * bw}" y="${v > 0 ? base - v * scale : base}" width="${bw - 2}" height="${Math.max(1, Math.abs(v) * scale)}" rx="2" fill="var(--${t.lines[j].c})"><title>${y.year} ${t.lines[j].name} ${t.pct(v, 1, true)}</title></rect>`).join('') +
          `<text x="${k * step + step / 2}" y="${h - 24}" text-anchor="middle">${label}</text><text x="${k * step + step / 2}" y="${h - 6}" text-anchor="middle" class="flag">${t.pct(y.v[0], 0, true)}</text>`
      })
      .join('')
    const spans = [
      ['全部', 0, t.last],
      ['2012 到 2016', 0, t.find('2016-12-30')],
      ['2017 到 2021 年 7 月', t.find('2016-12-30'), t.find('2021-08-02')],
      ['2021 年 8 月至今', t.find('2021-08-02'), t.last],
    ]
    if (t.last > t.launch) spans.push(['上线以来', t.launch, t.last])
    const rows = spans.flatMap(([name, x, y]) => t.lines.map((l, j) => ({ name: j ? '' : name, l, s: t.stats(l.k, x, y) })))
    const hold = [1, 3, 5].map((n) => {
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
        return { win: win / (t.last - size + 1), worst: worst ** (1 / n) - 1 }
      }
      return { n, by: [against(t.DIV), against(t.CSI)] }
    })
    $('view-returns').innerHTML = `<section class="panel"><div class="panelhead"><h2>${years.length} 个年份里，${wins(2)} 个跑赢红利，${wins(3)} 个跑赢沪深300</h2><div class="legend">${t.lines.slice(0, 4).map((l) => `<span><i style="background:var(--${l.c})"></i>${l.name}</span>`).join('')}</div></div>
        <div class="scroll"><div class="graph" style="height:300px;min-width:820px"><svg viewBox="0 0 ${w} ${h}" role="img" aria-label="每年收益">${bars}<path d="M0 ${base}H${w}" stroke="var(--muted)"/></svg></div></div>
        <p class="why">年份下面是趋势版当年的收益。</p></section>
      <div class="grid start"><section class="panel"><h2>分段成绩</h2><div class="scroll"><table><thead><tr><th>时间</th><th class="left">策略</th><th>累计</th><th>年化</th><th>最大回撤</th></tr></thead><tbody>
        ${rows.map((r) => `<tr><td>${r.name}</td><td class="left"><i class="key" style="background:var(--${r.l.c})"></i>${r.l.name}</td><td>${t.pct(r.s.gain, 1, true)}</td><td>${r.s.cagr === null ? '—' : t.pct(r.s.cagr, 1, true)}</td><td>${t.pct(r.s.dd)}</td></tr>`).join('')}</tbody></table></div></section>
      <section class="panel"><h2>拿多久才容易跑赢</h2><div class="scroll"><table><thead><tr><th>持有</th><th>跑赢红利</th><th>最差每年</th><th>跑赢沪深300</th><th>最差每年</th></tr></thead><tbody>
        ${hold.map((x) => `<tr><td>${x.n} 年</td>${x.by.map((r) => `<td><b>${t.pct(r.win, 0)}</b></td><td>${t.pct(r.worst, 1, true)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
        <p class="why">从历史上每一天买入算起，看拿满这么久以后有没有跑赢。“最差每年”是运气最差的那一次，平均每年落后多少。大部分是回测，不是真实成绩。</p></section></div>
      <section class="panel"><div class="panelhead"><h2>每月收益</h2><div class="seg" id="heats"><button data-h="nav">趋势版</button><button data-h="rel">比红利多</button><button data-h="csi">比沪深300多</button></div></div><div class="scroll"><table class="heat" id="heat"></table></div></section>`
    for (const b of $('heats').children) {
      b.setAttribute('aria-pressed', b.dataset.h === heat)
      b.onclick = () => {
        heat = b.dataset.h
        for (const x of $('heats').children) x.setAttribute('aria-pressed', x === b)
        heatmap(years)
      }
    }
    heatmap(years)
  }
  function heatmap(years) {
    const BASE = { rel: [T().DIV, 2], csi: [T().CSI, 3] }
    const t = T()
    const ends = {}
    t.dates.forEach((d, j) => (ends[d.slice(0, 7)] = j))
    const keys = Object.keys(ends)
    const value = {}
    keys.forEach((k, n) => {
      const [p, q] = [t.days[n ? ends[keys[n - 1]] : 0], t.days[ends[k]]]
      const own = q[t.NAV] / p[t.NAV] - 1
      value[k] = heat === 'nav' ? own : own - (q[BASE[heat][0]] / p[BASE[heat][0]] - 1)
    })
    const cell = (v) =>
      v === undefined ? '<td></td>' : `<td style="background:color-mix(in srgb, var(--${v > 0 ? 'up' : 'down'}) ${Math.min(62, 6 + Math.abs(v) * 520).toFixed(0)}%, var(--card))">${T().num(v, 1)}</td>`
    $('heat').innerHTML = `<thead><tr><th>年份</th>${Array.from({ length: 12 }, (_, m) => `<th>${m + 1}月</th>`).join('')}<th>全年</th></tr></thead><tbody>
      ${[...years].reverse().map((y) => `<tr><td>${y.year}</td>${Array.from({ length: 12 }, (_, m) => cell(value[`${y.year}-${String(m + 1).padStart(2, '0')}`])).join('')}${cell(heat === 'nav' ? y.v[0] : y.v[0] - y.v[BASE[heat][1]])}</tr>`).join('')}</tbody>`
  }

  function guide() {
    if ($('view-guide').innerHTML) return
    $('view-guide').innerHTML = `<section class="panel prose"><h2>红利是底仓，成长走强才上车，市场太颠就减仓</h2>
      <div class="flow"><div><span>第一步</span><h3>按波动分钱</h3><p class="muted">比较过去 120 个交易日，谁涨跌大谁少拿。成长通常分到三成左右。</p></div>
      <div><span>第二步</span><h3>成长过趋势关</h3><p class="muted">创业板站上 120、200、300 日均线里的几条，就拿三分之几。没拿的给红利。</p></div>
      <div><span>第三步</span><h3>太颠就减仓</h3><p class="muted">组合年化波动超过 18%，整体按比例减，减下来的去防守。</p></div></div>
      <p>这三步每月最后一个交易日收盘做一次，下一个交易日收盘成交。月中碰到下面两种情况，也提前算一次：</p>
      <table><thead><tr><th>提前算的情况</th><th class="left">管什么</th></tr></thead><tbody>
      <tr><td>急涨：创业板 5 天的涨幅，超过平时 5 天波动的 3 倍</td><td class="left">突然暴涨</td></tr><tr><td>刚站满三条线</td><td class="left">慢慢涨起来</td></tr></tbody></table>
      <p>急涨以后的 60 个交易日，成长都按站满三条线来拿，跌回起涨点就作废。控波动照旧。仓位变化不到 3 个百分点就不动。成长拿多少，都是创业板和科创50 各一半，不猜哪个更好。</p></section>
      <section class="panel prose"><h2>红利：一半不动，一半低买高卖</h2><p>低买高卖的那一半每天收盘看 510880：</p>
      <table><thead><tr><th>发生了什么</th><th class="left">做什么</th></tr></thead><tbody>
      <tr><td>跌到 250 日均线下 2.5%，或 RSI 低于 30</td><td class="left">买入</td></tr><tr><td>涨到 250 日均线上 6%</td><td class="left">卖出，钱去防守</td></tr>
      <tr><td>卖出后又涨了 10%</td><td class="left">认错，买回</td></tr><tr><td>认错买回后，从最高点回落 10%</td><td class="left">再卖出</td></tr></tbody></table>
      <p>防守部分，十年国债最多占总资产 20%，其余放货币基金。510880 只用来发信号，红利收益按中证红利算，要买就买跟踪中证红利的 ETF。</p></section>
      <section class="panel prose"><h2>能信多少</h2><ul>
      <li><b>别按历史年化来期待。</b>规则是在历史里反复比较后选的。把 17 个参数随机抖动 400 次，年化的中间水平是 15.5%，现在这组偏幸运。</li>
      <li><b>往后只按每年比红利多 1 到 2 个点来想，也可能没有。</b></li>
      <li><b>两条提前定仓的规则，是看过 2024 年 9 月的行情以后加的。</b>放到 16 组别的指数搭配上，12 组变好；换成 12 个 A 股行业，只有 5 个变好，平均不赚不亏。把它当保险看。</li>
      <li><b>换个环境不一定跑赢。</b>6 组没调过参数的数据里，只有 2 组跑赢红利，但 6 组的最大回撤都小四到五成。</li>
      <li><b>最难受的是红利一路暴涨。</b>2014 到 2015 年，它比红利落后过 23%。</li></ul></section>
      <section class="panel prose"><h2>数据口径</h2><ul>
      <li>${T().live.launch} 上线。之前是回测，之后每天用真实收盘往后算，图上用“上线”标出来。</li>
      <li>创业板、科创50、中证红利和沪深300 都用含分红的指数，国债和货币用 ETF。单边费用 0.1%，没算基金费、税和滑点。</li>
      <li>基准有两个，中证红利和沪深300全收益，都不扣费用。</li>
      <li>科创50 从 2020 年 7 月底加入，之前成长全是创业板。</li>
      <li>CR18 原版在 2021 年 8 月以前，是按同一套规则往前推的；之后接它自己的记录。</li>
      <li>“旧规则”是没有提前定仓的趋势版，留着看新规则有没有用。</li>
      <li>指数来自国证和中证，基金来自腾讯和新浪，每个工作日自动更新三次，对不上就停在上一次的数据。</li></ul></section>`
  }
  window.TrendViews = { growthCard, dividendCard, signals, ledger, returns, guide }
})()
