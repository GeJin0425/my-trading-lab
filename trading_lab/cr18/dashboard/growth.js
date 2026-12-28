(() => {
  const root = document.getElementById("cr18-growth-q"),
    q = s => root.querySelector(s),
    svg = q("svg"),
    slider = q("input"),
    buttons = root.querySelectorAll("button");
  const points = CR18.growth;
  let n = points.length,
    index = n - 1,
    x0,
    step;
  const color = b => b ? "var(--viz-series-1)" : "var(--viz-series-5)";
  function chart() {
    const w = svg.clientWidth,
      h = svg.clientHeight;
    if (w < 80) return;
    const l = 30,
      r = w - 4,
      b = h - 37,
      t = 9;
    step = (r - l) / n;
    x0 = l + step / 2;
    const X = j => x0 + j * step,
      Y = v => b - (v - 1.9) / .9 * (b - t);
    let s = "";
    for (let m of [1.9, 2.2, 2.5, 2.8]) {
      s += '<path stroke="var(--border)" d="M' + l + ' ' + Y(m) + 'H' + r + '"/><text x="' + (l - 6) + '" y="' + (Y(m) + 4) + '" text-anchor="end">' + m.toFixed(1) + '</text>';
    }
    const count = w < 340 ? 3 : w < 520 ? 4 : 6;
    const ticks = Array.from({
      length: count
    }, (_, i) => Math.round((n - 1) * i / (count - 1)));
    for (let j of ticks) {
      s += '<text x="' + (j === 0 ? l : j === n - 1 ? r : X(j)) + '" y="' + (h - 4) + '" text-anchor="' + (j === 0 ? 'start' : j === n - 1 ? 'end' : 'middle') + '">' + points[j][0].slice(0, 7) + '</text>';
    }
    for (let j = 0; j < n; j++) {
      const c = color(points[j][4]);
      s += '<rect x="' + (X(j) - step / 2) + '" y="' + (b + 8) + '" width="' + step + '" height="9" fill="' + c + '" shape-rendering="crispEdges"/>';
    }
    const line = k => points.map((p, j) => (j ? 'L' : 'M') + X(j).toFixed(2) + ' ' + Y(p[k]).toFixed(2)).join('');
    s += '<path d="' + line(3) + '" stroke="var(--viz-series-2)" stroke-width="2" stroke-dasharray="5 3" fill="none"/><path d="' + line(2) + '" fill="none" stroke="var(--foreground)" stroke-width="1.7" stroke-linejoin="round"/>';
    s += '<g data-guide><path d="M0 ' + t + 'V' + (b + 5) + '" stroke="var(--muted-foreground)" stroke-dasharray="2 2"/><circle data-y1 r="4" fill="var(--foreground)" stroke="var(--background)" stroke-width="1.1"/><circle data-y2 r="3.6" fill="var(--viz-series-2)" stroke="var(--background)" stroke-width="1.1"/><path d="M-3.5 ' + (b + 23) + 'h7l-3.5 -5Z" fill="var(--foreground)"/></g>';
    svg.innerHTML = s;
    q("[data-guide]").setAttribute("transform", "translate(" + X(index) + " 0)");
    q("[data-y1]").setAttribute("cy", Y(points[index][2]));
    q("[data-y2]").setAttribute("cy", Y(points[index][3]));
  }
  function set(j) {
    index = Math.min(n - 1, Math.max(0, j));
    const [d, e, x, m, cy, w] = points[index],
      name = cy ? "创业板指" : "科创50";
    slider.value = index + 1;
    slider.setAttribute("aria-valuetext", d + " 月末信号，次月持有" + name);
    q("[data-day]").textContent = d + " 判断";
    q("[data-rule]").textContent = x.toFixed(4) + (cy ? " < " : " > ") + m.toFixed(4);
    q("[data-exec]").textContent = e + " 目标";
    q("[data-swatch]").style.background = color(cy);
    q("[data-buy]").textContent = name + " 占全仓 " + w.toFixed(2) + "%";
    const previous = points[index - 1];
    const change = !previous ? "首次建仓，配置" + name :
      previous[4] === cy ? "继续持有" + name :
      "从" + (cy ? "科创50" : "创业板指") + "切换至" + name;
    q("#q-decision").textContent = "Q " + (cy ? "低于" : "高于") + "中位数 " +
      (100 * Math.abs(x / m - 1)).toFixed(2) + "%，成长仓" + change + "。";
    q("[data-count]").textContent = index + 1 + " / " + n;
    buttons.forEach(a => a.setAttribute("aria-pressed", +a.dataset.pick === index + 1));
    chart();
  }
  slider.oninput = () => set(+slider.value - 1);
  buttons.forEach(a => a.onclick = () => {
    set(+a.dataset.pick - 1);
  });
  svg.onclick = e => {
    if (step) {
      set(Math.round((e.clientX - svg.getBoundingClientRect().left - x0) / step));
    }
  };
  set(n - 1);
  new ResizeObserver(chart).observe(svg);
})();
