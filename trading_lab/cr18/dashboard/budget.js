(() => {
  const data = CR18.budget;
  const root = document.getElementById('cr-live-ratio'),
    el = k => root.querySelector('#rr-' + k);
  const svg = el('chart'),
    slider = el('day'),
    buttons = Array.from(root.querySelectorAll('button'));
  const N = data.days.length,
    M = data.m,
    dt = data.days.map(d => d[0]),
    R = data.days.map(d => d[1] / 1e8);
  const C = [1, 2, 3, 4, 5, 6].map(v => 'var(--viz-series-' + v + ')'),
    fg = 'var(--foreground)';
  const key = j => '<i class="rr-line" style="border-color:' + C[j] + ';border-top-style:' + ['solid', 'dashed', 'dotted', 'solid', 'solid', 'dashed'][j] + '"></i>';
  const fmt = v => (v + '').replace(/(....)(..)(..)/, '$1-$2-$3'),
    pct = v => (100 * v).toFixed(2) + '%',
    pp = v => (v > 0 ? '+' : '') + (v * 100).toFixed(2) + ' 个百分点';
  const label = (x, y, t, a = 'start', k = '') => '<text x="' + x + '" y="' + y + '" text-anchor="' + a + '" class="' + k + '">' + t + '</text>';
  const line = (x, y, u, v, c = 'var(--border)', attr = '') => '<line x1="' + x + '" y1="' + y + '" x2="' + u + '" y2="' + v + '" stroke="' + c + '" ' + attr + '/>';
  const dot = (x, y, c, r = 3.2) => '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + c + '"/>';
  let w = 0,
    L = 42,
    U,
    X,
    panels,
    idx = N - 1;
  const last = M.map(a => a[1]),
    active = dt.map((_, i) => last.findLastIndex(v => v <= i));
  slider.max = N - 1;
  function paint() {
    w = svg.clientWidth;
    if (w < 100) return;
    U = w - 9;
    X = i => L + (U - L) * i / (N - 1);
    const end = w > 490 ? 208 : 174;
    panels = [['价格比值', 27, end, .2, .9, [.2, .35, .5, .7, .9]], ['200 日均线宽度', end + 45, end + 129, 0, 1, [0, .5, 1]], ['成长仓目标 · 控波后', end + 179, end + 284, 0, 1, [0, .5, 1]]].map(([name, top, bottom, lo, hi, tick]) => ({
      name,
      top,
      bottom,
      map: v => bottom - (v - lo) / (hi - lo) * (bottom - top),
      tick
    }));
    const B = panels[2].bottom;
    svg.setAttribute('height', B + 26);
    const mark = [];
    let prev = -100;
    for (let i = 0; i < N; i++) {
      let yr = Math.floor(dt[i] / 10000);
      if (i && yr === Math.floor(dt[i - 1] / 10000)) continue;
      if (X(i) > prev + 47 && X(i) < w - 17) {
        mark.push(i);
        prev = X(i);
      }
    }
    let h = mark.map(i => label(X(i), B + 19, Math.floor(dt[i] / 10000), 'middle')).join('');
    const xy = (x, y) => x.toFixed(2) + ' ' + y.toFixed(2);
    const path = (d, c, b = 1.6, ds = '') => '<path d="' + d + '" fill="none" stroke="' + c + '" stroke-width="' + b + '" stroke-dasharray="' + ds + '" stroke-linejoin="round"/>';
    for (let j = 0; j < 3; j++) {
      const {
        name,
        top,
        bottom,
        map,
        tick
      } = panels[j];
      h += label(0, top - 12, name, 'start', 'rr-main');
      if (j === 0) {
        for (const [a, b, c] of [[.2, .35, C[0]], [.7, .9, C[1]]]) h += '<rect x="' + L + '" y="' + map(b) + '" width="' + (U - L) + '" height="' + (map(a) - map(b)) + '" fill="' + c + '" opacity=".11"/>';
      } else if (j === 1) {
        const y = top - 16;
        h += line(U - 124, y, U - 111, y, C[4], 'stroke-width="2"') + label(U - 106, y + 4, '创业板') + line(U - 61, y, U - 48, y, C[5], 'stroke-width="2" stroke-dasharray="4 2"') + label(U, y + 4, '中证红利', 'end');
      } else {
        for (const [i, m] of M.entries()) {
          if (R[m[0]] >= .35) continue;
          const x1 = X(m[1]),
            x2 = X(M[i + 1]?.[1] ?? N - 1);
          h += '<rect x="' + x1 + '" y="' + top + '" width="' + (x2 - x1) + '" height="' + (bottom - top) + '" fill="' + C[1] + '" opacity=".16"/>';
        }
      }
      for (const i of mark) h += line(X(i), top, X(i), bottom, 'var(--border)', 'opacity=".7"');
      for (const v of tick) {
        const ref = j === 0 && (v === .35 || v === .7);
        h += line(L, map(v), U, map(v), ref ? v === .35 ? C[0] : C[1] : 'var(--border)', ref ? 'stroke-dasharray="4 4"' : '');
        h += label(L - 6, map(v) + 4, j ? Math.round(v * 100) + '%' : v.toFixed(2), 'end');
      }
      if (j === 0) {
        h += path(R.map((v, i) => (i ? 'L' : 'M') + xy(X(i), map(v))).join(''), fg, w < 500 ? 1.05 : 1.35);
        for (const [v, isHi] of [[Math.min(...R), false], [Math.max(...R), true]]) {
          const j = R.indexOf(v),
            x = X(j),
            y = map(v),
            u = x + (isHi ? -16 : 16),
            z = isHi ? y + 2 : map(.232);
          h += dot(x, y, isHi ? C[1] : C[0]) + line(x, y, u, z, 'var(--muted-foreground)') + label(u + (isHi ? -4 : 4), z + 3, (w > 420 ? fmt(dt[j]).slice(0, 7) + ' · ' : '') + v.toFixed(3), isHi ? 'end' : 'start');
        }
      } else if (j === 1) {
        for (const z of [3, 2]) h += path(M.map((a, i) => (i ? 'L' : 'M') + xy(X(a[0]), map(a[z]))).join(''), C[z + 2], 1.45, z === 2 ? '' : '4 2');
      } else {
        {
          let t = M.map((m, i) => i ? 'H' + X(m[1]).toFixed(2) + 'V' + map(m[7][3]).toFixed(2) : 'M' + xy(X(m[1]), map(m[7][3]))).join('') + 'H' + U;
          h += path(t, C[0], 1.95);
        }
      }
    }
    svg.innerHTML = h + '<g id="rr-over" pointer-events="none"></g>';
    show(idx);
  }
  function show(i) {
    idx = Math.min(Math.max(0, i), N - 1);
    slider.value = idx;
    const day = fmt(dt[idx]),
      r = R[idx],
      m = M[active[idx]],
      x = X(idx);
    const val = 'R = ' + r.toFixed(4);
    el('label').textContent = day + ' 收盘';
    el('val').textContent = val;
    slider.setAttribute('aria-valuetext', day + ' ' + val);
    buttons.forEach(bt => bt.setAttribute('aria-pressed', +bt.value === dt[idx] ? 'true' : 'false'));
    let h = panels.map(p => line(x, p.top, x, p.bottom, fg, 'opacity=".48"')).join('') + dot(x, panels[0].map(r), C[0], 3.8);
    h += label(U, 15, val, 'end', 'rr-main');
    if (!m) {
      el('over').innerHTML = h;
      el('info').textContent = '2012 年 1 月起展示模拟目标。';
      return;
    }
    const [sig, exec, cy, hl, gap, inv, adj] = m;
    const p = panels[1],
      x0 = X(sig);
    h += dot(x0, p.map(cy), C[4]) + dot(x0, p.map(hl), C[5]);
    h += dot(x, panels[2].map(m[7][3]), C[0]);
    h += label(U, panels[2].top - 12, '目标 ' + pct(m[7][3]), 'end', 'rr-main');
    el('over').innerHTML = h;
    const cols = ['控波前', '配置系数', '成长仓', '红利预算'];
    const stat = '<div class="rr-split"><strong>' + fmt(dt[sig]) + ' → ' + fmt(dt[exec]) + (dt[exec] < 20210802 ? ' 试算' : ' 生效') + '</strong><span class="text-small">信号日 R ' + R[sig].toFixed(4) + '</span></div>';
    const details = '<div class="rr-part text-small"><span>' + key(4) + '创业板宽度 ' + pct(cy) + '</span><span>' + key(5) + '红利宽度 ' + pct(hl) + '</span><span>近三个月平均差 ' + (gap == null ? '不足三个月' : pp(gap)) + '</span></div>';
    const row = '<tr>' + [0, 2, 3, 4].map((j, k) => '<td' + (k ? ' class="text-end"' : '') + '>' + (j === 3 ? '<strong>' + pct(m[7][j]) + '</strong>' : pct(m[7][j])) + '</td>').join('') + '</tr>';
    const table = '<table class="table table-sm text-small"><thead><tr>' + cols.map((t, j) => '<th' + (j ? ' class="text-end"' : '') + '>' + t + '</th>').join('') + '</tr></thead><tbody>' + row + '</tbody></table>';
    el('info').innerHTML = stat + details + table + '<div class="rr-part text-small"><span>测算波动率 ' + pct(m[7][1]) + '</span><span>控波现金 ' + pct(m[7][5]) + '</span><span>' + (R[sig] < .35 ? '低位起点 60%' : '逆波动起点 ' + pct(inv)) + '</span></div>';
  }
  function point(e) {
    show(Math.round((e.clientX - svg.getBoundingClientRect().left - L) / (U - L) * (N - 1)));
  }
  svg.addEventListener('pointermove', e => {
    if (e.pointerType === 'mouse') point(e);
  });
  svg.addEventListener('click', point);
  slider.addEventListener('input', () => show(+slider.value));
  buttons.forEach(bt => bt.addEventListener('click', () => {
    show(dt.indexOf(+bt.value));
    el('brief').textContent = el('label').textContent + ' ' + el('val').textContent + ' ' + el('info').textContent;
  }));
  paint();
  new ResizeObserver(() => {
    if (svg.clientWidth !== w) requestAnimationFrame(paint);
  }).observe(root);
})();
