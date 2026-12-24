// 화면의 HTML. 화면 상태는 주소의 값 하나로만 정해진다.
import * as dd from './data.js'
import * as charts from './charts.js'
import { esc, signed } from './charts.js'
import { plan } from './excel.js'

// 화면을 고칠 때마다 0.01씩 올립니다 (N.NN)
export const VERSION = '3.23'

/** 로고를 누르면 가는 곳. 초기 페이지를 따로 만들면 여기만 바꿉니다. */
export const HOME = 'view=board'
const MENUS = { board: '상황판', week: '이번 주', theme: '주제별', country: '국가별', forecast: '전망치', report: '인쇄용 리포트' }
const BASES = [['', '전체'], ['yoy', '전동비'], ['qoq', '전기비']]
const PERIODS = [['1', '1년'], ['3', '3년'], ['5', '5년'], ['all', '전체']]
const BOARD = ['GDP(분기)', '기준금리', 'CPI', '실업률', '수출', '소매판매', '산업생산']
const THEMES = {
  '물가·금리': ['기준금리', 'PCE', 'CPI', 'PPI', dd.GAS],
  성장: ['GDP(연간)', 'GDP(분기)', '소매판매', '산업생산', '건설투자', '설비투자', '부동산투자'],
  고용: ['실업률', '실질임금'],
  무역: ['무역수지', '수출', '수입'],
}
const NAMES = { CPI: '소비자물가', PPI: '생산자물가', PCE: 'PCE 물가', 'GDP(분기)': '성장률(분기)', 'GDP(연간)': '성장률(연간)' }
const HEADLINES = {
  CPI: '소비자물가 상승률', PPI: '생산자물가 상승률', PCE: 'PCE 물가 상승률',
  'GDP(분기)': '분기 성장률', 'GDP(연간)': '연간 성장률', 기준금리: '기준금리', 실업률: '실업률', 무역수지: '무역수지',
}
const FIRST = { '물가·금리': 'CPI', 성장: 'GDP(분기)', 무역: '수출' } // 주제를 눌렀을 때 먼저 보일 지표
const LATE = '회색 막대는 최종 데이터가 타 국가 대비 3개월 이상 늦은 것을 의미.<br>국가명 하단에 해당 기준 시점 표기.'
const WEEKDAYS = '월화수목금토일'

const name = indicator => NAMES[indicator] ?? indicator
/** '한국 소비자물가'. 이름에 이미 EU가 든 비축률에는 나라를 붙이지 않는다. */
const fullName = s => s.indicator === dd.GAS ? name(s.indicator) : `${s.country} ${name(s.indicator)}`
const countriesOf = book => dd.inOrder([...book.values()].map(s => s.country), dd.COUNTRY_ORDER)
const indicatorsOf = book => new Set([...book.values()].map(s => s.indicator))

// --- 화면 상태 ---
// cell 상황판에서 고른 칸, c 겹쳐 볼 나라, p 기간, b 차트에 보일 기준(비면 둘 다), f와 y는 전망치의 지표와 연도
const DEFAULTS = { view: 'board', cell: '한국|CPI', theme: '물가·금리', ind: 'CPI', c: '', country: '한국', p: '3', b: '', week: '', f: '', y: '' }
/** 메뉴마다 주소에 담는 값 */
const FIELDS = { board: ['cell', 'p'], week: ['week'], theme: ['theme', 'ind', 'c', 'p', 'b'], country: ['country', 'p', 'b'], forecast: ['f', 'y'], report: [] }
const has = (list, key) => list.some(([k]) => k === key)
const years = state => state.p === 'all' ? null : Number(state.p)
const picked = state => state.c.split(',').filter(Boolean)

/** 주소를 읽는다. 없는 메뉴·나라·지표가 적혀 있으면 그 값만 기본값으로 바꾼다. */
export function readState(params, book) {
  const s = { ...DEFAULTS }
  for (const k in DEFAULTS) if (params[k]) s[k] = params[k]
  const inds = indicatorsOf(book), countries = countriesOf(book)
  if (!Object.hasOwn(MENUS, s.view)) s.view = 'board'
  if (!has(PERIODS, s.p)) s.p = '3'
  if (!has(BASES, s.b)) s.b = ''
  if (!book.has(s.cell)) s.cell = book.has('한국|CPI') ? '한국|CPI' : book.keys().next().value
  if (!Object.hasOwn(THEMES, s.theme)) s.theme = '물가·금리'
  const options = [FIRST[s.theme], ...THEMES[s.theme]].filter(i => inds.has(i))
  if (!options.includes(s.ind) && options.length) s.ind = options[0]
  if (!countries.includes(s.country)) s.country = countries[0]
  s.c = dd.inOrder(picked(s), dd.COUNTRY_ORDER).filter(c => book.has(`${c}|${s.ind}`)).slice(0, 5).join(',')
  return s
}

export function query(state, changes = {}) {
  const s = { ...state, ...changes }
  return new URLSearchParams([['view', s.view], ...FIELDS[s.view].filter(k => s[k]).map(k => [k, s[k]])]).toString()
}

/** 누르면 주소가 바뀌는 단추. */
export const go = (state, label, changes, { on = false, cls = 'chip', all } = {}) =>
  `<button ${all === undefined ? '' : `data-all="${all}" `}class="${cls}${on ? ' on' : ''}" data-go="${esc(query(state, changes))}"${on ? ' aria-current=true' : ''}>${label}</button>`

