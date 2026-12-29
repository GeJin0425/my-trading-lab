// 所有图都在这里画。时间轴按日历日期排，不插值，也不加载外部库。
;(() => {
  const tone = (c) => `var(--${c})`
  const time = (d) => Date.parse(d + 'T00:00:00Z')
  const join = (p) => p.map(([x, y], i) => (i ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1)).join('')

  function bounds(lists) {
    let lo = Infinity
    let hi = -Infinity
    for (const list of lists)
      for (const v of list) {
        if (v < lo) lo = v
        if (v > hi) hi = v
      }
    return [lo, hi]
  }
  function linearTicks(lo, hi, count) {
    const raw = (hi - lo) / count || 0.01
    const unit = 10 ** Math.floor(Math.log10(raw))
    const step = [1, 2, 2.5, 5, 10].find((k) => k * unit >= raw * 0.999) * unit
    const out = []
    for (let k = Math.ceil(lo / step - 1e-9); k * step <= hi + 1e-9; k++) out.push(k * step)
    return out
  }
  function logTicks(lo, hi) {
    for (const set of [[0.25, 0.5, 1, 2, 4, 8, 16, 32], [0.5, 0.75, 1, 1.5, 2, 3, 4, 6], [0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.6, 1.8, 2]]) {
      const inside = set.filter((v) => v >= lo && v <= hi)
      if (inside.length > 2) return inside
    }
    return linearTicks(lo, hi, 4)
  }
  // 点比像素多时按像素抽样，保留每段的高点和低点。
  function sample(n, width, lists) {
    if (n <= width * 1.5) return Array.from({ length: n }, (_, i) => i)
    const chosen = new Set([0, n - 1])
    const size = n / width
    for (let b = 0; b < width; b++) {
      const from = Math.floor(b * size)
      const to = Math.min(n, Math.floor((b + 1) * size))
      for (const v of lists) {
        let lo = from
        let hi = from
        for (let i = from; i < to; i++) {
          if (v[i] < v[lo]) lo = i
          if (v[i] > v[hi]) hi = i
        }
        chosen.add(lo).add(hi)
      }
    }
    return [...chosen].sort((a, b) => a - b)
  }
  function dateMarks(dates, x, width) {
    const [a, b] = [dates[0], dates.at(-1)]
    const monthly = time(b) - time(a) < 4.8e10
    let marks = []
    for (let y = +a.slice(0, 4); y <= +b.slice(0, 4); y++)
      for (let m = 1; m <= (monthly ? 12 : 1); m++) {
        const d = `${y}-${String(m).padStart(2, '0')}-01`
        if (d >= a && d <= b) marks.push(d)
      }
    if (marks.length < 2) marks = [a, b]
    const step = Math.ceil(marks.length / Math.max(2, Math.floor(width / 64)))
    return marks.filter((_, i) => i % step === 0).map((d) => ({ x: x(time(d)), text: marks[0] === a && marks.length === 2 ? d.slice(5) : monthly ? d.slice(0, 7) : d.slice(0, 4) }))
  }

  // o.rows 是底部或整块的开关色带，o.lines 是曲线，o.stack 把曲线叠成面积。
  function plot(el, o) {
    const { dates, lines = [], rows = [], refs = [], marks = [], fmt, axis = fmt } = o
    const [w, h, n] = [el.clientWidth, el.clientHeight, dates.length]
    if (!w || !h || !n) return
    const L = o.left ?? 44
    const R = w - (o.right ?? 4)
    const rowH = o.rowH ?? 10
    const B = h - 24 - (lines.length ? rows.length * (rowH + 6) : 0)
    const t0 = time(dates[0])
    const t1 = time(dates.at(-1))
    const at = dates.map((d) => (n === 1 ? (L + R) / 2 : L + ((time(d) - t0) / (t1 - t0)) * (R - L)))
    const x = (t) => L + ((t - t0) / (t1 - t0 || 1)) * (R - L)
    let html = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${o.label}，${dates[0]} 至 ${dates.at(-1)}">`
    let y
    if (lines.length) {
      let [lo, hi] = o.stack ? [0, 1] : bounds([...lines.map((s) => s.v), refs.map((r) => r.v)])
      const f = o.log ? Math.log : (v) => v
      if (!o.stack) {
        const pad = (f(hi) - f(lo) || 0.02) * 0.04
        ;[lo, hi] = o.log ? [lo * Math.exp(-pad), hi * Math.exp(pad)] : [lo - pad, o.top ?? hi + pad]
      }
      y = (v) => B - ((B - 8) * (f(v) - f(lo))) / (f(hi) - f(lo))
      const ticks = o.stack ? [0, 0.5, 1] : o.log ? logTicks(lo, hi) : linearTicks(lo, hi, h < 200 ? 3 : 4)
      for (const v of ticks)
        html += `<path d="M${L} ${y(v)}H${R}" stroke="var(--line)"/><text x="0" y="${y(v) + 4}">${axis(Math.abs(v) < 1e-9 ? 0 : v)}</text>`
    }
    for (const m of dateMarks(dates, x, R - L)) {
      const anchor = m.x > R - 14 ? 'end' : 'middle'
      html += `<text x="${m.x}" y="${h - 4}" text-anchor="${anchor}">${m.text}</text>`
    }
    const keep = sample(n, Math.max(2, Math.floor(R - L)), lines.map((s) => s.v))
    if (o.stack) {
      const total = new Float64Array(n)
      const edge = () => keep.flatMap((i, k) => {
        const v = y(Math.min(1, total[i]))
        return [[at[i], v], [at[keep[k + 1] ?? i], v]]
      })
      for (const s of lines) {
        const floor = edge().reverse()
        for (let i = 0; i < n; i++) total[i] += s.v[i]
        html += `<path d="${join([...edge(), ...floor])}Z" fill="${tone(s.c)}"/>`
      }
    } else {
      for (const r of refs) html += `<path d="M${L} ${y(r.v)}H${R}" stroke="var(--muted)" stroke-dasharray="5 4"/>`
      for (const s of lines.filter((l) => l.area)) html += `<path d="M${L} ${y(0)}${join(keep.map((i) => [at[i], y(s.v[i])])).replace('M', 'L')}L${R} ${y(0)}Z" fill="${tone(s.c)}" fill-opacity=".14"/>`
      for (const s of [...lines].reverse())
        html += `<path d="${join(keep.map((i) => [at[i], y(s.v[i])]))}" fill="none" stroke="${tone(s.c)}" stroke-width="${s.w ?? 1.5}" stroke-linejoin="round"/>`
      for (const m of marks)
        html += `<circle cx="${at[m.i]}" cy="${y(m.v)}" r="4" fill="${m.hollow ? 'var(--bg)' : tone(m.c)}" stroke="${tone(m.c)}" stroke-width="2"/>`
      // 线尾和门槛的名字都写在右边，靠太近就往下让开。
      const ends = refs.map((r) => ({ name: r.name, y: y(r.v), cls: '' }))
      if (o.ends) lines.forEach((s, k) => ends.push({ name: s.short ?? s.name, y: y(s.v.at(-1)), cls: k ? 'end' : 'end first' }))
      ends.sort((p, q) => p.y - q.y)
      for (let i = 1; i < ends.length; i++) ends[i].y = Math.max(ends[i].y, ends[i - 1].y + 17)
      for (const e of ends) html += `<text x="${R + 8}" y="${e.y + 4}" class="${e.cls}">${e.name}</text>`
    }
    rows.forEach((r, k) => {
      const top = lines.length ? B + 6 + k * (rowH + 6) : 8 + k * ((h - 34) / rows.length)
      if (r.name) html += `<text x="0" y="${top + rowH / 2 + 4}">${r.name}</text>`
      html += `<rect x="${L}" y="${top}" width="${R - L}" height="${rowH}" fill="var(--soft)"/>`
      let d = ''
      for (let i = 0; i < n; i++) {
        if (!r.on[i]) continue
        const from = i
        while (i + 1 < n && r.on[i + 1]) i++
        d += `M${at[from].toFixed(1)} ${top}H${Math.max(at[from] + 1, at[Math.min(n - 1, i + 1)]).toFixed(1)}v${rowH}H${at[from].toFixed(1)}z`
      }
      html += `<path d="${d}" fill="${tone(r.c)}"/>`
    })
    if (o.flag >= 0) {
      const right = at[o.flag] > w / 2
      html += `<path d="M${at[o.flag]} 4V${B}" stroke="var(--muted)" stroke-dasharray="2 3"/><text x="${at[o.flag] + (right ? -6 : 6)}" y="${B - 8}" text-anchor="${right ? 'end' : 'start'}" class="halo">上线</text>`
    }
    el.innerHTML = html + '<g class="cursor"></g></svg><div class="tip" hidden></div>'
    const cursor = el.querySelector('.cursor')
    const paint = (i) => {
      cursor.innerHTML = !(i >= 0 && i < n) ? '' : `<path d="M${at[i]} 4V${h - 22}" stroke="var(--ink)" opacity=".6"/>` +
        (o.stack || !y ? '' : lines.map((s) => `<circle cx="${at[i]}" cy="${y(s.v[i])}" r="4" fill="${tone(s.c)}" stroke="var(--bg)" stroke-width="2"/>`).join(''))
    }
    const locate = (e) => {
      const px = e.clientX - el.getBoundingClientRect().left
      let [a, b] = [0, n - 1]
      while (b - a > 1) {
        const m = (a + b) >> 1
        at[m] < px ? (a = m) : (b = m)
      }
      return px - at[a] < at[b] - px ? a : b
    }
    el.classList.toggle('pickable', !!o.pick)
    el.mark = (i) => paint((el.chosen = i))
    el.onpointermove = (e) => {
      const i = locate(e)
      paint(i)
      tip(el, at[i], dates[i], o.read ? o.read(i) : lines.map((s) => [s.name, fmt(s.v[i])]))
    }
    el.onpointerleave = el.onpointercancel = () => {
      el.querySelector('.tip').hidden = true
      paint(el.chosen)
    }
    el.onclick = (e) => o.pick?.(locate(e))
    el.mark(o.idx ?? -1)
  }

  function tip(el, x, title, lines) {
    const box = el.querySelector('.tip')
    box.innerHTML = `<div>${title}</div>` + lines.map(([a, b]) => `<div><span>${a}</span><span>${b}</span></div>`).join('')
    box.hidden = false
    const left = x > el.clientWidth * 0.55 ? x - box.offsetWidth - 14 : x + 14
    box.style.left = Math.min(el.clientWidth - box.offsetWidth, Math.max(0, left)) + 'px'
  }

  // 每组几根柱子。正的往上圆角，负的往下圆角。
  function bars(el, { groups, series, fmt, label, short }) {
    const [w, h] = [el.clientWidth, el.clientHeight]
    if (!w) return
    let [lo, hi] = bounds(groups.map((g) => g.v))
    ;[lo, hi] = [lo - 0.03, hi + 0.03]
    const [L, B] = [44, h - 24]
    const y = (v) => B - ((B - 8) * (v - lo)) / (hi - lo)
    const band = (w - L) / groups.length
    const bw = Math.min(15, (band * 0.8 - 2) / series.length)
    let html = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${label}">`
    for (const v of linearTicks(lo, hi, 5))
      html += `<path d="M${L} ${y(v)}H${w}" stroke="${Math.abs(v) < 1e-9 ? 'var(--muted)' : 'var(--line)'}"/><text x="0" y="${y(v) + 4}">${fmt(Math.abs(v) < 1e-9 ? 0 : v, 0)}</text>`
    groups.forEach((g, i) => {
      const mid = L + band * (i + 0.5)
      g.v.forEach((v, k) => {
        const size = Math.max(1, Math.abs(y(v) - y(0)))
        const r = Math.min(2.5, bw / 3, size)
        const s = v >= 0 ? -1 : 1
        const x = mid + (k - series.length / 2) * bw + 1
        html += `<path d="M${x} ${y(0)}v${s * (size - r)}q0 ${s * r} ${r} ${s * r}h${bw - 2 - 2 * r}q${r} 0 ${r} ${-s * r}v${-s * (size - r)}z" fill="${tone(series[k].c)}"/>`
      })
      if (w > 560 || i % 3 === 0) html += `<text x="${mid}" y="${h - 4}" text-anchor="middle">${short(g, w > 900)}</text>`
    })
    el.innerHTML = html + '</svg><div class="tip" hidden></div>'
    el.onpointermove = (e) => {
      const i = Math.floor((e.clientX - el.getBoundingClientRect().left - L) / band)
      if (i < 0 || i >= groups.length) return el.onpointerleave()
      tip(el, L + band * (i + 0.5), groups[i].name, series.map((s, k) => [s.name, fmt(groups[i].v[k], 1)]))
    }
    el.onpointerleave = el.onpointercancel = () => (el.querySelector('.tip').hidden = true)
  }
  window.TrendCharts = { plot: plot, bars }
})()
