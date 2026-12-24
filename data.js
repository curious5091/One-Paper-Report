// 시트 자료를 정리하고 전동비·전기비를 묶는다. 화면과 상관없는 계산만 둔다. 날짜는 1970-01-01부터의 날수로 다룬다.
export const COUNTRY_ORDER = ['한국', '미국', '중국', '일본', '유로존', '베트남', '인도', '인도네시아', '폴란드']
// 정해진 표시 순서. 화면과 리포트가 모두 따른다. 여기에 없는 지표는 맨 뒤에 온다.
export const INDICATOR_ORDER = [
  'GDP(연간)', 'GDP(분기)', '기준금리', 'PCE', 'CPI', 'PPI', '실업률', '무역수지', '수출', '수입',
  '소매판매', '산업생산', '건설투자', '설비투자', '부동산투자', '실질임금', 'EU 천연가스 비축률', '단칸',
]
export const GAS = 'EU 천연가스 비축률'
const GAS_YOY = `${GAS} 전년동월대비` // 따로 보이지 않고 비축률에 붙인다
export const YOY = '전동비', QOQ = '전기비', ANNUALIZED = '전기비연율'

// 나라별 고정 색. 한국은 먹색, 나머지는 색각 이상 구분 검사를 통과한 순서
export const COUNTRY_COLORS = {
  한국: '#222222', 미국: '#257de0', 중국: '#f47230', 일본: '#00b894', 유로존: '#f2a600',
  베트남: '#ee7fac', 인도: '#008a17', 인도네시아: '#6a4ce2', 폴란드: '#ec4647',
}

// --- 날짜 ---
export const day = (y, m, d = 1) => Date.UTC(y, m - 1, d) / 864e5
export function ymd(n) {
  const t = new Date(n * 864e5)
  return [t.getUTCFullYear(), t.getUTCMonth() + 1, t.getUTCDate()]
}
export const pad = n => String(n).padStart(2, '0')
export const iso = n => { const [y, m, d] = ymd(n); return `${y}-${pad(m)}-${pad(d)}` }
/** 1월 31일의 한 달 뒤는 2월 말일이 된다. */
export function addMonths(n, k) {
  const [y, m, d] = ymd(n), total = y * 12 + m - 1 + k
  const year = Math.floor(total / 12), month = total - year * 12 + 1
  return day(year, month, Math.min(d, ymd(day(year, month + 1) - 1)[2]))
}
export const weekday = n => ((n + 3) % 7 + 7) % 7 // 월요일이 0

/** '2026-12-24'를 날수로. 없는 날짜면 null. */
export function toDay(text) {
  const t = /^(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T].*)?$/.exec(text ?? '')
  if (!t) return null
  const n = day(+t[1], +t[2], +t[3]), [y, m, d] = ymd(n)
  return y === +t[1] && m === +t[2] && d === +t[3] ? n : null
}
function toMonth(text) {
  const t = /^(\d{4})-(\d{1,2})(?:-\d{1,2})?$/.exec(text ?? '')
  return t && +t[2] >= 1 && +t[2] <= 12 ? day(+t[1], +t[2]) : null
}

// --- 숫자 ---
/** 소수 d자리 글자. 정확히 가운데인 값은 짝수 쪽으로 맞춘다(시험용 앱과 같은 규칙). */
export function fixed(value, d) {
  const x = Math.abs(value), long = x.toFixed(60), cut = long.length - 60 + d
  let text = x.toFixed(d)
  if (/^50*$/.test(long.slice(cut))) {
    const down = long.slice(0, d ? cut : cut - 1)
    if (Number(down.at(-1)) % 2 === 0) text = down
  }
  return (value < 0 || Object.is(value, -0) ? '-' : '') + text
}
export const round = (value, d = 0) => Number(fixed(value, d)) + 0
export const commas = text => text.replace(/^(-?)(\d+)/, (_, s, n) => s + n.replace(/\B(?=(\d{3})+$)/g, ','))
export const sum = list => list.reduce((a, b) => a + b, 0)
export const by = f => (a, b) => { const x = f(a), y = f(b); return x < y ? -1 : x > y ? 1 : 0 }
export const unique = list => [...new Set(list)]

export function inOrder(items, order) {
  const set = new Set(items.filter(i => i != null))
  return [...order.filter(i => set.has(i)), ...[...set].filter(i => !order.includes(i)).sort()]
}

export function formatPeriod(n, indicator, freq) {
  const [y, m] = ymd(n)
  if (indicator === 'GDP(분기)' || freq === '분기') return `${y} Q${Math.floor((m - 1) / 3) + 1}`
  if (indicator === 'GDP(연간)' || freq === '연도') return `${y}`
  return `${y}-${pad(m)}`
}

