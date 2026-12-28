/* UI controls and the as-of-date summary. Every chart reads the same local snapshot. */
(() => {
  const { account, positions, dividend, growth, budget } = CR18;
  const el = id => document.getElementById(id);
  const page = document.documentElement;
  const theme = el('theme');
  const preference = window.matchMedia('(prefers-color-scheme: dark)');
  function setTheme(dark) {
    page.dataset.theme = dark ? 'dark' : 'light';
    theme.setAttribute('aria-label', dark ? '切换至浅色模式' : '切换至深色模式');
  }
  setTheme(preference.matches);
  preference.addEventListener('change', e => setTheme(e.matches));
  theme.addEventListener('click', () => setTheme(page.dataset.theme !== 'dark'));

  // Synchronized, read-only snapshot. Chart cursors do not change this block.
  const cutoff = account.at(-1)[0];
  document.querySelectorAll('[data-cutoff]').forEach(time => {
    time.dateTime = cutoff;
    time.textContent = cutoff;
  });
  const pct = x => (100 * x).toFixed(2) + '%';
  const sum = a => a.reduce((s, v) => s + v, 0);
  const normalize = row => {
    const v = row.slice(1, 8);
    const total = sum(v);
    return v.map(x => x / total);
  };
  const weights = normalize(positions.v3.at(-1));
  const sectors = [
    ['成长仓', weights[0] + weights[1], 1],
    ['上证红利', weights[2], 2],
    ['现金等价物', sum(weights.slice(3)), 3]
  ];
  let cursor = 0;
  for (const [label, share, color] of sectors) {
    const tone = 'var(--viz-series-' + color + ')';
    if (share > 0) {
      const slice = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      const attrs = { cx: 82, cy: 82, r: 68, pathLength: 100, fill: 'none',
        'stroke-width': 19, stroke: tone, 'stroke-dasharray': (100 * share) + ' 100',
        'stroke-dashoffset': -cursor, transform: 'rotate(-90 82 82)' };
      for (const [key, val] of Object.entries(attrs)) slice.setAttribute(key, val);
      el('ring').appendChild(slice);
      cursor += 100 * share;
    }
    el('breakdown').insertAdjacentHTML('beforeend',
      '<div><dt><i style="background:' + tone + '"></i>' + label +
      '</dt><dd>' + pct(share) + '</dd></div>');
  }
  el('equity').textContent = pct(sum(weights.slice(0, 3)));
  const [,exec,,,cy,target] = growth.at(-1);
  el('drift').textContent = +exec.slice(5, 7) + ' 月 ' + +exec.slice(-2) +
    ' 日，成长仓配置' + (cy ? '创业板指' : '科创50') + '，目标权重 ' + target.toFixed(2) +
    '%。截至快照日，收盘占比为 ' + pct(sectors[0][1]) + '，红利预算' +
    (dividend.at(-1)[3] ? '持有上证红利 ETF。' : '处于防守状态。');

  el('rr-latest').value = budget.days.at(-1)[0];
  const n = growth.length;
  el('cr18-q-time').max = n;
  const cyCount = growth.filter(row => row[4] === 1).length;
  el('rotation-counts').innerHTML = [
    ['创业板指', cyCount, '期'],
    ['科创50', n - cyCount, '期'],
    ['换边', positions.switches.length, '次']
  ].map(([title, num, unit]) =>
    '<div><span>' + title + '</span><strong>' + num + '<small> ' + unit + '</small></strong></div>'
  ).join('');
  for (const i of [n - 2, n - 1]) {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.pick = i + 1;
    button.textContent = +growth[i][1].slice(5, 7) + ' 月调仓';
    el('q-jump').appendChild(button);
  }

  // Export the full account period regardless of the selected display window.
  el('download').addEventListener('click', () => {
    const rows = [['交易日', '组合净值', '沪深300全收益归一净值', '组合回撤', '基准回撤',
      '创业板指', '科创50', '上证红利', '国债ETF', '银华日利', '短融ETF', '控波现金',
      '510880相对250日线偏离率', 'RSI14', '收盘红利状态', '当日月调仓']];
    const executions = new Set(positions.months);
    let accountPeak = 1, indexPeak = 1;
    const share = x => (100 * x).toFixed(6) + '%';
    account.forEach(([day, value, benchmark], i) => {
      accountPeak = Math.max(value, accountPeak);
      indexPeak = Math.max(benchmark, indexPeak);
      const [ignored, deviation, rsi, state] = dividend[i];
      const row = positions.v3[i];
      rows.push([day, value, benchmark, share(value/accountPeak - 1),
        share(benchmark/indexPeak - 1), ...normalize(row).map(share), deviation + '%', rsi,
        state ? '上证红利' : '防守仓', executions.has(row[0]) ? '是' : '否']);
    });
    const csv = '\uFEFF' + rows.map(r => r.join(',')).join('\r\n');
    const blob = new Blob([csv], {type: 'text/csv;charset=utf-8;'});
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'CR18-V3-' + cutoff + '.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 2000);
  });
})();
