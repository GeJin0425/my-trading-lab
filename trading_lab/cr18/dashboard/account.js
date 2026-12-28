(() => {
  const data = CR18.account;
  const root = document.getElementById('cr18-live-perf'),
    get = s => root.querySelector('#live-' + s),
    plot = get('plot'),
    span = get('span'),
    slider = get('date');
  const names = ['V3 主方案', '沪深300全收益'],
    colors = ['var(--v3a)', 'var(--v3b)'];
  const dates = data.map(r => r[0]),
    key = i => '<i class="live-key ' + (i ? 'live-ref' : '') + '"></i>',
    pct = v => (100 * v).toFixed(2) + '%',
    fmt = n => n.toFixed(3);
  let rows, curves, times, years, xx, yy, width;
  function focus() {
    const i = +slider.value;
    const date = rows[i][0];
    get('label').textContent = date;
    slider.setAttribute('aria-valuetext', date);
    const x = xx(i);
    let out = '<line x1="' + x + '" x2="' + x + '" y1="26" y2="252" stroke="var(--muted-foreground)" stroke-opacity=".65" stroke-dasharray="3 3"/>';
    for (let q = 0; q < 2; q++) {
      for (let j = 1; j >= 0; j--) {
        const val = curves[j][q][i];
        out += '<circle cx="' + x + '" cy="' + yy[q](val) + '" r="' + (j ? 3.8 : 2.9) + '" fill="' + colors[j] + '" stroke="var(--background)" stroke-width="1"/>';
        const pos = width - (j ? 6 : 90);
        out += '<text class="live-head" x="' + pos + '" y="' + (15 + q * 150) + '" text-anchor="end">' + (q ? pct(val) : fmt(val)) + '</text>';
        const sx = pos - (q ? 63 : 48);
        out += '<line x1="' + sx + '" x2="' + (sx - 13) + '" y1="' + (11 + q * 150) + '" y2="' + (11 + q * 150) + '" stroke="' + colors[j] + '" stroke-width="2.6" ' + (j ? 'stroke-dasharray="4 2"' : '') + '/>';
      }
    }
    get('mark').innerHTML = out;
  }
  function draw() {
    width = Math.max(238, Math.round(plot.getBoundingClientRect().width));
    plot.setAttribute('height', '278');
    const n = rows.length,
      w = width - 50,
      te = times[n - 1] - times[0];
    xx = i => 42 + w * (times[i] - times[0]) / te;
    yy = [];
    let out = '';
    for (let q = 0; q < 2; q++) {
      const v = curves.flatMap(c => c[q]),
        t = q ? 178 : 26,
        h = q ? 74 : 112;
      const step = q ? Math.min(...v) < -.2 ? .1 : .05 : Math.max(...v) - Math.min(...v) > 1.5 ? .5 : .4;
      const low = q ? Math.floor(Math.min(...v) / step) * step : Math.max(0, Math.floor(Math.min(...v) / step) * step),
        high = q ? 0 : Math.ceil(Math.max(...v) / step) * step;
      yy[q] = a => t + (high - a) / (high - low) * h;
      out += '<text class="live-head" x="0" y="' + (15 + q * 150) + '">' + (q ? '当日回撤' : '累计净值') + '</text>';
      for (let z = 0; z <= Math.round((high - low) / step); z++) {
        const y = yy[q](low + z * step),
          num = low + z * step;
        out += '<line x1="42" x2="' + (width - 8) + '" y1="' + y + '" y2="' + y + '" stroke="var(--border)"/><text x="35" y="' + (y + 4) + '" text-anchor="end">' + (q ? Math.round(num * 100) + '%' : num.toFixed(1)) + '</text>';
      }
      for (let j = 1; j >= 0; j--) {
        const path = curves[j][q].map((v, i) => (i ? 'L' : 'M') + xx(i).toFixed(2) + ' ' + yy[q](v).toFixed(2)).join('');
        out += '<path d="' + path + '" fill="none" stroke="' + colors[j] + '" stroke-linejoin="round" stroke-width="' + (j ? 1.6 : 1.85) + '" ' + (j ? 'stroke-dasharray="5 2"' : '') + '/>';
      }
    }
    const ticks = Math.max(2, Math.min(8, Math.floor(w / 76)));
    for (let k = 0; k < ticks; k++) {
      const i = Math.round(k * (n - 1) / (ticks - 1));
      out += '<text x="' + xx(i) + '" y="273" text-anchor="' + (k === 0 ? 'start' : k === ticks - 1 ? 'end' : 'middle') + '">' + rows[i][0].slice(0, 7) + '</text>';
    }
    plot.innerHTML = out + '<g id="live-mark"></g>';
    focus();
  }
  function render() {
    const left = span.value === '1' ? dates.indexOf('2023-09-28') : 0,
      right = span.value === '2' ? dates.indexOf('2025-12-31') : dates.length - 1;
    rows = data.slice(left, right + 1);
    times = rows.map(r => Date.parse(r[0]));
    years = (times.at(-1) - times[0]) / 31557600000;
    get('period').textContent = dates[left] + ' 至 ' + dates[right];
    curves = names.map((name, j) => {
      const nav = rows.map(r => r[1 + j] / rows[0][1 + j]);
      let peak = 1;
      return [nav, nav.map(v => v / (peak = Math.max(peak, v)) - 1)];
    });
    get('stats').innerHTML = curves.map(([v, d], j) => '<tr><td>' + key(j) + names[j] + '</td><td class="text-end">' + pct(Math.pow(v.at(-1), 1 / years) - 1) + '</td><td class="text-end">' + pct(Math.min(...d)) + '</td><td class="text-end">' + fmt(v.at(-1)) + '</td></tr>').join('');
    get('summary-gain').textContent = pct(curves[0][0].at(-1) - 1);
    get('summary-risk').textContent = pct(curves[0][1].at(-1));
    get('count').textContent = rows.length.toLocaleString('zh-CN');
    slider.max = rows.length - 1;
    slider.value = slider.max;
    draw();
  }
  span.onchange = render;
  slider.oninput = focus;
  function inspect(e) {
    const offset = e.clientX - plot.getBoundingClientRect().left;
    let a = 0,
      b = rows.length - 1;
    while (a < b) {
      const k = a + b >> 1;
      if ((xx(k) + xx(k + 1)) / 2 < offset) a = k + 1;else b = k;
    }
    slider.value = a;
    focus();
  }
  plot.addEventListener('pointermove', e => {
    if (e.pointerType === 'mouse') inspect(e);
  });
  plot.addEventListener('click', inspect);
  render();
  new ResizeObserver(() => {
    if (Math.abs(width - plot.getBoundingClientRect().width) > .8) draw();
  }).observe(plot);
})();