/** 가장 많이 쓰인 표기. 모두 비었으면 ''. */
function common(values) {
  const count = new Map()
  for (const v of values) if (v != null) count.set(v, (count.get(v) ?? 0) + 1)
  return [...count].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))[0]?.[0] ?? ''
}

/** 증감률의 종류. 당월, 계절조정, '-'처럼 증감률이 아니면 ''. */
export const growthKind = basis => [YOY, QOQ, ANNUALIZED].includes(basis) ? basis : ''
export const stepMonths = indicator => ({ 'GDP(연간)': 12, 'GDP(분기)': 3 })[indicator] ?? 1

/** 분기는 끝 달, 연간은 12월로 맞춘다. 같은 분기를 다른 달로 적은 행이 섞여도 한 시점에 놓인다. */
function periodEnd(n, months) {
  const [y, m, d] = ymd(n)
  return day(y, Math.ceil(m / months) * months, d)
}

export function groupBy(rows, key) {
  const out = new Map()
  for (const r of rows) {
    const k = key(r)
    out.has(k) ? out.get(k).push(r) : out.set(k, [r])
  }
  return out
}
const keyOf = r => `${r.국가}|${r.지표}`
const sorted = groups => [...groups].sort(by(([, g]) => g[0].국가 + '\0' + g[0].지표))

/**
 * 시트 원본의 글자와 날짜를 정리한다. 수정 발표가 겹친 행도 모두 남긴다.
 * 아직 오지 않은 시점의 행(연도 오타)은 뺀다.
 * 빈도, 단위, 기준점이 비었거나 빈도가 한두 행만 다르면 같은 지표의 나머지 행을 따른다.
 */
export function parse(raw, today) {
  const text = v => (v == null ? '' : String(v)).trim() || null
  const now = day(...ymd(today).slice(0, 2))
  const rows = raw.map(r => ({
    국가: text(r.국가), 지표: text(r.지표), 빈도: text(r.빈도), 단위: text(r.단위), 출처: text(r.출처), 기준점: text(r.기준점),
    값: text(r.값) === null ? NaN : Number(r.값), 기준시점: toMonth(text(r.기준시점)), 발표일: toDay(text(r.발표일)),
  })).filter(r => r.국가 && r.지표 && r.기준시점 !== null && Number.isFinite(r.값) && r.기준시점 <= periodEnd(now, stepMonths(r.지표)))
  for (const g of groupBy(rows, keyOf).values()) {
    const usual = Object.fromEntries(['빈도', '단위', '기준점'].map(k => [k, common(g.map(r => r[k])) || null]))
    for (const r of g) {
      r.빈도 = usual.빈도
      r.단위 ??= usual.단위
      r.기준점 ??= usual.기준점
      r.시점 = formatPeriod(r.기준시점, r.지표, r.빈도)
    }
  }
  return rows.filter(r => !(r.국가 === '일본' && r.지표.includes('단칸'))) // 일본의 '단칸' 지표 제외
}

/**
 * 같은 국가·지표·시점·증감률 종류는 발표일이 가장 늦은 값만 남긴다.
 * 발표일까지 같으면 tie가 'first'면 위쪽 행, 'last'면 아래쪽 행을 쓴다.
 */
export function clean(raw, today, tie = 'first') {
  const seen = new Set(), late = r => r.발표일 ?? -Infinity
  return parse(raw, today).map((r, n) => [r, n])
    .sort(([a, m], [b, n]) => by(r => r.국가)(a, b) || by(r => r.지표)(a, b) || b.기준시점 - a.기준시점
      || by(late)(b, a) || (tie === 'first' ? m - n : n - m))
    .map(([r]) => r)
    .filter(r => {
      const k = [r.국가, r.지표, r.시점, growthKind(r.기준점)].join('|')
      return !seen.has(k) && seen.add(k)
    })
}

/** 국가·지표마다 시트에서 주로 쓰는 기준의 행만. */
export function primary(rows) {
  const usual = new Map([...groupBy(rows, keyOf)].map(([k, g]) => [k, common(g.map(r => growthKind(r.기준점)))]))
  return rows.filter(r => growthKind(r.기준점) === usual.get(keyOf(r)))
}

export function fmt(indicator, value) {
  if (value == null || Number.isNaN(value)) return '–'
  const text = commas(fixed(value, indicator === '기준금리' ? 2 : 1))
  return /^-[0.,]*$/.test(text) ? text.slice(1) : text // '-0.0' 방지
}

function align(rows, indicator) {
  const months = stepMonths(indicator)
  return months === 1 ? rows : rows.map(r => ({ ...r, 기준시점: periodEnd(r.기준시점, months) }))
}

