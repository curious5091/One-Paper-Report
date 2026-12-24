// 화면의 표와 그래프를 담은 엑셀 파일. 그래프는 엑셀에서 고칠 수 있는 차트다. 외부 도구 없이 파일 형식(OOXML)을 직접 쓴다.
import * as dd from './data.js'
import { BAR, GRID, INK, MAIN, MUTED } from './charts.js'

const BESIDE = 2 // 차트가 이보다 많으면 표 옆이 아니라 '그래프' 시트에 모은다
const DATA = '그래프 자료'
const annualizedOrQoq = basis => basis === dd.QOQ || basis === dd.ANNUALIZED

function number(text) {
  const t = String(text).replaceAll(',', '').replaceAll('−', '-').trim()
  return t !== '' && Number.isFinite(Number(t)) ? Number(t) : null
}

/**
 * 그릴 차트 목록 [{name, kind, series: [{label, color, rows}]}]. 전동비와 원래 값은 선, 전기비는 막대다.
 * together면 여러 나라를 한 차트에 겹친다.
 */
export function plan(items, years, together = false) {
  const each = [], shared = new Map()
  for (const s of items) {
    for (const [frame, basis] of [[s.main, s.basis], [s.sub, s.subBasis]]) {
      if (!frame) continue
      const kind = annualizedOrQoq(basis) ? 'column' : 'line'
      const rows = dd.timeline(dd.lastYears(frame, s.indicator === 'GDP(연간)' ? null : years))
      const what = [s.indicator, basis].filter(Boolean).join(' '), label = `${what} (${kind === 'column' ? '%' : s.unit})`
      each.push({ name: `${s.country} ${label}`, group: `${s.country} ${s.indicator}`, kind, series: [{ label: basis || s.indicator, color: kind === 'column' ? BAR : MAIN, rows }] })
      if (basis === dd.ANNUALIZED) continue // 전기비연율은 계산 방식이 달라 다른 나라와 겹치지 않는다
      if (!shared.has(label)) shared.set(label, { name: label, group: s.indicator, kind, series: [] })
      shared.get(label).series.push({ label: s.country, color: dd.COUNTRY_COLORS[s.country] ?? '#666666', rows })
    }
  }
  return together ? [...shared.values()] : each
}

// --- 시트 ---
const HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
const MAIN_NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main', R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
const C = 'http://schemas.openxmlformats.org/drawingml/2006/chart', A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
// eslint-disable-next-line no-control-regex
const xml = v => String(v).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

function letters(k) {
  let out = ''
  for (k += 1; k > 0; k = Math.floor((k - 1) / 26)) out = String.fromCharCode(65 + (k - 1) % 26) + out
  return out
}

class Sheet {
  cells = new Map() // 줄 번호 → Map(칸 번호 → XML)
  widths = []
  constructor(name, grid = true) { Object.assign(this, { name, grid }) }
  put(row, column, value, bold = false) {
    if (!this.cells.has(row)) this.cells.set(row, new Map())
    const at = `r="${letters(column)}${row + 1}"${bold ? ' s="1"' : ''}`
    this.cells.get(row).set(column, typeof value === 'number' ? `<c ${at}><v>${value}</v></c>`
      : `<c ${at} t="inlineStr"><is><t xml:space="preserve">${xml(value)}</t></is></c>`)
  }
  xml(first, drawing) {
    const sort = map => [...map].sort((a, b) => a[0] - b[0])
    const rows = sort(this.cells).map(([r, cells]) => `<row r="${r + 1}">${sort(cells).map(([, c]) => c).join('')}</row>`).join('')
    const cols = this.widths.map(([from, to, w]) => `<col min="${from + 1}" max="${to + 1}" width="${w + .7109375}" customWidth="1"/>`).join('')
    return `${HEAD}<worksheet xmlns="${MAIN_NS}" xmlns:r="${R}"><sheetViews><sheetView${this.grid ? '' : ' showGridLines="0"'}${first ? ' tabSelected="1"' : ''} workbookViewId="0"/></sheetViews>`
      + `<sheetFormatPr defaultRowHeight="15"/>${cols && `<cols>${cols}</cols>`}<sheetData>${rows}</sheetData>`
      + `<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>${drawing ? '<drawing r:id="rId1"/>' : ''}</worksheet>`
  }
}

