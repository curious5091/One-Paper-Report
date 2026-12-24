// 인쇄용 리포트(A4 세로 3쪽)의 HTML
import * as dd from './data.js'
import { esc } from './charts.js'

const COLORS = {
  한국: '#f9f9f9', 미국: '#e6f0ff', 중국: '#ffe6e6', 일본: '#f3e6ff', 유로존: '#e6ffe6',
  베트남: '#fff7e6', 인도: '#fff7e6', 인도네시아: '#fff7e6', 폴란드: '#fff7e6',
}
const ANNUAL = 'GDP(연간)', QUARTER = 'GDP(분기)'

const page = now => `
    <html><head><style>
    @page { size: A4 portrait; margin: 12mm 6mm 6mm 6mm; }
    body { font-family: "Malgun Gothic"; font-size: 10pt; color: #000; -webkit-print-color-adjust: exact; }

    /* [간격 조정] 테이블 자체의 하단 마진 축소 */
    table { border-collapse: collapse; width: 100%; margin-bottom: 6px; page-break-inside: avoid; }
    th, td { border: 1px solid black; padding: 1px 2px; font-size: 8pt; text-align: center; color: #000; }

    /* [간격 조정] 국가명 h3 타이틀의 상하 마진 여백을 슬림하게 축소 */
    h3 { margin: 2px 0 6px 0; font-size: 15pt; font-weight: bold; border-left: 6px solid #222; padding-left: 12px; }

    .print-button-container { text-align: left; margin-bottom: 25px; }
    .print-button { padding: 8px 16px; font-weight: bold; cursor: pointer; border: 2px solid #333; background: #fff; border-radius: 4px; }
    @media print { .print-button-container { display: none !important; } }
    </style></head><body>

    <div class="print-button-container">
        <button class="print-button" onclick="window.print()">🖨️ 인쇄 또는 PDF 저장</button>
    </div>

    <!-- 인쇄용 고해상도 헤더 영역 -->
    <div style="display: flex; align-items: center; justify-content: space-between; border-bottom: 2px solid #000; padding-bottom: 12px; margin-bottom: 35px;">
        <div style="display: flex; align-items: center; gap: 14px;">
            <img src="ibk_eri_oper.png" style="height:45px;" />
            <div>
                <div style="font-size:20pt; font-weight: bold; color:#000; letter-spacing: -0.5px;">One Page Economic Report - IBK ERI</div>
                <div style="font-size:9pt; color:#444; margin-top: 4px;">기준일시: ${now}</div>
            </div>
        </div>
        <div style="text-align: center; min-width: 80px;">
            <img src="QR_ibk_eri_bot.png" style="height: 70px; width: 70px; display: block; margin: 0 auto; border: 1px solid #ccc; padding: 2px; background: #fff;" />
            <span style="font-size: 7.5pt; color: #000; display: block; margin-top: 3px; font-weight: bold;">모바일 봇</span>
        </div>
    </div>
    `

/** Map('국가|지표' → [{basis, values: Map(시점 → 값)}]). 시트 원래 기준과 다른 쪽만 담는다. */
function otherBasis(book, table) {
  const out = new Map()
  for (const [key, { base, indicator }] of table) {
    const s = book.get(key)
    if (!s || indicator === ANNUAL) continue
    out.set(key, [[s.main, s.basis], [s.sub, s.subBasis]].filter(([frame, basis]) => frame && basis && basis !== base)
      .map(([frame, basis]) => ({ basis: basis + (s.converted ? ' 환산' : ''), values: new Map(frame.map(r => [r.시점, dd.fmt(indicator, r.값)])) })))
  }
  return out
}

