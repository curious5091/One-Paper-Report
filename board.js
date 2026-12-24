// 화면 한 장을 그리고, 누르기·말풍선·가져가기·즐겨찾기를 처리한다. 화면 내용은 모두 파이썬이 만든 HTML이다.
const FAVORITES = 'ibk-eri-favorites'

function favorites() {
  try { return JSON.parse(localStorage.getItem(FAVORITES)) || [] } catch { return [] }
}

function showFavorites(root) {
  const keys = favorites()
  root.querySelectorAll('[data-fav]').forEach(e => { e.hidden = !keys.includes(e.dataset.fav) })
  const empty = root.querySelector('#fav-empty')
  if (empty) empty.hidden = keys.some(k => root.querySelector(`[data-fav="${CSS.escape(k)}"]`))
  root.querySelectorAll('[data-star]').forEach(e => {
    const on = keys.includes(e.dataset.star)
    e.classList.toggle('on', on)
    e.textContent = on ? '담음' : '담기'
    e.setAttribute('aria-pressed', on)
  })
}

function say(button, text) {
  const before = button.dataset.label || button.textContent
  button.dataset.label = before
  button.textContent = text
  clearTimeout(button.timer)
  button.timer = setTimeout(() => { button.textContent = before }, 1600)
}

async function copy(button, items) {
  try {
    await navigator.clipboard.write([new ClipboardItem(items)])
    say(button, '복사됨')
  } catch {
    say(button, '복사할 수 없음')
  }
}

function copyTable(button, box) {
  const table = box.querySelector('table.copy').cloneNode(true)
  table.hidden = false
  const lines = [table.caption.textContent, ...[...table.rows].map(r => [...r.cells].map(c => c.textContent).join('\t'))]
  copy(button, {
    'text/html': new Blob([table.outerHTML], { type: 'text/html' }),
    'text/plain': new Blob([lines.join('\n')], { type: 'text/plain' }),
  })
}

function download(blob, name) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = name.replace(/[\\/:*?"<>|]/g, ' ')
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 10000)
}

function wrap(ctx, text, width) {
  const lines = ['']
  for (const word of text.split(' ')) {
    const next = (lines.at(-1) + ' ' + word).trim()
    if (ctx.measureText(next).width > width && lines.at(-1)) lines.push(word)
    else lines[lines.length - 1] = next
  }
  return lines
}

// 패널 안의 그래프를 한 장의 PNG로 모은다. 제목과 출처도 함께 넣는다.
async function savePng(button, box) {
  const charts = [...box.querySelectorAll('svg.chart')].filter(s => !s.closest('[hidden]'))
  if (!charts.length) return say(button, '그래프 없음')
  const font = getComputedStyle(box).fontFamily
  const w = Math.max(...charts.map(s => +s.dataset.w)), h = Math.max(...charts.map(s => +s.dataset.h))
  const cols = Math.min(3, charts.length), gap = 24, scale = 2, single = charts.length === 1
  const width = cols * w + (cols + 1) * gap
  const canvas = document.createElement('canvas'), ctx = canvas.getContext('2d')
  ctx.font = `12px ${font}`
  const note = wrap(ctx, charts[0].dataset.note, width - 2 * gap)
  const rows = Math.ceil(charts.length / cols), cell = h + (single ? 0 : 28) + gap
  canvas.width = width * scale
  canvas.height = (56 + rows * cell + note.length * 17 + 14) * scale
  ctx.scale(scale, scale)
  ctx.fillStyle = '#fff'
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  ctx.fillStyle = '#14233b'
  ctx.font = `700 18px ${font}`
  const title = box.querySelector('[data-name]').dataset.name
  ctx.fillText(title, gap, 34)
  await Promise.all(charts.map(async (svg, n) => {
    const image = new Image(), copy = svg.cloneNode(true)
    copy.querySelectorAll('.cursor').forEach(e => e.remove())
    copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg')
    copy.setAttribute('width', svg.dataset.w * scale)
    copy.setAttribute('height', svg.dataset.h * scale)
    copy.setAttribute('font-family', font)
    image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(copy))
    await image.decode()
    const x = gap + (n % cols) * (w + gap), y = 56 + Math.floor(n / cols) * cell
    if (!single) {
      ctx.font = `700 14px ${font}`
      ctx.fillText(svg.dataset.title, x, y + 14)
    }
    ctx.drawImage(image, x, y + (single ? 0 : 28), +svg.dataset.w, +svg.dataset.h)
  }))
  ctx.fillStyle = '#55637a'
  ctx.font = `12px ${font}`
  note.forEach((line, n) => ctx.fillText(line, gap, 56 + rows * cell + 8 + n * 17))
  download(await new Promise(done => canvas.toBlob(done)), title + '.png')
  say(button, '저장됨')
}