/** '자료' 시트에 표를, 차트가 있으면 그래프와 그 자료를 함께 담은 {파일 경로: 내용}. */
export function parts({ title, head, rows, note, drawn }) {
  const sheet = new Sheet('자료'), sheets = [sheet], charts = []
  sheet.put(0, 0, title, true)
  sheet.put(1, 0, note)
  head.forEach((h, k) => sheet.put(3, k, h, true))
  rows.forEach((row, n) => row.forEach((v, k) => sheet.put(4 + n, k, number(v) ?? v)))
  sheet.widths.push([0, head.length, 16])
  let board = null, place = []
  if (drawn.length) {
    const beside = drawn.length <= BESIDE
    board = beside ? sheet : new Sheet('그래프', false)
    if (!beside) {
      sheets.push(board)
      board.put(0, 0, title, true)
      board.put(1, 0, `${note} 차트마다 눈금이 다릅니다.`)
    }
    const data = new Sheet(DATA)
    sheets.push(data)
    data.put(0, 0, '그래프가 읽는 자료입니다. 값을 고치면 그래프도 바뀝니다.', true)
    place = places(drawn, head.length + 1, beside)
    let column = 0
    drawn.forEach((c, n) => {
      charts.push(chart(data, column, c, n + 1))
      column += c.series.length + 2
    })
  }
  const files = {}, type = (path, t) => `<Override PartName="/${path}" ContentType="application/vnd.openxmlformats-officedocument.${t}+xml"/>`
  const link = (id, t, target) => `<Relationship Id="rId${id}" Type="${R}/${t}" Target="${target}"/>`
  const links = list => `${HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${list.join('')}</Relationships>`
  files['[Content_Types].xml'] = `${HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>`
    + type('xl/workbook.xml', 'spreadsheetml.sheet.main') + type('xl/styles.xml', 'spreadsheetml.styles')
    + sheets.map((_, n) => type(`xl/worksheets/sheet${n + 1}.xml`, 'spreadsheetml.worksheet')).join('')
    + charts.map((_, n) => type(`xl/charts/chart${n + 1}.xml`, 'drawingml.chart')).join('')
    + (charts.length ? type('xl/drawings/drawing1.xml', 'drawing') : '') + '</Types>'
  files['_rels/.rels'] = links([link(1, 'officeDocument', 'xl/workbook.xml')])
  files['xl/workbook.xml'] = `${HEAD}<workbook xmlns="${MAIN_NS}" xmlns:r="${R}"><bookViews><workbookView/></bookViews><sheets>`
    + sheets.map((s, n) => `<sheet name="${s.name}" sheetId="${n + 1}" r:id="rId${n + 1}"/>`).join('') + '</sheets></workbook>'
  files['xl/_rels/workbook.xml.rels'] = links([...sheets.map((_, n) => link(n + 1, 'worksheet', `worksheets/sheet${n + 1}.xml`)), link(sheets.length + 1, 'styles', 'styles.xml')])
  files['xl/styles.xml'] = `${HEAD}<styleSheet xmlns="${MAIN_NS}"><fonts count="2"><font><sz val="11"/><name val="맑은 고딕"/><family val="2"/></font><font><b/><sz val="11"/><name val="맑은 고딕"/><family val="2"/></font></fonts>`
    + '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    + '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
    + '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'
  sheets.forEach((s, n) => {
    files[`xl/worksheets/sheet${n + 1}.xml`] = s.xml(n === 0, s === board)
    if (s === board) files[`xl/worksheets/_rels/sheet${n + 1}.xml.rels`] = links([link(1, 'drawing', '../drawings/drawing1.xml')])
  })
  if (charts.length) {
    files['xl/drawings/drawing1.xml'] = drawing(place)
    files['xl/drawings/_rels/drawing1.xml.rels'] = links(charts.map((_, n) => link(n + 1, 'chart', `../charts/chart${n + 1}.xml`)))
    charts.forEach((c, n) => { files[`xl/charts/chart${n + 1}.xml`] = c })
  }
  return files
}

/** 차트를 놓을 칸. 표 옆에는 위아래로, '그래프' 시트에는 한 지표를 한 줄에, 선은 왼쪽 막대는 오른쪽에 놓는다. */
function places(charts, left, beside) {
  if (beside) return charts.map((_, n) => [3 + n * 17, left])
  let row = 3 - 17, before = null
  return charts.map(({ group, kind }) => {
    if (group !== before) row += 17
    before = group
    return [row, kind === 'column' ? 9 : 0]
  })
}