const ordered = book => countriesOf(book).flatMap(c =>
  dd.inOrder([...book.values()].filter(s => s.country === c).map(s => s.indicator), dd.INDICATOR_ORDER).map(i => book.get(`${c}|${i}`)))

/** readAt은 '12-24 13:05'처럼 적은 시각. */
export function top(state, book, readAt, badge = '') {
  const menus = Object.entries(MENUS).map(([k, m]) => go(state, m, { view: k }, { on: state.view === k, cls: 'menu' })).join('')
  const options = ordered(book).map(s => `<option value="${esc(s.country)} ${esc(s.indicator)}">`).join('')
  return `<header><button class="brand" data-go="${HOME}" title="상황판으로"><span class="logo"><img src="app_icon.png" alt=""></span>`
    + `<b>OPER${badge && `<span class="badge">${badge}</span>`}</b></button><nav>${menus}</nav>`
    + `<div class="find"><input id="find" list="find-list" placeholder="지표 찾기 (예: 한국 CPI)" aria-label="지표 찾기" autocomplete="off">`
    + `<datalist id="find-list">${options}</datalist><small>DB에서 자료를 읽은 시각 ${readAt}</small></div></header>`
}

export const footer = () =>
  `<footer><p><span><b class="onepage">One Page Economic Report</b> - IBK ERI (ver.${VERSION}).<br>Made by curious@ibk.co.kr with ChatGPT / Version up with Gemini, Claude</span></p>`
  + `<div><img src="QR_ibk_eri_bot.png" alt="텔레그램 알림 구독 QR 코드"><b>텔레그램 알림 구독 QR</b></div></footer>`

const periods = state => '<span class="label">기간</span><span class="group" aria-label="기간">'
  + PERIODS.map(([k, t]) => go(state, t, { p: k }, { on: state.p === k })).join('') + '</span>'

/** 전동비와 전기비를 나눠 볼 지표인지. 금리·실업률·무역수지와 연간 성장률은 나누지 않는다. */
const hasViews = items => items.some(s => s.basis && s.indicator !== 'GDP(연간)') && items.some(s => s.qoq)

/** 화면의 모든 차트를 한꺼번에 바꾸는 단추. */
const bases = state => '<span class="label">차트</span><span class="group" aria-label="차트에 보일 기준">'
  + BASES.map(([k, t]) => go(state, t, { b: k }, { on: state.b === k, all: k })).join('') + '</span>'

/** 차트 제목 옆에 작게 적는 출처. 전동비와 전기비의 출처가 다르면 둘 다 적는다. */
function source(frames, attr = '') {
  const names = esc(dd.unique(frames.map(f => f?.at(-1).출처).filter(Boolean)).join(', '))
  return `<span class="src" title="${names}"${attr}>${names}</span>`
}

/** 격자 한 칸. 전체·전동비·전기비 차트를 모두 담아 두고 칸마다 골라 보인다. */
function card(state, s, title, unit, [w, lineH, barH], note, { others, mainRange, barRange, end } = {}) {
  const draw = (show, range) => charts.pair(s, years(state), { w, lineH, barH, others, mainRange, barRange: range, note, end, show })
  const now = signed(s.indicator, s.last.값), small = unit ? `<small>${esc(unit)}</small>` : ''
  const value = attr => `<span class="v"${attr}>${now}${small}</span>`
  const sub = attr => `<div class="cardsub"${attr}><span>${esc(s.last.시점)}</span>${second(s, false)}</div>`
  const head = go(state, esc(title), { view: 'board', cell: s.key }, { cls: 'plain' })
  if (!s.basis || s.indicator === 'GDP(연간)') {
    return `<div class="card"><div class="cardhead">${head}${source([s.main])}${value('')}</div>${sub('')}<div class="picks"></div>${draw('', barRange)}</div>`
  }
  const yoy = s.basis === dd.YOY ? draw('yoy') : '', qoq = draw('qoq')
  const at = (...keys) => ` data-pane="${keys.map(k => k || 'all').join(' ')}"${keys.includes(state.b) ? '' : ' hidden'}`
  const none = (key, label) => `<div class="nodata" style="aspect-ratio: ${w} / ${lineH + barH + 84}"${at(key)}>${label} 자료 없음</div>`
  let sources = source([s.main, s.sub]), values, subs, panes
  if (s.sub && s.basis === dd.YOY) { // 전기비만 볼 때는 큰 숫자도 전기비로 바꾼다
    sources = source([s.main, s.sub], at('')) + source([s.main], at('yoy')) + source([s.sub], at('qoq'))
    const when = s.subLast.시점 === s.last.시점 ? '' : ` <i>${shortPeriod(s.last, s.subLast)}</i>`
    values = value(at('', 'yoy')) + `<span class="v"${at('qoq')}>${signed(s.indicator, s.subLast.값)}${small && '<small>%</small>'}</span>`
    subs = sub(at('', 'yoy')) + `<div class="cardsub"${at('qoq')}><span>${esc(s.subLast.시점)}</span><span class='q'>${s.basis} <b>${now}</b>${when}</span></div>`
  } else { // 없는 기준을 볼 때는 큰 숫자를 비우고, 있는 값은 이름을 붙여 작게 적는다
    const [mine, lacks] = yoy ? ['yoy', 'qoq'] : ['qoq', 'yoy']
    values = value(at('', mine)) + `<span class="v"${at(lacks)}>–</span>`
    subs = sub(at('', mine)) + `<div class="cardsub"${at(lacks)}><span>${esc(s.last.시점)}</span><span class='q'>${s.basis} <b>${now}</b></span></div>`
  }
  if (yoy && qoq) panes = `<div${at('')}>${draw('', barRange)}</div><div${at('yoy')}>${yoy}</div><div${at('qoq')}>${qoq}</div>`
  else if (yoy) panes = `<div${at('', 'yoy')}>${yoy}</div>` + none('qoq', '전기비')
  else panes = `<div${at('')}>${draw('', barRange)}</div><div${at('qoq')}>${qoq}</div>` + none('yoy', '전동비')
  const missing = { yoy: !yoy, qoq: !qoq }
  const tabs = BASES.map(([k, t]) => `<button data-pick="${k || 'all'}" class="${k === state.b ? 'on' : ''}" aria-pressed="${k === state.b}"${missing[k] ? ' disabled' : ''}>${t}</button>`).join('')
  return `<div class="card" data-card="${esc(s.key)}"><div class="cardhead">${head}${sources}${values}</div>${subs}`
    + `<div class="picks" role="group" aria-label="${esc(title)} 차트">${tabs}</div>${panes}</div>`
}