/**
 * 한 국가·한 지표의 자료를 시간순으로 놓고, 빠진 시점을 빈 값으로 채운다.
 * '그림값'은 그래프용이다. 기준금리는 다음 결정까지 유지되므로 입력된 두 시점 사이만
 * 앞의 금리로 잇고, 다른 지표는 빈 채로 두어 선이 끊기게 한다.
 */
export function timeline(rows) {
  if (!rows.length) return []
  rows = [...rows].sort((a, b) => a.기준시점 - b.기준시점)
  const { 국가, 지표 } = rows[0], freq = rows.at(-1).빈도, months = stepMonths(지표)
  rows = align(rows, 지표)
  const known = new Map(rows.map(r => [r.기준시점, r.값])), days = new Set(known.keys())
  for (let k = 0, d = rows[0].기준시점; d <= rows.at(-1).기준시점; d = addMonths(rows[0].기준시점, ++k * months)) days.add(d)
  let last = null
  return [...days].sort((a, b) => a - b).map(d => {
    const 값 = known.get(d) ?? null
    last = 값 ?? last
    return { 국가, 지표, 기준시점: d, 시점: formatPeriod(d, 지표, freq), 값, 그림값: 지표 === '기준금리' ? last : 값 }
  })
}

export const newest = rows => rows.reduce((m, r) => Math.max(m, r.기준시점), -Infinity)

/** 가장 늦은 시점부터 거꾸로 years년. null이면 전체. */
export function lastYears(rows, years) {
  if (years === null || !rows.length) return rows
  const from = addMonths(newest(rows), -12 * years)
  return rows.filter(r => r.기준시점 > from)
}

// --- 전동비와 전기비를 묶은 계열 ---
/** 한 국가·한 지표. main은 큰 값으로 보여줄 자료, sub는 같은 지표의 다른 기준(없으면 null). */
class Series {
  versus = null // 비축률의 전년동월대비(%p)
  constructor(country, indicator, main, basis, unit, sub, subBasis, converted) {
    Object.assign(this, { country, indicator, main, basis, unit, sub, subBasis, converted })
  }
  get key() { return `${this.country}|${this.indicator}` }
  get last() { return this.main.at(-1) }
  get prev() { return this.main.at(-2) ?? null }
  get subLast() { return this.sub?.at(-1) ?? null }
  get annualizedOrQoq() { return this.basis === QOQ || this.basis === ANNUALIZED }
  get yoy() { return this.basis === YOY ? this.main : null }
  get qoq() { return this.sub ?? (this.annualizedOrQoq ? this.main : null) }
  get qoqBasis() { return this.subBasis || (this.basis !== YOY ? this.basis : '') }
}

/** 금액을 months개월 전과 비교한 증가율(%)로 바꾼다. 비교할 달이 없으면 뺀다. */
function growth(level, months) {
  const amount = new Map(level.map(r => [r.기준시점, r.값]))
  return level.flatMap(r => {
    const before = amount.get(addMonths(r.기준시점, -months))
    return before === undefined ? [] : [{ ...r, 값: (r.값 / before - 1) * 100, 단위: '%' }]
  })
}

/** Map('국가|지표' → Series). extra는 자동수집된 '다른 기준' 자료로, 시트에 있는 값이 우선한다. */
export function build(rows, extra) {
  const parts = new Map()
  for (const frame of [rows, extra ?? []]) {
    for (const [key, g] of sorted(groupBy(frame, keyOf))) {
      const list = align(g, g[0].지표).sort((a, b) => a.기준시점 - b.기준시점)
      if (!parts.has(key)) parts.set(key, { 국가: g[0].국가, 지표: g[0].지표, kinds: {}, converted: false })
      const part = parts.get(key)
      if (key === '미국|수출' || key === '미국|수입') {
        // 2023-01~2024-09는 증가율이 '억USD'로 적혀 있다. 고쳐지면 저절로 포함된다.
        const level = list.filter(r => Math.abs(r.값) >= 200)
        part.kinds[YOY] ??= growth(level, 12)
        part.kinds[QOQ] ??= growth(level, 1)
        part.converted = true
        continue
      }
      for (const [kind, some] of groupBy(list, r => growthKind(r.기준점))) part.kinds[kind] ??= some
    }
  }
  const out = new Map()
  for (const [key, p] of parts) {
    const kinds = [YOY, '', ANNUALIZED, QOQ].filter(k => p.kinds[k]?.length)
    if (!kinds.length) continue
    const main = p.kinds[kinds[0]], sub = kinds.slice(1).find(k => k)
    out.set(key, new Series(p.국가, p.지표, main, kinds[0], common(main.map(r => r.단위)) || '단위 미입력',
      sub ? p.kinds[sub] : null, sub ?? '', p.converted))
  }
  for (const s of [...out.values()].filter(s => s.indicator === GAS_YOY)) {
    out.delete(s.key)
    const gas = out.get(`${s.country}|${GAS}`)
    if (gas) gas.versus = s.main
  }
  return out
}