const drawing = place => `${HEAD}<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="${A}">`
  + place.map(([row, col], n) => `<xdr:twoCellAnchor editAs="absolute"><xdr:from><xdr:col>${col}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>${row}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from>`
    + `<xdr:to><xdr:col>${col + 8}</xdr:col><xdr:colOff>457200</xdr:colOff><xdr:row>${row + 16}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to>`
    + `<xdr:graphicFrame macro=""><xdr:nvGraphicFramePr><xdr:cNvPr id="${n + 2}" name="Chart ${n + 1}"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr><xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm>`
    + `<a:graphic><a:graphicData uri="${C}"><c:chart xmlns:c="${C}" xmlns:r="${R}" r:id="rId${n + 1}"/></a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor>`).join('') + '</xdr:wsDr>'

// --- 차트 ---
const fill = color => `<a:solidFill><a:srgbClr val="${color.slice(1).toUpperCase()}"/></a:solidFill>`
const defaults = (size, color) => `<a:pPr><a:defRPr sz="${size}" baseline="0">${fill(color)}</a:defRPr></a:pPr>`
const cache = values => `<c:ptCount val="${values.length}"/>` + values.map((v, n) => v === null ? '' : `<c:pt idx="${n}"><c:v>${xml(v)}</c:v></c:pt>`).join('')

/** '그래프 자료' 시트에 시간순으로 적고, 그 칸을 읽는 차트를 만든다. */
function chart(data, column, { name, kind, series }, id) {
  const days = new Map(series.flatMap(s => s.rows.map(r => [r.기준시점, r.시점]))), order = [...days.keys()].sort((a, b) => a - b)
  data.put(2, column, name)
  data.put(3, column, '기준시점')
  order.forEach((d, n) => data.put(4 + n, column, days.get(d)))
  data.widths.push([column, column, 12])
  const last = 4 + order.length, range = k => `'${DATA}'!$${letters(k)}$5:$${letters(k)}$${last}`
  const line = kind === 'line', axis = `50${String(id).padStart(2, '0')}000`
  const body = series.map(({ label, color, rows }, n) => {
    const k = column + 1 + n, at = new Map(rows.map(r => [r.기준시점, r.그림값 === null ? null : number(dd.fmt(r.지표, r.그림값))]))
    const values = order.map(d => at.get(d) ?? null)
    data.put(3, k, label)
    values.forEach((v, row) => { if (v !== null) data.put(4 + row, k, v) })
    const look = line ? `<c:spPr><a:ln w="25400">${fill(color)}</a:ln></c:spPr><c:marker><c:symbol val="circle"/><c:size val="3"/><c:spPr>${fill(color)}<a:ln>${fill(color)}</a:ln></c:spPr></c:marker>`
      : `<c:spPr>${fill(color)}<a:ln><a:noFill/></a:ln></c:spPr>`
    return `<c:ser><c:idx val="${n}"/><c:order val="${n}"/><c:tx><c:strRef><c:f>'${DATA}'!$${letters(k)}$4</c:f><c:strCache>${cache([label])}</c:strCache></c:strRef></c:tx>${look}`
      + `<c:cat><c:strRef><c:f>${range(column)}</c:f><c:strCache>${cache(order.map(d => days.get(d)))}</c:strCache></c:strRef></c:cat>`
      + `<c:val><c:numRef><c:f>${range(k)}</c:f><c:numCache><c:formatCode>General</c:formatCode>${cache(values)}</c:numCache></c:numRef></c:val></c:ser>`
  }).join('')
  const axes = `<c:axId val="${axis}1"/><c:axId val="${axis}2"/>`, skip = Math.max(1, Math.ceil(order.length / 8))
  const plot = line ? `<c:lineChart><c:grouping val="standard"/>${body}<c:marker val="1"/>${axes}</c:lineChart>`
    : `<c:barChart><c:barDir val="col"/><c:grouping val="clustered"/>${body}<c:gapWidth val="50"/>${axes}</c:barChart>`
  const font = `<c:txPr><a:bodyPr/><a:lstStyle/><a:p>${defaults(900, MUTED)}<a:endParaRPr lang="en-US"/></a:p></c:txPr>`
  const low = floor(kind, series)
  return `${HEAD}<c:chartSpace xmlns:c="${C}" xmlns:a="${A}" xmlns:r="${R}"><c:lang val="en-US"/><c:chart><c:title><c:tx><c:rich><a:bodyPr/><a:lstStyle/><a:p>${defaults(1200, INK)}`
    + `<a:r><a:rPr lang="en-US" sz="1200" baseline="0">${fill(INK)}</a:rPr><a:t>${xml(name)}</a:t></a:r></a:p></c:rich></c:tx><c:layout/></c:title><c:plotArea><c:layout/>${plot}`
    + `<c:catAx><c:axId val="${axis}1"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:axPos val="b"/><c:tickLblPos val="low"/><c:spPr><a:ln>${fill('#9aa7ba')}</a:ln></c:spPr>${font}`
    + `<c:crossAx val="${axis}2"/><c:crosses val="autoZero"/><c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/><c:tickLblSkip val="${skip}"/><c:tickMarkSkip val="${skip}"/></c:catAx>`
    + `<c:valAx><c:axId val="${axis}2"/><c:scaling><c:orientation val="minMax"/>${low === null ? '' : `<c:min val="${low}"/>`}</c:scaling><c:axPos val="l"/><c:majorGridlines><c:spPr><a:ln>${fill(GRID)}</a:ln></c:spPr></c:majorGridlines>`
    + `<c:numFmt formatCode="General" sourceLinked="1"/><c:tickLblPos val="nextTo"/><c:spPr><a:ln><a:noFill/></a:ln></c:spPr>${font}<c:crossAx val="${axis}1"/><c:crosses val="autoZero"/><c:crossBetween val="between"/></c:valAx></c:plotArea>`
    + `${series.length > 1 ? '<c:legend><c:legendPos val="b"/><c:layout/></c:legend>' : ''}<c:plotVisOnly val="1"/></c:chart>`
    + '<c:printSettings><c:headerFooter/><c:pageMargins b="0.75" l="0.7" r="0.7" t="0.75" header="0.3" footer="0.3"/><c:pageSetup/></c:printSettings></c:chartSpace>'
}