function hover(root, tip) {
  root.querySelectorAll('svg.chart').forEach(svg => {
    const points = JSON.parse(svg.dataset.points)
    if (!points.length) return
    const line = document.createElementNS('http://www.w3.org/2000/svg', 'line')
    line.setAttribute('class', 'cursor')
    line.setAttribute('y1', 18)
    line.setAttribute('y2', svg.dataset.h - 18)
    line.setAttribute('stroke', '#14233b')
    line.setAttribute('stroke-opacity', .45)
    line.setAttribute('visibility', 'hidden')
    svg.append(line)
    const hide = () => { tip.hidden = true; line.setAttribute('visibility', 'hidden') }
    svg.onpointermove = svg.onpointerdown = e => {
      const box = svg.getBoundingClientRect()
      const x = (e.clientX - box.left) / box.width * svg.dataset.w
      const near = points.reduce((a, b) => Math.abs(b[0] - x) < Math.abs(a[0] - x) ? b : a)
      line.setAttribute('x1', near[0])
      line.setAttribute('x2', near[0])
      line.setAttribute('visibility', 'visible')
      tip.replaceChildren(near[1])
      for (const [name, value] of near[2]) {
        const row = document.createElement('div'), b = document.createElement('b')
        b.textContent = value
        row.append(b, name)
        tip.append(row)
      }
      tip.hidden = false
      const left = e.clientX + 16 + tip.offsetWidth > innerWidth ? e.clientX - 16 - tip.offsetWidth : e.clientX + 16
      tip.style.left = Math.max(4, left) + 'px'
      tip.style.top = Math.min(e.clientY + 12, innerHeight - tip.offsetHeight - 6) + 'px'
    }
    svg.onpointerleave = hide
  })
}

// 격자 한 칸에서 전체·전동비·전기비 가운데 하나만 보인다.
function pick(card, mode) {
  card.querySelectorAll('[data-pane]').forEach(e => { e.hidden = !e.dataset.pane.split(' ').includes(mode) })
  card.querySelectorAll('[data-pick]').forEach(e => {
    const on = e.dataset.pick === mode
    e.classList.toggle('on', on)
    e.setAttribute('aria-pressed', on)
  })
}

export default function (component) {
  const { parentElement, data, setTriggerValue } = component
  const root = parentElement.querySelector('.root')
  if (root.shown === data.html) return
  const focused = parentElement.activeElement?.dataset?.go ?? root.getRootNode().activeElement?.dataset?.go
  const menu = root.querySelector('.menu.on')?.dataset.go.split('&')[0]
  root.innerHTML = data.html
  root.shown = data.html
  // 칸마다 고른 보기는 기간을 바꿔도 남기고, 상단에서 전체를 바꾸면 지운다
  const all = root.querySelector('[data-all].on')?.dataset.all
  if (all !== undefined && all !== root.all) { root.all = all; root.picked = {} }
  root.picked ??= {}
  root.querySelectorAll('[data-card]').forEach(c => { if (root.picked[c.dataset.card]) pick(c, root.picked[c.dataset.card]) })
  const tip = document.createElement('div')
  tip.className = 'tip'
  tip.hidden = true
  root.append(tip)
  if (focused) root.querySelector(`[data-go="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true })
  if (menu && menu !== root.querySelector('.menu.on')?.dataset.go.split('&')[0]) root.scrollIntoView()

  root.onclick = e => {
    const button = e.target.closest('button')
    if (!button || button.disabled) return
    const box = button.closest('.take'), { go, star } = button.dataset
    if (button.dataset.pick) {
      const card = button.closest('[data-card]')
      root.picked[card.dataset.card] = button.dataset.pick
      return pick(card, button.dataset.pick)
    }
    if (button.dataset.all !== undefined) {
      root.picked = {}
      root.querySelectorAll('[data-card]').forEach(c => pick(c, button.dataset.all || 'all'))
    }
    if (go) return setTriggerValue('go', go)
    if (star) {
      const keys = favorites()
      try {
        localStorage.setItem(FAVORITES, JSON.stringify(keys.includes(star) ? keys.filter(k => k !== star) : [...keys, star]))
      } catch {
        return say(button, '저장할 수 없음')
      }
      return showFavorites(root)
    }
    switch (button.dataset.do) {
      case 'copy': return copyTable(button, box)
      case 'png': return savePng(button, box).catch(() => say(button, '저장할 수 없음'))
      case 'xlsx':
        download(new Blob([Uint8Array.from(atob(button.dataset.file), c => c.charCodeAt(0))],
          { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }), button.dataset.name + '.xlsx')
        return say(button, '저장됨')
      case 'link': {
        const current = root.querySelector('[data-here]').dataset.here
        return copy(button, { 'text/plain': new Blob([location.origin + location.pathname + '?' + current], { type: 'text/plain' }) })
      }
    }
  }
  const find = root.querySelector('#find')
  const seek = () => {
    const options = [...root.querySelectorAll('#find-list option')].map(o => o.value)
    const text = find.value.trim().toLowerCase()
    const hit = text && (options.find(o => o.toLowerCase() === text) || options.find(o => text.split(/\s+/).every(w => o.toLowerCase().includes(w))))
    return hit && 'view=board&cell=' + encodeURIComponent(hit.replace(' ', '|'))
  }
  find.onchange = () => { const go = seek(); if (go) setTriggerValue('go', go); else if (find.value) { find.value = ''; find.placeholder = '찾는 지표가 없습니다' } }
  showFavorites(root)
  hover(root, tip)
}
