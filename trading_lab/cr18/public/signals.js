;(() => {
  const $ = (id) => document.getElementById(id),
    { draw } = window.CRCharts
  const { days, months, context, preview } = DATA
  const iso = (n) => String(n).replace(/(\d{4})(\d{2})(\d{2})/, '$1-$2-$3')
  const pts = (v) => (v > 0 ? '+' : '') + (v * 100).toFixed(2) + ' 个百分点'
  const stats = (items) =>
    '<div class="sgnum">' +
    items.map(([k, v]) => `<div><small>${k}</small><strong>${v}</strong></div>`).join('') +
    '</div>'
  const facts = (items) =>
    '<dl class="facts">' + items.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('') + '</dl>'
  const seg = (key, items, mode) =>
    `<div class="seg">${items.map((name, j) => `<button data-set="${key}" data-at="${j}" aria-pressed="${mode === j}">${name}</button>`).join('')}</div>`
  const state = { osc: 0, duration: 0, bg: 0, rank: 0 }
  function step(index, label) {
    return `<button class="btn" data-jump="${index ?? ''}" ${index == null ? 'disabled' : ''}>${label}</button>`
  }
  window.renderSignals = (i) => {
    const { pct, dec, plan, idxOf, action, nextState, legend, select } = window.CR
    const d = days[i],
      m = plan(d),
      j = months.indexOf(m),
      g = d[3] + d[4]
    const pending = window.CR.pendingFor(d),
      test = preview?.date === d[0] ? preview : null
    const trail = days.slice(0, i + 1),
      dates = trail.map((d) => d[0])
    const flips = days.map((r, k) => (nextState(r) !== r[12] ? k : -1)).filter((k) => k >= 0)
    const applied = trail.findLastIndex((r, k) => k > 0 && r[12] !== days[k - 1][12])
    const change = d[12] !== nextState(d)
    const now = d[12] ? '上证红利' : '防守组合'
    const status = change
      ? `${days[i + 1]?.[0] || DATA.live?.next || '下一交易日'} 收盘切换至${nextState(d) ? '上证红利' : '防守组合'}。`
      : d[12]
        ? '偏离率还没达到退出线。持有期间，RSI 不触发退出。'
        : d[10] >= 0.06
          ? '当前已在防守，超过退出线不会重复卖出。买入条件尚未满足。'
          : '买入条件均未满足，继续持有防守组合。'
    const rule =
      m.r < 0.35
        ? 'R 低于 0.35，直接取 60%，跳过逆波动和宽度修正。'
        : `R ${m.r > 0.7 ? '高于 0.70，先减 20 个百分点' : '在 0.35 到 0.70 之间，不调整起点'}。再按三月平均宽度差的一半调整，幅度最多 15 个百分点。`
    const rank = state.rank,
      obs = state.osc,
      all = state.duration
    const first = all ? 0 : Math.max(0, i - 241),
      rsi = obs === 1
    const old = months.slice(0, j + 1)
    const nums = (v) => pct(v, false, 1)
    $('signals').innerHTML = `
    <div class="datebar"><span class="caption"><strong>${d[0]} 收盘</strong>信号日与执行日分开记录</span>
      <div class="seg">${step(j ? idxOf(months[j - 1].exec) : null, '‹ 上次月调')}${step(months[j + 1] ? idxOf(months[j + 1].exec) : null, '下次月调 ›')}</div></div>
    <div class="signal-grid" style="margin-top:0">
      <section class="panel"><div class="panelhead"><h2>成长仓 · 已执行</h2><span class="pill">${m.side}</span></div>
      ${stats([
        ['月度目标', pct(m.growth)],
        ['收盘仓位', pct(g)],
        ['偏差（百分点）', pts(g - m.growth).split(' ')[0]],
      ])}
      <div class="trace">${m.signal} 发出信号，${m.exec} 收盘执行。</div>
      <div class="call">${
        pending
          ? `本日为月末信号日。新目标 ${pct(pending.growth)}，选${pending.side}，于 ${pending.exec} 收盘生效。`
          : test
            ? `当日试算 <b>${pct(test.growth)}</b>，未生效。创业板宽度 ${pct(test.cy)}，红利 ${pct(test.div)}，修正 ${pts(test.adj)}。`
            : '本日没有新月末指令。仓位随持有资产的相对涨跌变动。'
      }</div></section>
      <section class="panel"><div class="panelhead"><h2>红利仓 · ${now}</h2><span class="pill">${action(d)}</span></div>
      ${stats([
        ['红利仓位', pct(d[5])],
        ['偏离 MA250', pct(d[10], true)],
        ['RSI 14', d[11].toFixed(2)],
      ])}
      <div class="trace">${applied > 0 ? '最近切换于 ' + days[applied - 1][0] + ' 触发，' + days[applied][0] + ' 收盘执行。' : '从建仓起尚未切换。'}</div>
      <div class="call">${status}</div></section>
    </div>
    <div class="signalBody"><section class="panel">
      <div class="panelhead"><h2>510880 · 每日信号</h2>${seg('osc', ['偏离率', 'RSI 14', '持仓'], obs)}</div>
      <div class="legend" id="oscLegend"></div><div id="oscChart" class="graph"></div>
      <div class="panelhead" style="margin-top:13px">${seg('duration', ['近 242 日', '全部历史'], all)}<span class="meta">点选曲线切换复盘日</span></div>
    </section>
    <section class="panel"><div class="panelhead"><h2>何时切换</h2><button class="link" data-open="ledger">调仓明细 ↗</button></div>
      <p class="sgtext">${d[12] ? '持有上证红利时，只检查偏离率是否达到 6%。' : '防守期间满足下列任一条件，次交易日收盘转入上证红利。'}</p>
      ${facts(
        d[12]
          ? [
              ['退出条件', '偏离率 ≥ 6%'],
              ['距离退出线', pts(0.06 - d[10])],
              ['是否触发', change ? '是' : '否'],
            ]
          : [
              ['偏离率 < −2.5%', d[10] < -0.025 ? '已触发' : '未触发'],
              ['RSI 14 < 30', d[11] < 30 ? '已触发' : '未触发'],
              ['下个收盘目标', nextState(d) ? '上证红利' : '防守组合'],
            ],
      )}
      <p class="trace">偏离率按前复权收盘价相对 250 日均线计算。切换只使用红利与防守部分，遇月调时合并执行。</p>
      <div class="panelhead" style="margin-top:15px">${step(
        flips.findLast((k) => k < i),
        '‹ 上次触发',
      )}${step(
        flips.find((k) => k > i),
        '下次触发 ›',
      )}</div>
    </section></div>
    <div class="signalBody"><section class="panel">
      <div class="panelhead"><h2>成长轮动 · 月末观察</h2>${seg('rank', ['Q 比值', '分位', '成长目标'], rank)}</div>
      <div class="legend" id="qLegend"></div><div class="graph" id="qChart"></div>
      <p class="trace">按月末信号日排列，点选跳到对应执行日。Q = 创业板指全收益 ÷ 科创 50 全收益。121 日分位低于 50% 选创业板指，高于 50% 选科创 50，相等时平分。</p>
      ${facts([
        ['生效信号 · ' + m.signal, dec(m.q) + ' / 分位 ' + nums(m.p)],
        ['本日观察 · ' + d[0], dec(d[14]) + ' / 分位 ' + nums(d[15])],
      ])}
    </section>
    <section class="panel">
      <div class="panelhead"><h2>月度预算拆解</h2><span class="meta">${m.signal}</span></div>
      ${facts([
        ['价格比值 R', dec(m.r)],
        ['逆波动起点', m.r < 0.35 ? '跳过' : pct(m.base)],
        ['创业板 / 红利宽度', nums(m.cy) + ' / ' + nums(m.div)],
        ['三月平均宽度差', pts(m.gap)],
        ['宽度修正', m.r < 0.35 ? '跳过' : pts(m.adj)],
        ['控波前成长', pct(m.g)],
        ['60 日年化波动', pct(m.vol)],
        ['配置系数', dec(m.k)],
      ])}
      <p class="trace">${rule}年化波动超过 18% 时同比降低两项预算。</p>
      <div class="call">成长 <b>${pct(m.growth)}</b>　红利 <b>${pct(m.budget)}</b>　控波现金 <b>${pct(m.cash)}</b></div>
    </section></div>
    <section class="panel" style="margin-top:16px">
      <div class="panelhead"><h2>长期背景 · ${iso(context.days[0][0]).slice(0, 4)} 年起</h2>${seg('bg', ['R 比值', '月末宽度', '控波系数'], state.bg)}</div>
      <div id="longLegend" class="legend"></div><div class="graph" id="longChart"></div>
      <div id="longRead" class="call"></div><p class="trace">点选曲线可查看当时的观察值。R = 创业板指价格指数 ÷ 中证红利价格指数。宽度取有效成分股中收盘高于 200 日均线的比例。早于 ${days[0][0]} 的数据仅供理解预算规则，不计入组合业绩。</p>
    </section>`
    const line = (name, c, v, dash = false) => ({ name, c, v, dash })
    const badge = (c, t) => `<span>${window.CR.key(c)}${t}</span>`
    const oscLines =
      obs === 2
        ? [
            line(
              '上证红利',
              'orange',
              trail.slice(first).map((v) => v[5]),
            ),
            line(
              '防守',
              'blue',
              trail.slice(first).map((v) => v[6] + v[7] + v[8]),
            ),
          ]
        : [
            line(
              rsi ? 'RSI 14' : '偏离率',
              'accent',
              trail.slice(first).map((v) => v[rsi ? 11 : 10]),
            ),
          ]
    const oscFmt = rsi ? (v) => v.toFixed(2) : (v) => pct(v)
    $('oscLegend').innerHTML =
      legend(oscLines, i - first, oscFmt) +
      (obs === 2
        ? ''
        : rsi
          ? badge('orange', '买入线 30')
          : badge('orange', '买入线 −2.5%') + badge('blue', '退出线 6%'))
    draw($('oscChart'), {
      dates: dates.slice(first),
      lines: oscLines,
      idx: i - first,
      fmt: oscFmt,
      axis: rsi ? (v) => v.toFixed(0) : nums,
      refs:
        obs === 2
          ? []
          : rsi
            ? [{ value: 30, c: 'orange' }]
            : [
                { value: -0.025, c: 'orange' },
                { value: 0.06, c: 'blue' },
              ],
      pick: (k) => select(k + first),
    })
    const qLines = rank
      ? [
          line(
            rank === 1 ? '121 日分位' : '成长目标',
            'accent',
            old.map((t) => (rank === 1 ? t.p : t.growth)),
          ),
        ]
      : [
          line(
            '月末 Q',
            'accent',
            old.map((t) => t.q),
          ),
          line(
            '121 日中位数',
            'blue',
            old.map((t) => t.median),
            true,
          ),
        ]
    $('qLegend').innerHTML =
      legend(qLines, j, rank ? nums : dec) + (rank === 1 ? badge('orange', '选择线 50%') : '')
    draw($('qChart'), {
      dates: old.map((t) => t.signal),
      lines: qLines,
      idx: j,
      fmt: rank ? nums : dec,
      axis: rank ? nums : (v) => v.toFixed(2),
      refs: rank === 1 ? [{ value: 0.5, c: 'orange' }] : [],
      extent: rank ? [0, 1] : [],
      pick: (k) => select(idxOf(old[k].exec)),
    })
    const bg = state.bg
    const rows = bg
      ? context.m.filter((m) => iso(context.days[m[0]][0]) <= d[0])
      : context.days.filter((x) => iso(x[0]) <= d[0])
    const longDates = rows.map((r) => iso(bg ? context.days[r[0]][0] : r[0]))
    const lines =
      bg === 0
        ? [
            line(
              'R 比值',
              'accent',
              rows.map((x) => x[1] / 1e8),
            ),
          ]
        : bg === 1
          ? [
              line(
                '创业板',
                'accent',
                rows.map((t) => t[2]),
              ),
              line(
                '中证红利',
                'blue',
                rows.map((t) => t[3]),
              ),
            ]
          : [
              line(
                '配置系数',
                'accent',
                rows.map((t) => t[7][2]),
              ),
            ]
    function read(k) {
      $('longChart').selectIndex?.(k)
      $('longLegend').innerHTML =
        legend(lines, k, bg ? nums : dec) + (bg ? '' : badge('blue', '0.35') + badge('orange', '0.70'))
      const v = lines[0].v[k]
      $('longRead').textContent =
        longDates[k] +
        '　' +
        (bg === 0
          ? v < 0.35
            ? '若处于月末，控波前成长预算直接取 60%。'
            : v > 0.7
              ? '若处于月末，逆波动起点下调 20 个百分点。'
              : '若处于月末，按逆波动起点和宽度修正计算。'
          : bg === 1
            ? '当月宽度差 ' + pts(v - lines[1].v[k]) + '。'
            : '60 日组合年化波动 ' + pct(rows[k][7][1]) + '，控波现金 ' + pct(rows[k][7][5]) + '。')
    }
    draw($('longChart'), {
      dates: longDates,
      lines,
      idx: rows.length - 1,
      fmt: bg ? nums : dec,
      axis: bg ? nums : (v) => v.toFixed(2),
      refs: bg
        ? []
        : [
            { value: 0.35, c: 'blue' },
            { value: 0.7, c: 'orange' },
          ],
      pick: read,
    })
    read(rows.length - 1)
    $('signals').onclick = (e) => {
      const a = e.target.dataset
      if (a.jump) select(Number(a.jump))
      if (a.set) {
        state[a.set] = Number(a.at)
        window.renderSignals(i)
      }
    }
  }
})()