/** 금리나 실업률처럼 0에서 먼 선은 눈금을 0부터 두지 않아야 움직임이 보인다. */
function floor(kind, series) {
  const values = series.flatMap(s => s.rows.map(r => r.값)).filter(v => v !== null), low = Math.min(...values), span = Math.max(...values) - low
  return kind === 'line' && span > 0 && span < low ? Math.floor((low - span * .2) * 2) / 2 : null
}

// --- 압축 파일(ZIP, 압축 없이 묶기만 한다) ---
const CRC = Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n })
function crc32(bytes) {
  let c = ~0
  for (const b of bytes) c = CRC[(c ^ b) & 255] ^ (c >>> 8)
  return ~c >>> 0
}

export function workbook(spec) {
  const text = new TextEncoder(), out = [], index = []
  let offset = 0, indexSize = 0
  const write = (list, fields) => {
    const view = new DataView(new ArrayBuffer(fields.reduce((n, [size]) => n + size, 0)))
    fields.reduce((at, [size, v]) => { size === 2 ? view.setUint16(at, v, true) : view.setUint32(at, v, true); return at + size }, 0)
    list.push(new Uint8Array(view.buffer))
    return view.byteLength
  }
  const files = Object.entries(parts(spec))
  for (const [path, content] of files) {
    const name = text.encode(path), bytes = text.encode(content)
    // 버전 20, UTF-8 이름, 압축 없음, 1980-01-01, 크기와 이름 길이
    const common = [[2, 20], [2, 0x800], [2, 0], [2, 0], [2, 0x21], [4, crc32(bytes)], [4, bytes.length], [4, bytes.length], [2, name.length], [2, 0]]
    indexSize += write(index, [[4, 0x02014b50], [2, 20], ...common, [2, 0], [2, 0], [2, 0], [4, 0], [4, offset]]) + name.length
    index.push(name)
    offset += write(out, [[4, 0x04034b50], ...common]) + name.length + bytes.length
    out.push(name, bytes)
  }
  const end = []
  write(end, [[4, 0x06054b50], [2, 0], [2, 0], [2, files.length], [2, files.length], [4, indexSize], [4, offset], [2, 0]])
  return new Blob([...out, ...index, ...end], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
}