// --- 가져가기 ---
/** 화면에 놓인 엑셀 단추마다 만들 내용. 파일은 단추를 누를 때 만든다. */
export const workbooks = []

/** 표 복사, 그래프 저장, 엑셀 단추와 거기에 쓰는 표. 값은 화면과 같은 글자로 담는다. */
export function tools(title, head, rows, note, { chart = true, drawn = [] } = {}) {
  const cells = rows.map(r => '<tr>' + r.map(v => `<td>${esc(v)}</td>`).join('') + '</tr>').join('')
  const table = `<table class="copy" border="1" hidden><caption>${esc(title)}</caption><thead><tr>${head.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead>`
    + `<tbody>${cells}</tbody><tfoot><tr><td colspan="${head.length}">${esc(note)}</td></tr></tfoot></table>`
  const save = chart ? '<button class="btn" data-do="png">그래프 저장</button>' : ''
  const file = workbooks.push({ title, head, rows, note, drawn }) - 1
  return `<div class="tools"><button class="btn main" data-do="copy">표 복사</button>${save}`
    + `<button class="btn" data-do="xlsx" data-name="${esc(title)}" data-file="${file}">엑셀</button>`
    + `<button class="btn" data-do="link">링크 복사</button>${table}</div>`
}

/** '출처: 통계청, 한국은행. 기준시점 2026-11'. 붙여 넣은 표와 그림에 남는다. */
function sourceNote(items) {
  const names = dd.unique(items.flatMap(s => [s.main, s.sub]).map(f => f?.at(-1).출처).filter(Boolean))
  const texts = dd.unique(items.map(s => s.last.시점)).sort()
  const when = texts.length === 1 ? texts[0] : `${texts[0]}~${texts.at(-1)}`
  const converted = items.some(s => s.converted) ? ' 미국 수출·수입은 금액을 증가율로 환산.' : ''
  let gas = items.some(s => s.indicator === dd.GAS) ? ' 비축률은 유로존이 아닌 EU 전체의 월말 값.' : ''
  if (items.some(dd.monthOpen)) gas = gas.slice(0, -1) + '이며 이번 달은 최근 집계일 값(전년동월대비는 1년 전 같은 날과의 차이).'
  return `출처: ${names.join(', ') || '표기 없음'}. 최신 값의 기준시점 ${when}.${converted}${gas}`
}

/** [머리글, 줄들]. 줄은 [기준시점, 나라별 (전동비, 전기비)...]이고 최신 순. */
function rowsOf(items, span) {
  const head = ['기준시점'], columns = [], days = new Map(), many = new Set(items.map(s => s.indicator)).size > 1
  const column = (s, rows) => columns.push(new Map(rows.map(r => [r.시점, signed(s.indicator, r.값)])))
  for (const s of items) {
    for (const [frame, basis] of [[s.main, s.basis], [s.sub, s.subBasis]]) {
      if (!frame) continue
      const rows = dd.lastYears(frame, s.indicator === 'GDP(연간)' ? null : span)
      head.push([s.country, many ? s.indicator : '', basis].filter(Boolean).join(' '))
      column(s, rows)
      for (const r of rows) days.set(r.시점, r.기준시점)
    }
  }
  for (const s of items.filter(s => s.versus)) {
    head.push(items.length > 1 ? `${s.indicator} 전년동월대비(%p)` : '전년동월대비(%p)')
    column(s, s.versus)
  }
  const order = [...days].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? 1 : -1)).map(([t]) => t)
  return [head, order.map(t => [t, ...columns.map(c => c.get(t) ?? '')])]
}

// --- 전기비와 직전 대비 ---
/** 금리, 실업률, 가스 비축률이 직전 값에서 몇 %p 움직였는지. 다른 지표는 ''. */
function change(indicator, now, before) {
  if (!['기준금리', '실업률', dd.GAS].includes(indicator) || before == null) return ''
  const d = dd.round(now - before, 2)
  return d ? `<s>직전 대비 </s><b>${d > 0 ? '+' : '−'}${Math.abs(d)}%p</b>` : '직전과 같음'
}

