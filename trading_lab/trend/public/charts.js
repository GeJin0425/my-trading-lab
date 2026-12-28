// 时间轴按交易日等距，不插值。
;(() => {
  let serial = 0
  const tone = (c) => `var(--${c})`
  const xy = (x, y) => x.toFixed(1) + ',' + y.toFixed(1)

  function linearTicks(low, high, count) {
    const raw = (high - low) / count || 0.01
    const unit = 10 ** Math.floor(Math.log10(raw))
    const step = [1, 2, 2.5, 5, 10].find((k) => k * unit >= raw * 0.999) * unit
    const first = Math.floor(low / step + 1e-9)
    const end = Math.ceil(high / step - 1e-9)
    return Array.from({ length: Math.max(2, end - first + 1) }, (_, i) => (first + i) * step)
  }
  function logTicks(low, high) {
    const all = [0.25, 0.5, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.5, 1.75, 2, 2.5, 3, 4, 6, 8, 12, 16, 24]
    const inside = all.filter((v) => v >= low * 0.97 && v <= high * 1.03)
    const wide = high / low > 4
    const picked = wide ? inside.filter((v) => [0.25, 0.5, 1, 2, 4, 8, 16].includes(v)) : inside
    return picked.length > 1 ? picked : null
  }

  function draw(el, options) {
    const { dates, lines, idx, fmt, axis = fmt, refs = [], marks = [], pick } = options
    const { stack = false, log = false, flag = null } = options
    const w = el.clientWidth
    const h = el.clientHeight
    const n = dates.length
    if (!w || !h || !n) return
    const values = lines.flatMap((s) => s.v).concat(refs.map((r) => r.value))
    let low = stack ? 0 : Math.min(...bounds(values, Math.min))
    let high = stack ? 1 : Math.max(...bounds(values, Math.max))
    let ticks = log && logTicks(low, high)
    const f = ticks ? Math.log : (v) => v
    if (ticks) {
      low = Math.min(low, ticks[0]) * 0.985
      high = Math.max(high, ticks.at(-1)) * 1.015
    } else {
      ticks = linearTicks(low, high, h < 250 ? 3 : 5)
      low = ticks[0]
      high = ticks.at(-1)
    }
    const labels = ticks.map((v) => axis(Math.abs(v) < 1e-10 ? 0 : v))
    const L = Math.max(...labels.map((v) => v.length)) * 8 + 14
    const R = w - 10
    const T = flag ? 26 : 12
    const B = h - 28
    const x = (i) => (n === 1 ? (L + R) / 2 : L + ((R - L) * i) / (n - 1))
    const y = (v) => B - ((B - T) * (f(v) - f(low))) / (f(high) - f(low))
    // 点比像素多时按像素抽样，保留每段的高点和低点。
    const keep = sample(n, Math.max(2, Math.floor(R - L)), lines)
    const id = 'g' + ++serial
    const name = lines.map((s) => s.name).join('、')
    let html =
      `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${name}，${dates[0]} 至 ${dates.at(-1)}">` +
      `<defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop stop-color="${tone(lines[0].c)}" stop-opacity=".22"/><stop offset="1" stop-color="${tone(lines[0].c)}" stop-opacity="0"/></linearGradient></defs>`
    ticks.forEach((t, i) => {
      html += `<path d="M${L} ${y(t)}H${R}" stroke="var(--grid)"/><text x="${L - 9}" y="${y(t) + 4}" text-anchor="end">${labels[i]}</text>`
    })
    const count = Math.min(n, Math.max(2, Math.min(7, Math.floor((R - L) / 95) + 1)))
    const oneYear = dates[0].slice(0, 4) === dates.at(-1).slice(0, 4)
    for (let a = 0; a < count; a++) {
      const j = Math.round(((n - 1) * a) / Math.max(1, count - 1))
      const anchor = n === 1 ? 'middle' : !a ? 'start' : a === count - 1 ? 'end' : 'middle'
      html += `<text x="${x(j)}" y="${h - 6}" text-anchor="${anchor}">${oneYear ? dates[j].slice(5) : dates[j].slice(0, 7)}</text>`
    }
    if (stack) {
      const total = new Float64Array(n)
      for (const s of lines) {
        const floor = keep.map((i) => xy(x(i), y(Math.min(1, total[i]))))
        for (let i = 0; i < n; i++) total[i] += s.v[i]
        const roof = keep.map((i) => xy(x(i), y(Math.min(1, total[i]))))
        html += `<path d="M${roof.join('L')}L${floor.reverse().join('L')}Z" fill="${tone(s.c)}" opacity=".88"/>`
      }
    } else {
      const paths = lines.map((s) => keep.map((i) => xy(x(i), y(s.v[i]))).join('L'))
      if (lines[0].fill) html += `<path d="M${paths[0]}L${x(n - 1)},${B}L${x(0)},${B}Z" fill="url(#${id})"/>`
      let names = ''
      for (const r of refs) {
        html += `<path d="M${L},${y(r.value)}H${R}" stroke="${tone(r.c)}" stroke-dasharray="5 4"/>`
        names += `<text x="${L + 6}" y="${y(r.value) - 6}" class="ref" style="fill:${tone(r.c)}">${r.name}</text>`
      }
      for (let j = lines.length - 1; j >= 0; j--)
        html += `<path d="M${paths[j]}" fill="none" stroke="${tone(lines[j].c)}" stroke-width="${j ? 1.6 : 2.2}" stroke-linejoin="round"/>`
      for (const m of marks)
        html += `<circle cx="${x(m.i)}" cy="${y(m.v)}" r="4.5" fill="${tone(m.c)}" stroke="var(--card)" stroke-width="1.5"><title>${m.title}</title></circle>`
      html += names
    }
    if (flag && flag.i >= 0 && flag.i < n) {
      const right = x(flag.i) > w / 2
      html += `<path d="M${x(flag.i)},${T - 6}V${B}" stroke="var(--text)" opacity=".45"/><text x="${x(flag.i) + (right ? -6 : 6)}" y="${T - 10}" text-anchor="${right ? 'end' : 'start'}" class="flag">${flag.name}</text>`
    }
    el.innerHTML = html + '<g class="marker"></g></svg><div class="tip" hidden></div>'
    const marker = el.querySelector('.marker')
    const tip = el.querySelector('.tip')
    let selected = idx
    let hover = null
    const paint = (i) => {
      marker.innerHTML =
        i == null || i < 0 || i >= n
          ? ''
          : `<path d="M${x(i)},${T}V${B}" stroke="var(--text)" stroke-dasharray="3 4" opacity=".55"/>` +
            (stack
              ? ''
              : lines
                  .map((s) => `<circle cx="${x(i)}" cy="${y(s.v[i])}" r="4" fill="${tone(s.c)}" stroke="var(--card)" stroke-width="1.6"/>`)
                  .join(''))
    }
    const locate = (e) => {
      const at = (e.clientX - el.getBoundingClientRect().left - L) / (R - L)
      return Math.min(n - 1, Math.max(0, Math.round(at * (n - 1))))
    }
    el.onpointermove = (e) => {
      const i = locate(e)
      if (i === hover) return
      hover = i
      paint(i)
      tip.innerHTML =
        `<b>${dates[i]}</b>` +
        lines
          .map((s) => `<span><i style="background:${tone(s.c)}"></i>${s.name}<b>${fmt(s.v[i])}</b></span>`)
          .join('')
      tip.hidden = false
      const side = x(i) > w * 0.55 ? -tip.offsetWidth - 14 : 14
      tip.style.left = Math.min(w - tip.offsetWidth, Math.max(0, x(i) + side)) + 'px'
    }
    el.onpointerleave = el.onpointercancel = () => {
      hover = null
      tip.hidden = true
      paint(selected)
    }
    el.onclick = (e) => pick?.(locate(e))
    el.selectIndex = (i) => {
      selected = i
      paint(i)
    }
    paint(idx)
  }

  // 数组太大时不能直接展开成参数。
  function bounds(values, pick) {
    const out = []
    for (let i = 0; i < values.length; i += 5000) out.push(pick(...values.slice(i, i + 5000)))
    return out
  }
  function sample(n, width, lines) {
    if (n <= width * 1.5) return Array.from({ length: n }, (_, i) => i)
    const chosen = new Set([0, n - 1])
    const size = n / width
    for (let b = 0; b < width; b++) {
      const from = Math.floor(b * size)
      const to = Math.min(n, Math.floor((b + 1) * size))
      for (const s of lines) {
        let lo = from
        let hi = from
        for (let i = from; i < to; i++) {
          if (s.v[i] < s.v[lo]) lo = i
          if (s.v[i] > s.v[hi]) hi = i
        }
        chosen.add(lo).add(hi)
      }
    }
    return [...chosen].sort((a, b) => a - b)
  }
  window.drawChart = draw
})()