/** 같은 지표의 가장 최근 시점보다 3개월 이상 늦은 자료인지. 분기와 연간은 두 시점 이상. */
export function isLate(s, book) {
  const last = Math.max(...[...book.values()].filter(o => o.indicator === s.indicator).map(o => o.last.기준시점))
  const [y, m] = ymd(last), [b, n] = ymd(s.last.기준시점)
  return (y - b) * 12 + m - n >= Math.max(3, 2 * stepMonths(s.indicator))
}

/** 최근 3년의 값, 최저, 최고. 값이 8개보다 적거나 모두 같으면 null. */
export function recentRange(s) {
  const v = lastYears(s.main, 3).map(r => r.값), lo = Math.min(...v), hi = Math.max(...v)
  return v.length < 8 || lo === hi ? null : { lo, hi, last: v.at(-1) }
}

export function yearAgo(s) {
  const d = addMonths(s.last.기준시점, -12)
  return s.main.find(r => r.기준시점 === d) ?? null
}

/** 그 시점의 값. 없으면 null. */
export const atPeriod = (rows, text) => rows?.find(r => r.시점 === text)?.값 ?? null
/** 최신 시점의 전년동월대비(%p). */
export const versusLast = s => atPeriod(s.versus, s.last.시점)
/** 비축률처럼 날마다 바뀌는 지표의 마지막 값이 그 달이 끝나기 전에 받은 것인지. */
export const monthOpen = s => s.indicator === GAS && s.last.발표일 !== null && s.last.발표일 < addMonths(s.last.기준시점, 1)

/**
 * 최근 1년의 발표 한 건(국가·지표·발표일)마다 한 줄과, 최신 값의 발표일이 없거나 잘못된 건수.
 * 값은 그날 발표된 가장 최근 시점의 값이고, 직전 값은 그날까지 알려진 값이다.
 */
export function releases(history, today) {
  const rows = [], since = addMonths(today, -12)
  let missing = 0
  for (const g of groupBy(history, keyOf).values()) {
    const last = newest(g), known = r => r.발표일 !== null && r.발표일 <= today
    if (!g.some(r => r.기준시점 === last && known(r))) missing++
    for (const [date, out] of groupBy(g.filter(r => known(r) && r.발표일 > since), r => r.발표일)) {
      const latest = newest(out), head = out.findLast(r => r.기준시점 === latest)
      const told = r => known(r) ? r.발표일 : -Infinity
      let before = null
      for (const r of g) {
        if (growthKind(r.기준점) !== growthKind(head.기준점) || r.기준시점 >= latest || told(r) > date) continue
        if (!before || r.기준시점 > before.기준시점 || (r.기준시점 === before.기준시점 && told(r) >= told(before))) before = r
      }
      rows.push({ ...head, 발표일: date, 이전치: before?.값 ?? null, 이전시점: before?.시점 ?? '',
        수정: new Set(out.filter(r => r.기준시점 < latest).map(r => r.기준시점)).size })
    }
  }
  const countries = inOrder(rows.map(r => r.국가), COUNTRY_ORDER), indicators = inOrder(rows.map(r => r.지표), INDICATOR_ORDER)
  rows.sort((a, b) => b.발표일 - a.발표일 || countries.indexOf(a.국가) - countries.indexOf(b.국가) || indicators.indexOf(a.지표) - indicators.indexOf(b.지표))
  return { recent: rows, missing }
}

/** 직전 값보다 오른 나라, 내린 나라, 같은 나라. */
export function moves(items) {
  const up = [], down = [], same = [], shown = (s, r) => Number(fmt(s.indicator, r.값).replaceAll(',', ''))
  for (const s of items) {
    if (!s.prev) continue
    const now = shown(s, s.last), before = shown(s, s.prev)
    ;(now > before ? up : now < before ? down : same).push(s.country)
  }
  return [up, down, same]
}

/** [{국가, 기준금리, 물가 상승률, 차이, 늦은 자료의 시점}] 차이가 큰 순. */
export function realRates(book) {
  const out = []
  for (const c of inOrder([...book.values()].map(s => s.country), COUNTRY_ORDER)) {
    const rate = book.get(`${c}|기준금리`), cpi = book.get(`${c}|CPI`)
    if (!rate || !cpi || cpi.basis !== YOY) continue
    const late = [['금리', rate], ['물가', cpi]].filter(([, s]) => isLate(s, book)).map(([n, s]) => `${n} ${s.last.시점}`).join(', ')
    const r = rate.last.값, p = round(cpi.last.값, 1) // 화면에 보이는 물가로 뺀다
    out.push({ country: c, rate: r, cpi: p, real: r - p, late })
  }
  return out.sort((a, b) => b.real - a.real)
}
