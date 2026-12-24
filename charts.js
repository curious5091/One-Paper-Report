// 조회 화면에 넣는 SVG 그래프. 글자와 색을 속성으로 직접 넣어 PNG로 저장해도 모양이 같다.
import * as dd from './data.js'

export const INK = '#14233b', MUTED = '#5d6b80', GRID = '#dce2eb'
export const MAIN = '#0c4da2', BAR = '#9db3d1'
const BAR_LAST = '#0c4da2', OTHER = '#c0c9d6', SPARK = '#5b6b82', INSET = 9
const STEPS = [.1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000]
const one = v => dd.fixed(v, 1)

const ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#x27;' }
export const esc = v => v == null ? '' : String(v).replace(/[&<>"']/g, c => ENTITIES[c])
export const signed = (indicator, value) => dd.fmt(indicator, value).replace('-', '−')

const text = (x, y, content, { size = 11, fill = MUTED, anchor = 'start', weight = 400 } = {}) =>
  `<text x="${one(x)}" y="${one(y)}" font-size="${size}" fill="${fill}" text-anchor="${anchor}" font-weight="${weight}">${esc(content)}</text>`

function path(points, step) {
  let d = '', pen = false
  for (const [x, y] of points) {
    if (y === null) { pen = false; continue }
    d += !pen ? `M${one(x)} ${one(y)}` : step ? `H${one(x)}V${one(y)}` : `L${one(x)} ${one(y)}`
    pen = true
  }
  return d
}
const isStep = rows => rows[0].지표 === '기준금리'

/** 최근 3년 추이선. 축이 없으므로 모양만 보여준다. */
export function spark(rows, w = 96, h = 22, color = SPARK, width = 1.6) {
  const t = dd.timeline(dd.lastYears(rows, 3)), known = t.map(r => r.그림값).filter(v => v !== null)
  const lo = Math.min(...known), span = (Math.max(...known) - lo) || 1, n = Math.max(t.length - 1, 1)
  const points = t.map((r, k) => [3 + k * (w - 8) / n, r.그림값 === null ? null : h - 3 - (r.그림값 - lo) / span * (h - 6)])
  const [x, y] = points.findLast(p => p[1] !== null)
  return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">`
    + `<path d="${path(points, isStep(rows))}" fill="none" stroke="${color}" stroke-width="${width}"/>`
    + `<circle cx="${one(x)}" cy="${one(y)}" r="2.6" fill="${color}"/></svg>`
}

export function valueRange(frames, zero = false) {
  const values = frames.flat().map(r => r.값)
  let lo = Math.min(...values), hi = Math.max(...values)
  if (zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0) }
  const pad = (hi - lo) * .08 || 1
  return [lo < 0 || !zero ? lo - pad : 0, hi > 0 || !zero ? hi + pad : 0]
}

/** 그래프 한 칸의 좌표계. inset은 양 끝 막대가 눈금 글자를 덮지 않도록 띄우는 폭. */
class Panel {
  constructor(x0, x1, left, right, top, bottom, [lo, hi], inset = INSET) {
    Object.assign(this, { x0, span: x1 - x0 || 1, left, right, top, bottom, lo, hi, inset })
  }
  x(d) { return this.left + this.inset + (d - this.x0) / this.span * (this.right - this.left - 2 * this.inset) }
  y(v) { return this.bottom - (v - this.lo) / (this.hi - this.lo) * (this.bottom - this.top) }
  slot(months) { return (this.right - this.left - 2 * this.inset) / (this.span / 30.44 / months + 1) }

  grid(lines = 5) {
    const step = STEPS.find(s => (this.hi - this.lo) / s <= lines) ?? 10000
    let out = ''
    for (let v = Math.ceil(this.lo / step - 1e-9) * step; v <= this.hi + 1e-9; v += step) {
      const y = this.y(v), zero = Math.abs(v) < 1e-9
      out += `<line x1="${this.left}" x2="${this.right}" y1="${one(y)}" y2="${one(y)}" stroke="${zero ? '#9aa7ba' : GRID}"/>`
        + text(this.left - 7, y + 4, zero ? '0' : dd.commas(String(dd.round(v, 2))).replace('-', '−'), { anchor: 'end' })
    }
    return out
  }

  line(rows, color, width = 2.2, dot = true) {
    const points = dd.timeline(rows).map(r => [this.x(r.기준시점), r.그림값 === null ? null : this.y(r.그림값)])
    let out = `<path d="${path(points, isStep(rows))}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linejoin="round"/>`
    if (!dot) return out
    // 앞뒤가 비어 선이 이어지지 않는 값은 점으로 보인다
    points.forEach(([x, y], k) => {
      const alone = [k - 1, k + 1].every(j => !points[j] || points[j][1] === null)
      if (y !== null && (alone || k === points.length - 1)) out += `<circle cx="${one(x)}" cy="${one(y)}" r="3.4" fill="${color}"/>`
    })
    return out
  }

  bar(x, v, w, color) {
    const y = this.y(v), zero = this.y(0)
    return `<rect x="${one(x)}" y="${one(Math.min(y, zero))}" width="${one(w)}" height="${one(Math.max(Math.abs(y - zero), .8))}" fill="${color}"/>`
  }

  bars(rows, months) {
    const w = Math.max(1.5, Math.min(16, this.slot(months) * .66))
    return rows.map((r, n) => this.bar(this.x(r.기준시점) - w / 2, r.값, w, n === rows.length - 1 ? BAR_LAST : BAR)).join('')
  }

  /** 나라별 막대를 시점마다 나란히 세운다. groups는 [[색, 자료]]. */
  grouped(groups, months) {
    const w = Math.min(16, this.slot(months) * .8 / groups.length)
    return groups.map(([color, rows], n) => rows.map(r =>
      this.bar(this.x(r.기준시점) + (n - groups.length / 2) * w, r.값, w * .92, color)).join('')).join('')
  }
}

function timeAxis(p, x1, y) {
  const first = dd.ymd(p.x0)[0], last = dd.ymd(x1)[0]
  const every = Math.max(1, Math.ceil((last - first + 1) * 40 / (p.right - p.left)))
  let out = ''
  if (x1 - p.x0 < 500) { // 1년 보기에서는 달을 적는다
    for (let k = 0; k <= 12; k += 3) {
      const d = dd.addMonths(p.x0, k)
      if (d <= x1) out += text(p.x(d), y, dd.iso(d).slice(2, 7), { anchor: 'middle' })
    }
    return out
  }
  for (let year = first; year <= last; year++) {
    const d = dd.day(year, 1)
    if (d >= p.x0 && (last - year) % every === 0) out += text(p.x(d), y, year, { anchor: 'middle' })
  }
  return out
}

/**
 * 여러 자료를 같은 기간으로 자른다. {cut, x0, x1}
 * end까지의 기간에 값이 하나도 없으면 자료가 끝나는 시점에 맞춘다.
 */
export function cutWindow(frames, years, end = null) {
  const newest = Math.max(...frames.map(dd.newest))
  if (end === null || (years !== null && newest <= dd.addMonths(end, -12 * years))) end = newest
  const cut = years === null ? frames : frames.map(f => f.filter(r => r.기준시점 > dd.addMonths(end, -12 * years)))
  return { cut, x0: Math.min(...cut.flat().map(r => r.기준시점)), x1: end }
}

const svg = (w, h, body, points, title, note) =>
  `<svg class="chart" viewBox="0 0 ${w} ${h}" data-w="${w}" data-h="${h}" role="img" aria-label="${esc(title)}" `
  + `data-title="${esc(title)}" data-note="${esc(note)}" data-points='${esc(JSON.stringify(points))}'>${body}</svg>`

/** 마우스를 올렸을 때 보여줄 값. groups는 [[이름, 자료]]. */
function hoverPoints(p, groups) {
  const at = new Map()
  for (const [name, rows] of groups) {
    for (const r of rows) {
      if (!at.has(r.기준시점)) at.set(r.기준시점, [dd.round(p.x(r.기준시점), 1), r.시점, []])
      at.get(r.기준시점)[2].push([name, signed(r.지표, r.값)])
    }
  }
  return [...at].sort((a, b) => a[0] - b[0]).map(([, v]) => v)
}

/**
 * 위에는 큰 기준(전동비 등)의 선, 아래에는 전기비 막대. 시간축을 함께 쓴다.
 * show가 'yoy'면 선만, 'qoq'면 막대만 그린다. 그 자료가 없으면 빈 글자를 돌려준다.
 */
export function pair(s, years, { w = 356, lineH = 170, barH = 84, others = [], mainRange = null, barRange = null, note = '', end = null, show = '' } = {}) {
  const hasLine = !s.annualizedOrQoq && show !== 'qoq', hasBars = show !== 'yoy' && s.qoq
  const frames = [...(hasLine ? [s.main] : []), ...(hasBars ? [s.qoq] : [])]
  if (!frames.length) return ''
  const { cut, x0, x1 } = cutWindow(frames, s.indicator === 'GDP(연간)' ? null : years, end)
  const line = hasLine ? cut[0] : null, bars = hasBars && cut.at(-1).length ? cut.at(-1) : null
  const left = 40, right = w - 6, label = s.basis || '값', groups = []
  let y = 0, body = '', p = null
  if (!bars || !line) lineH += barH + 36 // 한 칸만 그릴 때도 옆 그래프와 높이를 맞춘다
  if (line?.length) {
    const other = others.map(f => f.filter(r => r.기준시점 >= x0 && r.기준시점 <= x1)).filter(f => f.length)
    p = new Panel(x0, x1, left, right, 22, 22 + lineH, mainRange ?? valueRange([line, ...other]))
    body += text(left, 12, `${label} (${s.unit})`, { weight: 600 }) + p.grid()
      + other.map(f => p.line(f, OTHER, 1.1, false)).join('') + p.line(line, MAIN, 2.4)
    groups.push([label, line])
    y = p.bottom + 14
  }
  if (bars) {
    const q = new Panel(x0, x1, left, right, y + 22, y + 22 + (p ? barH : lineH), barRange ?? valueRange([bars], true))
    body += text(left, y + 12, `${s.qoqBasis} (%)`, { weight: 600 }) + q.grid(4) + q.bars(bars, dd.stepMonths(s.indicator))
    groups.push([s.qoqBasis, bars])
    p ??= q
    y = q.bottom + 14
  }
  body += timeAxis(p, x1, y + 6)
  return svg(w, y + 12, body, hoverPoints(p, groups), `${s.country} ${s.indicator}`, note)
}

/** 여러 나라를 겹친 그래프. 전동비는 선, 전기비는 막대로 위아래에 나눈다. */
export function overlay(items, years, title, note, show = '', w = 820, height = 230) {
  const step = show !== 'qoq' ? items.filter(s => !s.annualizedOrQoq) : []
  const first = step.map(s => [s.country, s.main])
  const second = show !== 'yoy' ? items.filter(s => s.qoq && s.qoqBasis === dd.QOQ).map(s => [s.country, s.qoq]) : []
  const frames = [...first, ...second].map(([, f]) => f)
  if (!frames.length) return ''
  const { cut, x0, x1 } = cutWindow(frames, items[0].indicator === 'GDP(연간)' ? null : years)
  const left = 46, right = w - 84, months = dd.stepMonths(items[0].indicator), groups = []
  const inset = second.length ? Math.max(INSET, (right - left) / ((x1 - x0) / 30.44 / months + 1) / 2) : INSET
  if (!first.length || !second.length) height = Math.floor(height * 3 / 2)
  let y = 0, body = '', p = null
  for (const [lines, all, start] of [[true, first, 0], [false, second, first.length]]) {
    const rows = all.map(([c], k) => [c, cut[start + k]]).filter(([, f]) => f.length)
    if (!rows.length) continue
    const label = lines ? step[0].basis || '값' : dd.QOQ
    p = new Panel(x0, x1, left, right, y + 24, y + 24 + height, valueRange(rows.map(([, f]) => f), !lines), inset)
    body += text(left, y + 13, label + (lines ? ` (${step[0].unit})` : ' (%)'), { size: 12, weight: 600 }) + p.grid(5)
    const color = c => dd.COUNTRY_COLORS[c] ?? '#666666', name = { size: 12, fill: INK, weight: 600 }
    if (lines) {
      body += rows.map(([c, f]) => p.line(f, color(c))).join('')
      const ends = rows.map(([c, f]) => [p.y(f.at(-1).값), c]).sort((a, b) => a[0] - b[0] || (a[1] < b[1] ? -1 : 1))
      ends.forEach((e, k) => { if (k) e[0] = Math.max(e[0], ends[k - 1][0] + 15) })
      body += ends.map(([a, c]) => text(right + 4, a + 4, c, name)).join('')
    } else {
      body += p.grouped(rows.map(([c, f]) => [color(c), f]), months)
        // 막대는 놓인 순서대로 이름을 적는다
        + rows.map(([c], k) => `<rect x="${right + 6}" y="${one(p.top + k * 18)}" width="10" height="10" fill="${color(c)}"/>`
          + text(right + 20, p.top + 9 + k * 18, c, name)).join('')
    }
    groups.push(...rows.map(([c, f]) => [`${c} ${label}`.trim(), f]))
    y = p.bottom + 20
  }
  body += timeAxis(p, x1, y + 4)
  return svg(w, y + 12, body, hoverPoints(p, groups), title, note)
}
