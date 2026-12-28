(() => {
  const root = document.getElementById('cr-live-signal'),
    el = n => root.querySelector('#sg-' + n);
  const all = CR18.dividend;
  const svg = root.querySelector('.sg-plot'),
    pick = el('window'),
    bar = el('idx'),
    jump = el('jump');
  const stock = 'var(--viz-series-2)',
    guard = 'var(--viz-series-3)',
    ink = 'var(--foreground)',
    muted = 'var(--muted-foreground)';
  const labels = ['防守仓', '上证红利'],
    col = [guard, stock];
  const f = (n, b) => Math.abs(n - b) < .005 ? Number(n.toFixed(5)).toString() : n.toFixed(2);
  const pct = n => (n > 0 ? '+' : '') + f(n, n > 0 ? 6 : -2.5) + '%';
  const short = t => Number(t.slice(5, 7)) + '/' + Number(t.slice(-2));
  const line = (x, y, u, v, c, opt = '') => '<line x1="' + x + '" y1="' + y + '" x2="' + u + '" y2="' + v + '" stroke="' + c + '" ' + opt + '/>';
  const txt = (x, y, s, k = '', a = 'start') => '<text x="' + x + '" y="' + y + '" text-anchor="' + a + '" class="' + k + '">' + s + '</text>';
  const rect = (x, y, w, h, c, a = 1) => '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" fill="' + c + '" opacity="' + a + '"/>';
  const circle = (x, y, c, r) => '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + c + '"/>';
  const mark = (x, y, k) => k ? circle(x, y, stock, 3.5) : rect(x - 3, y - 3, 6, 6, guard);
  let rows,
    start,
    N,
    index,
    last,
    X,
    Y,
    R,
    W = 0,
    L = 34,
    U;
  const selected = () => rows[index];
  function update(announce = false) {
    const [date, d, r, h, signal] = selected(),
      next = all[start + index + 1];
    const dest = next ? next[3] : signal === 1 ? 0 : signal > 1 ? 1 : h;
    const trades = dest !== h;
    const why = ['均未触发', 'D ≥ 6%', 'D < −2.5% 且 RSI < 30', 'D < −2.5%', 'RSI < 30'][signal];
    let order = trades ? '转入' + labels[dest] : '不切换';
    const nextDay = next ? short(next[0]) + ' 收盘' : '下个交易日';
    el('date').textContent = date;
    el('held').innerHTML = '<i class="sg-keybox" style="background:' + col[h] + ';border-radius:' + (h ? '50%' : '0') + '"></i>收盘状态 · ' + labels[h];
    el('signal').textContent = (trades ? '信号 · ' : '条件 · ') + why;
    el('order').textContent = nextDay + ' · ' + order;
    bar.value = String(index);
    bar.setAttribute('aria-valuetext', date + '，收盘状态 · ' + labels[h]);
    const read = date + '，偏离率 ' + pct(d) + '，RSI ' + f(r, 30) + '，收盘状态 · ' + labels[h] + '，' + why + '，' + nextDay + order;
    if (announce) el('read').textContent = read;
    if (!el('cursor')) return;
    el('d').textContent = pct(d);
    el('r').textContent = f(r, 30);
    const x = X(index),
      c = ink;
    el('cursor').innerHTML = line(x, 25, x, 112, c, 'opacity=".5" stroke-dasharray="3 2"') + line(x, 144, x, 204, c, 'opacity=".5" stroke-dasharray="3 2"') + circle(x, Y(d), c, 3.5) + circle(x, R(r), c, 3.5) + line(x, 207, x, 229, c, 'stroke-width="1.8"') + '<path d="M' + (x - 4) + ' 205 h8 l-4 6 Z" fill="' + c + '"/>';
  }
  function render() {
    W = Math.floor(svg.getBoundingClientRect().width);
    if (W < 180) return;
    U = W - 70;
    const step = (U - L) / N;
    X = i => L + (i + .5) * step;
    const hi = pick.value === '2021' ? 28 : pick.value === '2022' ? 18 : pick.value === '2024' ? 16 : 13,
      lo = pick.value === '2021' ? -15 : -9;
    Y = v => 112 - (v - lo) / (hi - lo) * 87;
    R = v => 203 - v * .59;
    const width = U - L;
    let a = txt(0, 15, '510880 · 250 日偏离率 D', 'sg-key') + '<text x="' + (W - 1) + '" y="15" id="sg-d" class="sg-key" text-anchor="end"></text>';
    a += txt(0, 135, 'RSI（14 日）', 'sg-key') + '<text x="' + (W - 1) + '" y="135" id="sg-r" class="sg-key" text-anchor="end"></text>';
    a += rect(L, 25, width, Y(6) - 25, guard, .10) + rect(L, Y(-2.5), width, 112 - Y(-2.5), stock, .12) + rect(L, R(30), width, 203 - R(30), stock, .12);
    const limit = (v, str, k) => line(L, v, U, v, col[k], 'stroke-dasharray="5 3" stroke-width="1.2"') + txt(U + 5, v + 4, str, 'sg-rule');
    a += limit(Y(6), '≥6% 卖出', 0) + limit(Y(-2.5), '&lt;−2.5% 买入', 1) + limit(R(30), '&lt;30 买入', 1);
    for (const t of [hi === 28 ? 25 : hi > 13 ? 15 : 10, 0, lo === -15 ? -12 : -7]) {
      a += line(L, Y(t), U, Y(t), muted, 'opacity="' + (t === 0 ? .34 : .13) + '"') + txt(L - 5, Y(t) + 4, t + '%', '', 'end');
    }
    for (const t of [100, 50, 0]) a += line(L, R(t), U, R(t), muted, 'opacity=".17"') + txt(L - 5, R(t) + 4, t, '', 'end');
    const path = (k, fn) => '<polyline fill="none" stroke="' + ink + '" opacity=".84" stroke-linejoin="round" stroke-width="' + (N > 500 ? 1.03 : 1.45) + '" points="' + rows.map((v, i) => X(i).toFixed(2) + ',' + fn(v[k]).toFixed(2)).join(' ') + '"/>';
    a += path(1, Y) + path(2, R);
    a += txt(0, 223, '状态', 'sg-rule');
    let i0 = 0;
    for (let i = 0; i < N; i++) {
      const [day, d, r, h, sig] = rows[i],
        next = rows[i + 1];
      if (next && h === next[3]) continue;
      const x = L + i0 * step,
        w = (i + 1 - i0) * step;
      a += rect(x, 211, w, 15, col[h]);
      if (w > 41) a += txt(x + w / 2, 223, h ? '红利' : '防守', 'sg-hold', 'middle');
      if (next) {
        a += '<g><title>' + day + ' · D ' + pct(d) + '，RSI ' + f(r, 30) + '，' + short(next[0]) + ' 收盘转入' + labels[next[3]] + '</title>';
        if (sig !== 4) a += mark(X(i), Y(d), next[3]);
        if (sig === 2 || sig === 4) a += mark(X(i), R(r), next[3]);
        a += '</g>';
      }
      i0 = i + 1;
    }
    a += mark(U + 10, 212, 1) + txt(U + 18, 216, '上证红利', 'sg-rule') + mark(U + 10, 230, 0) + txt(U + 18, 234, '防守仓', 'sg-rule');
    const single = N < 300,
      nt = Math.max(2, Math.min(W > 500 ? 7 : 4, Math.floor(width / (single ? 44 : 60))));
    for (let i = 0; i < nt; i++) {
      const k = Math.round((N - 1) * i / (nt - 1)),
        date = rows[k][0];
      a += txt(X(k), 244, single ? short(date) : date.slice(0, 7), '', 'middle');
    }
    a += '<g id="sg-cursor" pointer-events="none"></g>';
    svg.innerHTML = a;
    svg.setAttribute('aria-label', rows[0][0] + '至' + rows[N - 1][0] + '，510880 偏离率、RSI 和收盘后择时状态。圆点为买入红利信号，方块为转入防守仓信号。');
    update();
  }
  function select(date) {
    start = all.findIndex(r => r[0] >= pick.value + '-01-01');
    rows = all.slice(start).filter(v => pick.value !== '2024' || v[0].slice(0, 4) === '2024');
    N = rows.length;
    const held = rows.reduce((s, row) => s + row[3], 0);
    const flips = rows.filter((r, i) => i > 0 && r[3] !== rows[i - 1][3]).length;
    el('totals').innerHTML = [
      ['红利持仓', held, '日'], ['防守持仓', N - held, '日'], ['区间切换', flips, '次']
    ].map(([name, value, unit]) =>
      '<div><span>' + name + '</span><strong>' + value + '<small> ' + unit +
      '</small></strong></div>').join('');
    bar.max = String(N - 1);
    index = rows.findIndex(v => v[0] === date);
    if (index < 0) index = N - 1;
    last = rows.findLastIndex((row, i) => i + 1 < N && row[3] !== rows[i + 1][3]);
    jump.disabled = last < 0;
    render();
    update(true);
  }
  pick.addEventListener('change', () => {
    select();
  });
  jump.addEventListener('click', () => {
    if (last >= 0) {
      index = last;
      update(true);
    }
  });
  bar.addEventListener('input', () => {
    index = Number(bar.value);
    update();
  });
  bar.addEventListener('change', () => {
    update(true);
  });
  function locate(e, done) {
    const x = e.clientX - svg.getBoundingClientRect().left;
    if (x < L - 4 || x > U + 4) return;
    index = Math.min(N - 1, Math.max(0, Math.floor((x - L) / (U - L) * N)));
    update(done);
  }
  svg.addEventListener('pointermove', e => {
    if (e.pointerType === 'mouse' || e.buttons) locate(e, false);
  });
  svg.addEventListener('click', e => locate(e, true));
  select();
  new ResizeObserver(() => {
    if (W !== Math.floor(svg.getBoundingClientRect().width)) requestAnimationFrame(render);
  }).observe(svg);
})();
