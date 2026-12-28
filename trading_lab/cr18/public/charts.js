// Time is evenly spaced by trading observation, never interpolated over holidays.
;(() => {
  let counter = 0
  const color = (name) => 'var(--' + name + ')'
  const at = (n, i, size) => (size * i) / Math.max(1, n - 1)
  const dot = (x, y, c) =>
    `<circle cx="${x}" cy="${y}" r="4" stroke="var(--card)" stroke-width="1.8" fill="${color(c)}"/>`
  const point = (x, y) => x.toFixed(2) + ',' + y.toFixed(2)
  function grid(low, high, target) {
    const raw = (high - low) / target || 0.01,
      d = 10 ** Math.floor(Math.log10(raw))
    const step = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((k) => k * d >= raw) * d || d * 10
    const start = Math.floor(low / step + 1e-9),
      end = Math.ceil(high / step - 1e-9)
    return Array.from({ length: Math.max(2, end - start + 1) }, (_, i) => (start + i) * step)
  }
  function draw(
    el,
    { dates, lines, idx, fmt, axis = fmt, refs = [], pick, stack = false, extent = [] },
  ) {
    const w = el.clientWidth,
      h = el.clientHeight,
      n = dates.length
    if (!w || !h || !n) return
    const id = 'grad' + ++counter
    const all = stack ? [0, 1] : [...lines.flatMap((s) => s.v), ...refs.map((r) => r.value), ...extent]
    const min = Math.min(...all),
      max = Math.max(...all)
    const ticks = grid(min, max, stack ? 4 : h < 250 ? 4 : 5)
    const labels = ticks.map((v) => axis(Math.abs(v) < 1e-10 ? 0 : v))
    const L = Math.max(...labels.map((v) => v.length)) * 6.45 + 12,
      R = w - 9,
      T = 15,
      B = h - 30
    const x = (i) => (n === 1 ? (L + R) / 2 : L + at(n, i, R - L))
    const y = (v) => B - ((B - T) * (v - ticks[0])) / (ticks.at(-1) - ticks[0])
    const paths = lines.map((s) => s.v.map((v, i) => point(x(i), y(v))))
    let html = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${lines.map((s) => s.name).join('、')}，${dates[0]} 至 ${dates.at(-1)}"><defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop stop-color="${color(lines[0].c)}" stop-opacity=".25"/><stop offset="1" stop-color="${color(lines[0].c)}" stop-opacity=".01"/></linearGradient></defs>`
    ticks.forEach((t, i) => {
      html += `<path d="M${L} ${y(t)}H${R}" stroke="var(--grid)" stroke-dasharray="3 3"/><text x="${L - 9}" text-anchor="end" y="${y(t) + 4}">${labels[i]}</text>`
    })
    const num = Math.min(n, Math.max(2, Math.min(7, Math.floor((R - L) / 90) + 1)))
    const short = dates[0].slice(0, 4) === dates.at(-1).slice(0, 4)
    for (let a = 0; a < num; a++) {
      const j = Math.round(at(num, a, n - 1))
      const label = short ? dates[j].slice(5) : dates[j].slice(0, 7)
      html += `<text x="${x(j)}" y="${h - 6}" text-anchor="${!a ? 'start' : a === num - 1 ? 'end' : 'middle'}">${label}</text>`
    }
    if (stack) {
      const total = dates.map(() => 0)
      lines.forEach((s) => {
        const floor = total.map((v, i) => point(x(i), y(v)))
        const top = total.map((v, i) => point(x(i), y((total[i] += s.v[i]))))
        html += `<path d="M${top.join('L')}L${floor.reverse().join('L')}Z" fill="${color(s.c)}" opacity=".82"/>`
      })
    } else {
      if (lines[0].fill) html += `<path d="M${paths[0].join('L')}L${R},${B}H${L}Z" fill="url(#${id})"/>`
      for (const r of refs)
        html += `<path d="M${L},${y(r.value)}H${R}" stroke="${color(r.c)}" opacity=".8" stroke-dasharray="5 4"/>`
      for (let j = lines.length - 1; j >= 0; j--) {
        const s = lines[j]
        html += `<path d="M${paths[j].join('L')}" fill="none" stroke="${color(s.c)}" stroke-width="${s.dash ? 1.6 : 2}" stroke-linejoin="round" stroke-linecap="round" ${s.dash ? 'stroke-dasharray="5 4"' : ''}/>`
      }
    }
    el.innerHTML = html + '<g class="marker"></g></svg><div class="chip-tip" hidden></div>'
    const mark = el.querySelector('.marker'),
      tip = el.querySelector('.chip-tip')
    let selected = idx,
      hover = null
    const paint = (i) => {
      mark.innerHTML =
        i == null
          ? ''
          : `<path d="M${x(i)},${T}V${B}" stroke="var(--text)" stroke-dasharray="3 4" opacity=".52"/>` +
            (stack ? '' : lines.map((s) => dot(x(i), y(s.v[i]), s.c)).join(''))
    }
    const locate = (e) =>
      Math.min(
        n - 1,
        Math.max(0, Math.round(((e.clientX - el.getBoundingClientRect().left - L) / (R - L)) * (n - 1))),
      )
    el.onpointermove = (e) => {
      const i = locate(e)
      if (i === hover) return
      hover = i
      paint(i)
      tip.innerHTML =
        `<b>${dates[i]}</b>` +
        lines
          .map(
            (s) =>
              `<span><span><i class="key" style="background:${color(s.c)}"></i>　${s.name}</span><b>${fmt(s.v[i])}</b></span>`,
          )
          .join('')
      tip.hidden = false
      tip.style.left =
        Math.min(
          w - tip.offsetWidth,
          Math.max(0, x(i) + (x(i) > w * 0.55 ? -tip.offsetWidth - 14 : 14)),
        ) + 'px'
      tip.style.top = '8px'
    }
    el.onpointerleave = el.onpointercancel = () => {
      hover = null
      tip.hidden = true
      paint(selected)
    }
    el.onclick = (e) => {
      el.onpointerleave()
      pick?.(locate(e))
    }
    el.selectIndex = (i) => {
      selected = i
      paint(i)
    }
    paint(idx)
  }
  function spark(v, c) {
    const low = Math.min(...v),
      delta = Math.max(...v) - low || 1
    const coords = v.map((t, i) => point(at(v.length, i, 100), 33 - ((t - low) * 30) / delta)).join('L')
    return `<svg class="spark" viewBox="0 0 100 36" preserveAspectRatio="none" aria-hidden="true"><path d="M${coords}V36H0Z" fill="${color(c)}" opacity=".09"/><path d="M${coords}" stroke="${color(c)}" stroke-linejoin="round" stroke-width="1.5" fill="none"/></svg>`
  }
  window.CRCharts = { draw, spark }
})()