/** rows는 정리한 시트 자료, book은 data.js의 build 결과, now는 표시할 기준일시. */
export function build(rows, book, now) {
  const usual = dd.primary(rows), key = r => `${r.국가}|${r.지표}`, known = new Set(usual.map(key))
  // Database에 없고 자동수집에만 있는 지표(천연가스 비축률)
  const all = [...usual, ...[...book.values()].filter(s => !known.has(s.key)).flatMap(s => s.main)]
  // 국가·지표마다 {값, 단위, 기준점}. 분기 성장률은 8개, 다른 분기·연간은 4개, 나머지는 12개까지 적는다
  const table = new Map([...dd.groupBy(all, key)].sort(dd.by(([, g]) => g[0].지표)).map(([k, g]) => {
    const { 국가, 지표, 빈도 } = g[0], n = 지표 === QUARTER ? 8 : ['연도', '분기'].includes(빈도) ? 4 : 12
    const recent = [...g].sort((a, b) => b.기준시점 - a.기준시점).slice(0, n)
    const values = new Map(recent.map(r => [r.시점, dd.commas(dd.fixed(r.값, 지표 === '기준금리' ? 2 : 1))]))
    return [k, { country: 국가, indicator: 지표, unit: recent[0].단위, base: recent[0].기준점, values }]
  }))
  // 같은 지표의 다른 기준(대부분 전기비, 미국은 전동비)을 원래 행 바로 아래에 붙인다
  const others = otherBasis(book, table)
  const countries = dd.inOrder([...table.values()].map(t => t.country), dd.COUNTRY_ORDER)
  const cells = (values, periods) => periods.map(p => `<td>${values?.get(p) ?? ''}</td>`).join('')
  const headers = periods => periods.map(p => `<th style="white-space: nowrap;">${p}</th>`).join('')
  const lastOf = (texts, n) => dd.unique(texts).sort().slice(-n)
  const broken = '<div style="page-break-before: always;"></div>', breaks = new Set()
  let html = page(now)

  countries.forEach((country, printed) => {
    const second = ['중국', '일본', '유로존'].includes(country), group = second ? 2 : ['한국', '미국'].includes(country) ? 1 : 3
    if (group > 1 && !breaks.has(group) && printed) {
      html += broken
      breaks.add(group)
    }
    html += `<div style="background-color:${COLORS[country] ?? '#ffffff'}; padding: 5px 12px; margin-bottom:16px; border:1px solid #ddd; page-break-inside: avoid;"><h3>${esc(country)}</h3>`

    const annual = table.get(`${country}|${ANNUAL}`), quarter = table.get(`${country}|${QUARTER}`)
    if (annual || quarter) {
      const py = annual ? lastOf([...annual.values.keys()], 4) : [], pq = quarter ? lastOf([...quarter.values.keys()], 8) : []
      const lines = new Map(), put = (basis, k, values) => { // 기준 → [연간 값, 분기 값]
        if (!lines.has(basis)) lines.set(basis, [])
        lines.get(basis)[k] = values
      }
      if (annual) put(dd.growthKind(annual.base) || dd.YOY, 0, annual.values)
      if (quarter) put(dd.growthKind(quarter.base) || dd.YOY, 1, quarter.values)
      for (const { basis, values } of others.get(`${country}|${QUARTER}`) ?? []) put(basis, 1, values)
      html += '<table><tr><th style="width:110px;" rowspan="2">기준</th>'
      if (py.length) html += `<th colspan="${py.length}"><b>GDP(연간)</b> (${esc(annual.unit)})</th>`
      if (pq.length) html += `<th colspan="${pq.length}"><b>GDP(분기)</b> (${esc(quarter.unit)})</th>`
      html += `</tr><tr>${headers([...py, ...pq])}</tr>`
      for (const [basis, [y, q]] of [...lines].sort((a, b) => (a[0] !== dd.YOY) - (b[0] !== dd.YOY))) { // 전동비 행이 먼저 온다
        html += `<tr><td style="text-align:left; padding-left:5px;"><b>${basis}</b></td>${cells(y, py)}${cells(q, pq)}</tr>`
      }
      html += '</table>'
    }

    const rest = [...table].filter(([, t]) => t.country === country && ![ANNUAL, QUARTER].includes(t.indicator))
    if (rest.length) {
      const periods = lastOf(rest.flatMap(([, t]) => [...t.values.keys()]), 12)
      const rank = i => { const k = dd.INDICATOR_ORDER.indexOf(i); return k < 0 ? 99 : k }
      html += `<table><tr><th style="width:110px;">지표명</th>${headers(periods)}</tr>`
      for (const [k, t] of rest.sort((a, b) => rank(a[1].indicator) - rank(b[1].indicator))) {
        const base = t.indicator !== '기준금리' && t.base && t.base !== '-' ? `, ${esc(t.base)}` : ''
        html += `<tr><td style="text-align:left; padding-left:5px; white-space: nowrap;"><b>${esc(t.indicator)}</b> <span style="font-size:7pt;">(${esc(t.unit)}${base})</span></td>${cells(t.values, periods)}</tr>`
        const extra = (others.get(k) ?? []).map(({ basis, values }) => [`%, ${basis}`, values]), versus = book.get(k)?.versus
        if (versus) extra.push(['%p, 전년동월대비', new Map(versus.map(r => [r.시점, dd.fmt(t.indicator, r.값)]))])
        for (const [text, values] of extra) {
          html += `<tr><td style="text-align:left; padding-left:16px;"><span style="font-size:7pt;">${text}</span></td>${cells(values, periods)}</tr>`
        }
      }
      html += '</table>'
    }
    html += '</div>'
  })

  html += '<div style="font-size:7.5pt; color:#444;">들여 쓴 행은 같은 지표의 다른 기준입니다. 한국은행 ECOS와 Eurostat에서 자동수집하며, 미국 수출·수입은 금액을 증가율로 환산했습니다.'
  if ([...table.values()].some(t => t.indicator === dd.GAS)) {
    html += ' EU 천연가스 비축률은 월말 값(이번 달은 최근 집계일 값, 전년동월대비는 1년 전 같은 날과의 차이)이며 출처는 GIE AGSI입니다.'
  }
  return html + '</div></body></html>'
}