const points = d => `${d > 0 ? '+' : d < 0 ? '−' : ''}${dd.fixed(Math.abs(d), 1)}`

/** 옆에 적힌 값과 시점이 다를 때 쓰는 짧은 시점. 해가 같은 월 자료만 '11월'로 줄인다. */
function shortPeriod(row, beside) {
  const [y, m] = dd.ymd(row.기준시점)
  return y === dd.ymd(beside.기준시점)[0] && !row.시점.includes('Q') ? `${m}월` : row.시점
}

/** 큰 값 아래에 붙는 작은 값. 전기비가 있으면 전기비, 금리·실업률은 직전 값과의 차이. */
function second(s, short = true) {
  if (s.sub) {
    const when = s.subLast.시점 !== s.last.시점 ? ` <i>${shortPeriod(s.subLast, s.last)}</i>` : ''
    return `<span class='q'>${s.subBasis} <b>${signed(s.indicator, s.subLast.값)}</b>${when}</span>`
  }
  const moved = change(s.indicator, s.last.값, s.prev?.값)
  if (moved) {
    const d = dd.versusLast(s)
    return `<span class='q'>${moved}${d === null ? '' : ` <span class="y"><s>전년동월대비</s> <b>${points(d)}%p</b></span>`}</span>`
  }
  if (s.annualizedOrQoq) return `<span class='q'>${s.basis}</span>`
  if (s.basis === dd.YOY && s.indicator !== 'GDP(연간)') return `<span class='q none'>전기비 ${short ? '–' : '자료 없음'}</span>`
  return "<span class='q'></span>"
}

// --- 상황판 ---
function shade(s) {
  const r = dd.recentRange(s)
  if (!r) return ''
  const p = (r.last - r.lo) / (r.hi - r.lo)
  return p >= .9 ? 'h2' : p >= .7 ? 'h1' : p <= .1 ? 'l2' : p <= .3 ? 'l1' : 'mid'
}

