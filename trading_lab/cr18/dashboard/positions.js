(() => {
  const raw = CR18.positions;
  const root = document.getElementById('cr-live-allocation'),
    get = k => root.querySelector('#cv-' + k),
    svg = get('plot'),
    split = get('split'),
    grow = get('grow'),
    horizon = get('horizon'),
    slide = get('slide');
  const C = [1, 5, 2, 3, 4, 6].map(z => 'var(--viz-series-' + z + ')').concat('color-mix(in srgb,var(--muted-foreground) 58%,var(--background))');
  const colors = ['创业板指', '科创50', '上证红利', '国债 ETF', '银华日利', '短融 ETF', '控波现金'],
    codes = ['159915', '588000', '510880', '511260', '511880', '511360', '未投资'];
  const square = c => '<i class="cv-sq" style="background:' + c + '"></i>';
  const shade = () => split.checked ? 'linear-gradient(90deg,' + C[3] + ' 0% 30%,' + C[4] + ' 30% 60%,' + C[5] + ' 60% 85%,' + C[6] + ' 85% 100%)' : C[3];
  const tint = () => grow.checked ? 'linear-gradient(90deg,' + C[0] + ' 0% 50%,' + C[1] + ' 50% 100%)' : C[0];
  const pct = x => (100 * x).toFixed(2) + '%',
    fmt = x => (x + '').replace(/(....)(..)(..)/, '$1-$2-$3');
  const total = a => a.reduce((s, b) => s + b, 0);
  const line = (x, y, u, v, c = 'var(--border)', q = '') => '<line x1="' + x + '" y1="' + y + '" x2="' + u + '" y2="' + v + '" stroke="' + c + '" ' + q + '/>';
  const text = (x, y, v, a = 'middle') => '<text x="' + x + '" y="' + y + '" text-anchor="' + a + '">' + v + '</text>';
  const flip = new Set(raw.switches),
    exe = new Set(raw.months);
  function settings() {
    const a = raw.v3,
      old = horizon.value;
    const years = [...new Set(a.map(e => Math.floor(e[0] / 10000)))];
    horizon.replaceChildren();
    horizon.add(new Option('每月最后可用收盘日', 'month'));
    {
      horizon.add(new Option('月度调仓日 · ' + exe.size + ' 期', 'exec'));
      horizon.add(new Option('成长仓换边日 · ' + flip.size + ' 次', 'flip'));
    }
    horizon.add(new Option('全期 · 每个交易日', 'day'));
    years.slice().reverse().forEach(y => horizon.add(new Option(y + ' 年 · 每个交易日', String(y))));
    if ([...horizon.options].some(o => o.value === old)) horizon.value = old;
    get('span').textContent = fmt(a[0][0]) + ' 至 ' + fmt(a[a.length - 1][0]) + ' · 占总资产';
  }
  function holdings(row) {
    const z = row.slice(1, 8);
    const all = total(z);
    return z.map(x => x / all);
  }
  function parts(z) {
    const p = z.slice();
    if (!grow.checked) {
      p[0] += p[1];
      p[1] = 0;
    }
    if (!split.checked) {
      p[3] = total(p.slice(3));
      p.length = 4;
    }
    return p;
  }
  let rows = [],
    w = 0,
    index = 0,
    L = 43,
    R = 0,
    B = 0,
    T = 14,
    bw,
    ctr;
  function update() {
    const v = horizon.value;
    const when = rows[index]?.day;
    const a = raw.v3;
    const dates = a.filter((r, i) => v === 'month' ? i === a.length - 1 || Math.floor(r[0] / 100) !== Math.floor(a[i + 1][0] / 100) : v === 'exec' ? exe.has(r[0]) : v === 'flip' ? flip.has(r[0]) : v === 'day' || Math.floor(r[0] / 10000) === +v);
    rows = dates.map(r => ({
      day: r[0],
      z: holdings(r)
    }));
    const match = rows.findIndex(d => d.day === when);
    index = match < 0 ? rows.length - 1 : match;
    slide.max = rows.length - 1;
    paint();
  }
  function paint() {
    w = svg.clientWidth;
    if (w < 120) return;
    R = w - 6;
    B = w < 430 ? 185 : 222;
    bw = (R - L) / rows.length;
    const gap = bw > 2.3 ? Math.min(3, bw * .17) : 0;
    ctr = j => L + (j + .5) * bw;
    const map = r => B - (B - T) * r;
    svg.setAttribute('height', B + 32);
    let h = '';
    const labelTime = /^20/.test(horizon.value);
    const group = d => Math.floor(d / (labelTime ? 100 : 10000));
    let prev = -100;
    for (let j = 0; j < rows.length;) {
      let end = j + 1;
      while (end < rows.length && group(rows[end].day) === group(rows[j].day)) end++;
      const x = L + j * bw,
        center = L + (j + end) * bw / 2;
      const yr = group(rows[j].day),
        lab = labelTime ? yr % 100 + '月' : yr;
      if (center - prev >= (labelTime ? 33 : 41) && center < R - 9) {
        h += text(center, B + 20, lab);
        prev = center;
      }
      if (j) h += line(x, B + 1, x, B + 6, 'var(--muted-foreground)');
      j = end;
    }
    for (const u of [0, .25, .50, .75, 1]) {
      const y = map(u);
      h += text(L - 7, y + 4, Math.round(u * 100) + '%', 'end') + line(L, y, R, y);
    }
    for (let i = 0; i < rows.length; i++) {
      const z = rows[i].z;
      const values = parts(z);
      let low = 0;
      values.forEach((v, j) => {
        if (!v) return;
        let a = L + i * bw + gap / 2,
          b = a + bw - gap;
        if (!gap) {
          a = Math.round(a);
          b = Math.round(b);
        }
        if (b > a) h += '<rect x="' + a.toFixed(3) + '" y="' + map(low + v).toFixed(3) + '" width="' + (b - a).toFixed(3) + '" height="' + ((B - T) * v).toFixed(3) + '" fill="' + C[j] + '"/>';
        low += v;
      });
    }
    svg.innerHTML = h + '<g id="cv-active" pointer-events="none"></g>';
    show(index);
  }
  function show(i) {
    index = Math.max(0, Math.min(i, rows.length - 1));
    slide.value = index;
    const {
        z,
        day
      } = rows[index],
      date = fmt(day),
      d = total(z.slice(3)),
      g = z[0] + z[1];
    const x = ctr(index);
    get('stamp').textContent = date + ' 收盘';
    const label = g < 1e-8 ? '空仓' : z[0] && z[1] ? '两边持有' : z[0] ? '创业板指' : '科创50';
    get('tag').innerHTML = (flip.has(day) ? '转入 ' : exe.has(day) ? '月调仓 · ' : '成长仓 · ') + square(z[1] ? C[1] : C[0]) + label;
    const blocks = [['成长仓', g, tint()], ['上证红利', z[2], C[2]], ['现金等价物', d, shade()]];
    get('macro').innerHTML = blocks.map(([s, v, c]) => '<div><span class="text-small">' + square(c) + s + '</span><span class="cv-big">' + pct(v) + '</span></div>').join('');
    get('name').textContent = ({
      month: '月份',
      flip: '换边日',
      exec: '调仓日'
    }[horizon.value] || '交易日') + ' · ' + date;
    get('step').textContent = index + 1 + ' / ' + rows.length;
    slide.setAttribute('aria-valuetext', date);
    get('growth').textContent = '成长仓 ' + pct(g);
    get('gparts').innerHTML = z.slice(0, 2).map((v, k) => '<div class="cv-cell"><span class="cv-gitem"><span>' + square(C[k]) + colors[k] + '</span><b>' + pct(v) + '</b></span><span class="cv-meter"><span class="cv-fill" style="background:' + C[k] + ';width:' + v * 100 + '%"></span></span><span class="text-small text-muted">ETF ' + codes[k] + '</span></div>').join('');
    get('parts').innerHTML = z.slice(3).map((v, k) => '<div class="cv-cell"><span class="text-small">' + square(C[k + 3]) + colors[k + 3] + '</span><b>' + pct(v) + '</b><span class="cv-meter"><span class="cv-fill" style="background:' + C[k + 3] + ';width:' + v * 100 + '%"></span></span><span class="text-small text-muted">' + codes[k + 3] + '</span></div>').join('');
    let mark = '<path d="M' + (x - 4) + ' 3h8l-4 7z" fill="var(--foreground)"/>';
    const side = Math.max(bw / 2, 1);
    for (const q of [x - side, x + side]) mark += line(q, T, q, B, 'var(--foreground)', 'stroke-width="1" opacity=".74"');
    if (bw < 1.1) {
      let low = 0;
      parts(z).forEach((v, j) => {
        if (v > 0) mark += '<rect x="' + (x - 1) + '" y="' + (B - (low + v) * (B - T)) + '" width="2" height="' + v * (B - T) + '" fill="' + C[j] + '"/>';
        low += v;
      });
    }
    get('active').innerHTML = mark;
    get('subhead').textContent = '现金等价物 ' + pct(d);
    get('note').textContent = '国债 ETF 调仓时上限 20%';
    get('mark').textContent = '合计 ' + pct(total(z));
    svg.setAttribute('aria-label', get('stamp').textContent + '，' + blocks.map(([s, v]) => s + pct(v)).join('，') + '。' + z.map((v, i) => colors[i] + pct(v)).join('，'));
  }
  function pos(e) {
    show(Math.floor((e.clientX - svg.getBoundingClientRect().left - L) / bw));
  }
  function announce() {
    get('status').textContent = svg.getAttribute('aria-label');
  }
  svg.addEventListener('pointermove', e => {
    if (e.pointerType === 'mouse') pos(e);
  });
  svg.addEventListener('click', e => {
    pos(e);
    announce();
  });
  slide.addEventListener('input', () => show(+slide.value));
  slide.addEventListener('change', announce);
  for (const s of [horizon, split, grow]) s.addEventListener('change', () => {
    update();
    announce();
  });
  settings();
  update();
  new ResizeObserver(() => {
    if (w !== svg.clientWidth) requestAnimationFrame(paint);
  }).observe(root);
})();