export function board(state, book, recent) {
  const cell = (c, i) => {
    const s = book.get(`${c}|${i}`)
    if (!s) return '<td class="empty"></td>'
    const late = dd.isLate(s, book) ? `<em>${s.last.시점}</em>` : '', value = signed(i, s.last.값)
    return `<td><button class="cell ${shade(s)}${state.cell === s.key ? ' on' : ''}" data-go="${esc(query(state, { cell: s.key }))}" `
      + `aria-label="${esc(c)} ${name(i)} ${value}"><span class="v">${value}${late}</span>${second(s)}${charts.spark(s.main)}</button></td>`
  }
  const body = countriesOf(book).map(c => `<tr><th scope="row">${go(state, esc(c), { view: 'country', country: c }, { cls: 'plain' })}</th>${BOARD.map(i => cell(c, i)).join('')}</tr>`).join('')
  const news = recent.slice(0, 7).map(r =>
    `<button class="news" data-go="${esc(query(state, { cell: `${r.국가}|${r.지표}` }))}"><span>${dd.iso(r.발표일).slice(5)}</span>`
    + `<span>${esc(r.국가)} ${esc(r.지표)} <small>${esc(dd.growthKind(r.기준점))}</small></span><b>${signed(r.지표, r.값)}</b><span>${signed(r.지표, r.이전치)}</span></button>`).join('')
  return `<main class="board"><section class="panel"><div class="title"><h1>9개국 지표 상황판</h1>`
    + '<p>큰 숫자는 전동비, 작은 숫자는 전기비입니다. 칸 색은 그 나라의 최근 3년 범위에서 지금 값의 위치이며 좋고 나쁨이 아닙니다.</p>'
    + '<span class="legend"><i class="l2">낮음</i><i class="mid">중간</i><i class="h2">높음</i></span></div>'
    + `<div class="scroll"><table class="grid"><thead><tr><th></th>${BOARD.map(i => `<th scope="col">${name(i)}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>`
    + '<p class="foot">선은 최근 3년 추이. 단위 %. 금리와 실업률은 전기비 대신 직전 값과의 차이를 적습니다. 미국 수출은 금액을 증가율로 환산했습니다.</p></section>'
    + `<aside>${detail(state, book)}<section class="panel"><h2>새로 나온 값</h2><div class="news head"><span>발표일</span><span></span><span>값</span><span>직전</span></div>`
    + `${news || '<p>최근 1년 안에 발표일이 적힌 값이 없습니다.</p>'}</section></aside></main>`
}

function detail(state, book) {
  const s = book.get(state.cell), ago = dd.yearAgo(s)
  const facts = [s.last.시점, s.prev && `직전 ${signed(s.indicator, s.prev.값)} (${s.prev.시점})`,
    ago && !dd.monthOpen(s) && `1년 전 ${signed(s.indicator, ago.값)}`].filter(Boolean) // 월중 값을 1년 전 월말 값과 견주지 않는다
  const peers = s.annualizedOrQoq ? [] : [...book.values()].filter(o => o.indicator === s.indicator && o !== s
    && dd.COUNTRY_ORDER.slice(0, 5).includes(o.country) && o.basis === s.basis && o.unit === s.unit)
  const note = sourceNote([s]), [head, rows] = rowsOf([s], years(state)), title = `${s.country} ${s.indicator}`
  const gray = peers.length ? `회색 선은 ${dd.inOrder(peers.map(o => o.country), dd.COUNTRY_ORDER).join(', ')}. ` : ''
  return `<section class="panel detail take"><div class="title"><h2>${esc(fullName(s))}</h2>`
    + `<button class="star" data-star="${esc(s.key)}" aria-label="자주 보는 지표에 담기">담기</button></div>`
    + `<div class="big"><div><span>${esc(s.basis || '최신 값')}</span><b>${signed(s.indicator, s.last.값)}</b><small>${esc(s.unit)}</small></div>`
    + `${secondBig(s)}</div><p>${esc(facts.join(', '))}</p>`
    + `${periods(state)}${charts.pair(s, years(state), { others: peers.map(o => o.main), note })}`
    + `<p class="foot">${esc(gray + note)}</p>${tools(title, head, rows, note, { drawn: plan([s], years(state)) })}</section>`
}

function secondBig(s) {
  if (s.sub) {
    const when = s.subLast.시점 === s.last.시점 ? '' : ` (${s.subLast.시점})`
    return `<div class="sub"><span>${s.subBasis}${when}</span><b>${signed(s.indicator, s.subLast.값)}</b><small>%</small></div>`
  }
  const versus = dd.versusLast(s)
  if (versus !== null) {
    return [s.prev && ['직전 대비', dd.round(s.last.값 - s.prev.값, 1)], ['전년동월대비', versus]].filter(Boolean)
      .map(([t, d]) => `<div class="sub"><span>${t}</span><b>${points(d)}</b><small>%p</small></div>`).join('')
  }
  if (s.basis === dd.YOY && s.indicator !== 'GDP(연간)') return '<div class="sub none"><span>전기비</span><b>–</b><small>자료 없음</small></div>'
  return ''
}

// --- 이번 주 ---
export function week(state, book, recent, missing, meetings, today) {
  const mondayOf = d => d - dd.weekday(d)
  const latest = mondayOf(recent[0]?.발표일 ?? today), first = mondayOf(recent.at(-1)?.발표일 ?? today), asked = dd.toDay(state.week)
  const monday = asked === null ? latest : Math.min(Math.max(mondayOf(asked), first), latest)
  const days = recent.filter(r => r.발표일 >= monday && r.발표일 < monday + 7)
  const turn = (label, d, can) => can ? go(state, label, { week: dd.iso(d) }, { cls: 'btn' }) : `<button class="btn" disabled>${label}</button>`
  const say = d => { const [, m, n] = dd.ymd(d); return `${m}월 ${n}일` }
  const feed = [...dd.groupBy(days, r => r.발표일)].map(([d, g]) =>
    `<section class="panel"><h2>${say(d)} (${WEEKDAYS[dd.weekday(d)]})</h2><table class="feed"><thead><tr><th>지표</th><th>전동비</th><th>전기비</th>`
    + `<th>직전 값</th><th>최근 3년</th><th>단위, 출처</th></tr></thead><tbody>${g.map(r => release(state, r, book)).join('')}</tbody></table></section>`).join('')
  const schedule = meetings.filter(m => m.한국시간.slice(0, 10) >= dd.iso(today)).slice(0, 6).map(m => {
    const rate = book.get(`${m.국가}|기준금리`), t = m.한국시간
    return `<li><span>${Number(t.slice(5, 7))}월 ${Number(t.slice(8, 10))}일 ${t.slice(11)}${m.전후 ? ' 전후' : ''}</span><b>${esc(m.국가)}</b>`
      + `<span>현재 ${rate ? signed('기준금리', rate.last.값) : '–'}</span></li>`
  }).join('')
  const stars = ordered(book).map(s =>
    `<button class="fav" hidden data-fav="${esc(s.key)}" data-go="${esc(query(state, { view: 'board', cell: s.key }))}"><span>${esc(s.country)} ${esc(s.indicator)}</span>`
    + `${charts.spark(s.main, 90, 24)}<b>${signed(s.indicator, s.last.값)}</b>${second(s)}</button>`).join('')
  const note = missing ? `<p class="foot">발표일이 비었거나 잘못 적혀 이 목록에 나오지 않는 최신 값이 ${missing}건 있습니다.</p>` : ''
  return `<main class="week"><div><div class="lead"><h1>${days.length ? `발표 ${days.length}건` : '이 주에는 발표된 값이 없습니다'}</h1>`
    + `<p>${say(monday)}부터 ${say(monday + 6)}까지. 값은 발표 당시 숫자입니다.</p><span class="right">${turn('이전 주', monday - 7, monday > first)}${turn('다음 주', monday + 7, monday < latest)}</span></div>${feed}${note}</div>`
    + `<aside><section class="panel"><h2>다음 기준금리 결정</h2><p>한국시간 기준</p><ul class="meet">${schedule || '<li>등록된 다음 일정이 없습니다.</li>'}</ul></section>`
    + `<section class="panel"><h2>자주 보는 지표</h2><p id="fav-empty">상황판에서 지표를 고르고 담기를 누르면 여기에 모입니다. 이 브라우저에만 저장됩니다.</p>${stars}</section></aside></main>`
}

function release(state, r, book) {
  const s = book.get(`${r.국가}|${r.지표}`), i = r.지표, kind = dd.growthKind(r.기준점)
  const converted = s?.converted ?? false // 금액으로 발표된 미국 수출·수입
  const slot = basis => basis === dd.ANNUALIZED ? dd.QOQ : basis, rate = basis => basis === dd.ANNUALIZED ? ' <small>연율</small>' : ''
  const cols = { [slot(kind)]: `<b class='num'>${signed(i, r.값)}</b>${rate(kind)}` }
  let note = ''
  if (s) {
    for (const [frame, basis] of [[s.yoy, dd.YOY], [s.qoq, s.qoqBasis]]) {
      const other = dd.atPeriod(frame, r.시점)
      if (basis && !cols[slot(basis)] && other !== null) cols[slot(basis)] = `<span class='num'>${signed(i, other)}</span>${rate(basis)}`
    }
    const range = s.last.시점 === r.시점 && s.basis === kind ? dd.recentRange(s) : null
    if (range) note = range.last >= range.hi ? '최근 3년 중 가장 높음' : range.last <= range.lo ? '최근 3년 중 가장 낮음' : ''
  }
  const wide = kind === '' && !converted
  if (wide) cols[''] += ` <small>${change(i, r.값, r.이전치) || esc(r.기준점 === '-' ? '' : r.기준점)}</small>`
  const values = wide ? `<td colspan='2'>${cols['']}</td>` : `<td>${cols[dd.YOY] ?? '–'}</td><td>${cols[dd.QOQ] ?? '–'}</td>`
  const shown = s && (s.sub && kind === s.subBasis ? s.sub : s.main)
  const title = `${esc(r.국가)} ${esc(i)}`, more = esc(r.시점) + (r.수정 ? `, 과거 ${r.수정}개 시점 수정` : '')
  const prev = r.이전치 === null ? '–' : `${signed(i, r.이전치)} <small>${esc(r.이전시점)}</small>`
  return `<tr><td>${s ? go(state, title, { view: 'board', cell: s.key }, { cls: 'plain' }) : title}<small class='line'>${more}</small></td>${values}<td>${prev}</td>`
    + `<td>${shown ? charts.spark(shown, 120, 28, charts.MAIN, 1.8) : ''}</td><td>${note && `<b>${note}</b><br>`}<small>${converted ? `금액 ${signed(i, r.값)}` : ''}${esc(r.단위)}, ${esc(r.출처)}</small></td></tr>`
}

// --- 주제별 ---
/** 직전 값과 비교한 나라 수만 센다. 원인은 해석하지 않는다. */
function headline(indicator, items) {
  const plain = items.filter(s => !s.annualizedOrQoq), other = items.filter(s => s.annualizedOrQoq).map(s => s.country)
  const base = plain.length ? plain : items, [up, down, same] = dd.moves(base)
  const label = HEADLINES[indicator] ?? (base[0].basis ? `${indicator} 증가율` : indicator)
  if (items.length === 1) {
    return [`${indicator === dd.GAS ? label : `${items[0].country} ${label}`}, 직전 값${up.length ? '보다 오름' : down.length ? '보다 내림' : '과 같음'}`, '가장 최근 값을 직전 값과 비교했습니다.']
  }
  const [ups, downs, only] = indicator === '무역수지' ? ['늘고', '줄어', '늘어'] : ['오르고', '내려', '올라']
  const title = up.length && down.length ? `${label}, ${up.length}개국 ${ups} ${down.length}개국 ${downs}`
    : up.length ? `${label}, ${up.length}개국 ${only}` : down.length ? `${label}, ${down.length}개국 ${downs}` : `${label}, 직전 값과 모두 같음`
  const parts = [['오른 곳', up], ['내린 곳', down], ['같은 곳', same]].filter(([, c]) => c.length).map(([t, c]) => `${t}: ${c.join(', ')}.`)
  if (other.length && other.length < items.length) parts.push(`전동비가 없는 ${other.join(', ')}은(는) 세지 않았습니다.`)
  return [title, '나라마다 가장 최근 값을 직전 값과 비교했습니다. ' + parts.join(' ')]
}

export function theme(state, book) {
  const inds = indicatorsOf(book)
  if (!inds.has(state.ind)) return `<main><section class="panel"><p>시트에 ${esc(state.theme)} 지표가 없습니다.</p></section></main>`
  const items = countriesOf(book).map(c => book.get(`${c}|${state.ind}`)).filter(Boolean), chosenNames = picked(state)
  const tabs = Object.entries(THEMES).map(([t, v]) =>
    go(state, t, { theme: t, ind: [FIRST[t], ...v].find(i => inds.has(i)) ?? v[0], c: '' }, { on: state.theme === t, cls: 'tab' })).join('')
  const chips = THEMES[state.theme].filter(i => inds.has(i)).map(i => go(state, name(i), { ind: i, c: '' }, { on: state.ind === i })).join('')
  const picks = items.map(({ country }) => {
    const on = chosenNames.includes(country), after = on ? chosenNames.filter(c => c !== country) : [...chosenNames, country]
    return after.length <= 5 ? go(state, esc(country), { c: after.join(',') }, { on })
      : `<button class="chip" disabled title="다섯 나라까지 고를 수 있습니다">${esc(country)}</button>`
  }).join('')
  const clear = chosenNames.length ? go(state, '모두 보기', { c: '' }, { cls: 'plain' }) : ''
  const [title, text] = headline(state.ind, items), chosen = items.filter(s => chosenNames.includes(s.country)), over = chosen.length > 1
  const note = sourceNote(over ? chosen : items)
  return `<div class="bar"><nav>${tabs}</nav></div>`
    + `<div class="bar second picks-row"><span class="label">세부 지표</span><span class="group main">${chips}</span></div>`
    + `<div class="bar second"><span class="label">겹쳐 볼 나라</span><span class="group">${picks}</span>${clear}<span class="right">${hasViews(items) ? bases(state) : ''}${periods(state)}</span></div>`
    + `<main class="theme"><div class="lead"><h1>${esc(title)}</h1><p>${esc(text)}</p>`
    + `${chosen.length === 1 ? '<p class="foot">한 나라를 더 고르면 한 그래프에 겹쳐 보여줍니다.</p>' : ''}</div>`
    + `${over ? overlay(state, chosen, note) : multiples(state, items, note)}<aside>${ranking(state, items, book)}`
    + `${['CPI', '기준금리'].includes(state.ind) ? real(book) : ''}</aside></main>`
}

function multiples(state, items, note) {
  const sameUnit = new Set(items.map(s => s.unit)).size === 1, span = state.ind === 'GDP(연간)' ? null : years(state)
  const lines = items.filter(s => !s.annualizedOrQoq), bars = items.filter(s => s.qoq && s.qoqBasis === dd.QOQ)
  const end = Math.max(...items.flatMap(s => [s.main, s.sub]).filter(Boolean).map(dd.newest))
  const mainRange = lines.length && sameUnit ? charts.valueRange(charts.cutWindow(lines.map(s => s.main), span, end).cut) : null
  const barRange = bars.length ? charts.valueRange(charts.cutWindow(bars.map(s => s.qoq), span, end).cut, true) : null
  const cards = items.map(s => card(state, s, s.country, '', [300, 112, 62], note, {
    others: sameUnit && lines.includes(s) ? lines.filter(o => o !== s).map(o => o.main) : [],
    mainRange, barRange: s.qoqBasis === dd.QOQ ? barRange : null, end,
  })).join('')
  let scale = items.length === 1 ? '' : sameUnit ? '눈금은 나라끼리 같고, 회색 선은 나머지 나라입니다.' : '나라마다 단위가 달라 눈금도 따로입니다.'
  if (hasViews(items)) scale = `선은 전동비, 막대는 전기비. ${scale} 전기비만 볼 때는 나라마다 눈금을 따로 맞춥니다.`
  else if (lines[0]?.basis) scale = `선은 전동비. ${scale}`
  const [head, rows] = rowsOf(items, years(state))
  return `<section class="panel take"><div class="title"><h2>${items.length > 1 ? '나라별 ' : ''}${esc(name(state.ind))}</h2><p>${scale}</p></div>`
    + `<div class="cards">${cards}</div><p class="foot">${esc(note)}</p>${tools(`나라별 ${state.ind}`, head, rows, note, { drawn: plan(items, years(state)) })}</section>`
}

function overlay(state, items, note) {
  const names = items.map(s => s.country).join(', '), title = `${state.ind} 비교 (${names})`
  let drawn = [], chart = '<p>고른 나라의 단위가 서로 달라 한 그래프에 겹칠 수 없습니다. 아래 표에서 비교해 주세요.</p>'
  if (new Set(items.map(s => s.unit)).size === 1) {
    drawn = plan(items, years(state), true)
    chart = charts.overlay(items, years(state), title, note, hasViews(items) ? state.b : '')
      || `<p>고른 나라에 견줄 수 있는 ${BASES.find(([k]) => k === state.b)[1]} 자료가 없습니다.</p>`
  }
  const apart = items.filter(s => [s.basis, s.subBasis].includes(dd.ANNUALIZED)).map(s => `${s.country}(${s.sub ? s.subBasis : s.basis})`)
  const missing = items.filter(s => s.basis === dd.YOY && !s.sub).map(s => s.country)
  const more = (apart.length ? ` ${apart.join(', ')}은 계산 방식이 달라 전기비 그래프에서 뺐습니다.` : '')
    + (missing.length && state.ind !== 'GDP(연간)' ? ` 전기비 자료가 없는 나라: ${missing.join(', ')}.` : '')
  const [head, rows] = rowsOf(items, years(state))
  const shown = rows.map(r => '<tr>' + r.map(v => `<td>${esc(v) || '–'}</td>`).join('') + '</tr>').join('')
  return `<section class="panel take"><h2>${esc(names)}</h2>${chart}<p class="foot">${esc(note + more)}</p>${tools(title, head, rows, note, { drawn })}`
    + `<div class="scroll tall"><table class="values"><thead><tr>${head.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${shown}</tbody></table></div></section>`
}

/** values 중 가장 큰 값에 맞춘 막대 칸. 세로선이 0이고, 음수가 하나라도 있으면 가운데에 온다. */
function bar(value, values, group = '', text = '') {
  const plus = values.every(v => v >= 0)
  if (value !== null) {
    const width = Math.abs(value) / (Math.max(...values.map(Math.abs)) || 1) * (plus ? 96 : 46)
    text = `<i class="${value < 0 ? 'neg' : 'pos'}" style="width:${dd.fixed(width, 1)}%"></i>`
  }
  return `<td class="zero${plus ? ' plus' : ''} ${group}"><span class="track">${text}</span></td>`
}
const noValue = group => `<td class="num none ${group}">–</td>`

/** 전동비 순으로 늘어놓고 전기비를 나란히 둔다. */
function ranking(state, items, book) {
  if (new Set(items.map(s => s.unit)).size > 1) {
    const rows = items.map(s => `<tr><th>${esc(s.country)}</th><td class="num">${signed(s.indicator, s.last.값)}</td><td><small>${esc(s.unit)}</small></td>`
      + `<td><small>${esc(s.last.시점)}</small></td></tr>`).join('')
    return `<section class="panel"><h2>최신 값</h2><p>단위가 달라 순위를 매기지 않습니다.</p><table class="rank">${rows}</table></section>`
  }
  const plain = !items.some(s => s.basis)
  const order = [...items].sort((a, b) => a.annualizedOrQoq - b.annualizedOrQoq || b.last.값 - a.last.값)
  const most = items.filter(s => !s.annualizedOrQoq).map(s => s.last.값)
  const mostQ = items.filter(s => s.qoq && s.qoqBasis === dd.QOQ).map(s => s.qoq.at(-1).값)
  let anyLate = false
  const rows = order.map(s => {
    const v = s.last.값, late = dd.isLate(s, book)
    anyLate ||= late
    let when = late ? `<small>${esc(s.last.시점)}</small>` : '', last
    const first = s.annualizedOrQoq ? bar(null, most, 'yoy') + noValue('yoy') : bar(v, most, 'yoy') + `<td class="num yoy">${signed(s.indicator, v)}</td>`
    if (plain) last = `<td colspan="2" class="qoq">${second(s)}</td>`
    else if (!s.qoq) last = bar(null, mostQ, 'qoq') + noValue('qoq')
    else {
      const q = s.qoq.at(-1).값
      if (s.sub && s.subLast.시점 !== s.last.시점) when = `<small>${s.last.시점}, ${s.subBasis}는 ${shortPeriod(s.subLast, s.last)}</small>`
      last = (s.qoqBasis === dd.QOQ ? bar(q, mostQ, 'qoq') : bar(null, mostQ, 'qoq', '<small>연율</small>')) + `<td class="num qoq">${signed(s.indicator, q)}</td>`
    }
    return `<tr class="${late ? 'late' : ''}"><th>${esc(s.country)}${when}</th>${first}<td class="gap"></td>${last}</tr>`
  }).join('')
  const head = `<tr class="groups"><th></th><th colspan="2" class="yoy">${plain ? '최신 값' : '전동비'}</th><td class="gap"></td>`
    + `<th colspan="2" class="qoq">${plain ? '변화' : '전기비'}</th></tr>`
  const old = anyLate ? (dd.stepMonths(state.ind) === 1 ? LATE : LATE.replace('3개월', '두 시점')) + '<br>' : ''
  const foot = items.some(s => s.qoqBasis === dd.ANNUALIZED) ? '미국 전기비연율은 전기비를 1년치로 늘린 값이라 막대로 견주지 않습니다.'
    : state.ind === '실업률' ? '실업률 기준은 나라마다 다릅니다(한국·미국은 계절조정).' : ''
  return `<section class="panel"><h2>최신 값 순위</h2><table class="rank">${head}${rows}</table><p class="foot">${old}${foot}</p></section>`
}

function real(book) {
  const rows = dd.realRates(book), most = rows.map(r => r.real)
  const body = rows.map(r => `<tr class="${r.late ? 'late' : ''}"><th>${esc(r.country)}${r.late ? `<small>${esc(r.late)}</small>` : ''}</th>${bar(r.real, most)}`
    + `<td class="num">${r.real > 0 ? '+' : ''}${signed('기준금리', r.real)}</td><td><small>${signed('기준금리', r.rate)} − ${signed('', r.cpi)}</small></td></tr>`).join('')
  const old = rows.some(r => r.late) ? `<p class="foot">${LATE}</p>` : ''
  return `<section class="panel"><h2>실질금리 (물가를 뺀 기준금리)</h2><p>기준금리에서 최신 소비자물가 상승률을 뺀 값, %p</p><table class="rank real">${body}</table>${old}</section>`
}

// --- 국가별 ---
export function country(state, book) {
  const picks = countriesOf(book).map(c => go(state, esc(c), { country: c }, { on: c === state.country })).join('')
  const items = ordered(book).filter(s => s.country === state.country), note = sourceNote(items)
  const cards = items.map(s => card(state, s, name(s.indicator), s.unit, [380, 128, 66], sourceNote([s]))).join('')
  const [head, rows] = rowsOf(items, years(state))
  return `<div class="bar"><span class="group">${picks}</span><span class="right">${bases(state)}${periods(state)}</span></div>`
    + `<main class="country"><section class="panel take"><div class="title"><h1>${esc(state.country)}</h1><p>선은 전동비(금리·실업률·무역수지·비축률은 원래 값), 막대는 전기비입니다. 지표 이름을 누르면 크게 봅니다.</p></div>`
    + `<div class="cards wide">${cards}</div><p class="foot">${esc(note)}</p>${tools(`${state.country} 주요 지표`, head, rows, note, { chart: false, drawn: plan(items, years(state)) })}</section></main>`
}
