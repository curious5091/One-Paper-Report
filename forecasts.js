// 전망치 메뉴. 시트 '전망치' 탭에 쌓인 기관별 경제전망을 나라별로 견준다. 인쇄용 리포트에는 넣지 않는다.
import * as dd from './data.js'
import { esc } from './charts.js'
import { go, tools } from './views.js'

const INDICATORS = { 성장률: '성장률', 물가: '물가상승률', 실업률: '실업률' }
const GLOBAL = ['IMF', 'OECD', '세계은행'] // 모든 나라를 전망하는 기관
const ARTICLE_IV = 'IMF 연례협의' // 정기 전망(WEO) 뒤에 나라별로 고친 IMF 전망
const HOME = ['한국은행', 'KDI', 'Fed', 'ECB', '일본은행'] // 자기 나라만 전망하는 기관

/** 같은 발표분에 고친 값이 뒤에 쌓이면 뒤의 것을 쓴다. */
export function clean(raw) {
  const number = v => v == null || v === '' ? NaN : Number(v)
  const rows = raw.filter(r => r.기관 && r.발표시점 && r.국가 && r.지표)
    .map(r => ({ ...r, 값: number(r.값), 대상연도: number(r.대상연도), 발표시점: String(r.발표시점).trim(), 기준: r.기준 ?? '', 출처: r.출처 ?? '' }))
    .filter(r => Number.isFinite(r.값) && Number.isFinite(r.대상연도))
  const key = r => [r.기관, r.발표시점, r.국가, r.지표, r.대상연도].join('|'), last = new Map(rows.map(r => [key(r), r]))
  return rows.filter(r => last.get(key(r)) === r)
}

/** {기관: [최근 발표시점, 그 직전 발표시점 또는 undefined]} */
const editions = rows => Object.fromEntries([...dd.groupBy(rows, r => r.기관)].map(([who, g]) => [who, dd.unique(g.map(r => r.발표시점)).sort().reverse()]))

/**
 * Map('국가|기관' → {country, who, value, diff, basis, revised}). diff는 직전 전망과의 차이 또는 null.
 * 연례협의가 최근 WEO보다 나중이면 IMF 칸을 그 값으로 바꾸고 WEO와의 차이를 적는다.
 */
function table(rows, indicator, year) {
  const times = editions(rows), out = new Map()
  const values = new Map(rows.filter(r => r.지표 === indicator && r.대상연도 === year).map(r => [[r.국가, r.기관, r.발표시점].join('|'), r]))
  const put = (r, who, issued, revised) => {
    const before = values.get([r.국가, who, issued].join('|'))
    out.set(`${r.국가}|${who}`, { country: r.국가, who, value: r.값, diff: before ? dd.round(r.값 - before.값, 1) : null, basis: r.기준, revised })
  }
  for (const r of values.values()) if (r.기관 !== ARTICLE_IV && r.발표시점 === times[r.기관][0]) put(r, r.기관, times[r.기관][1], '')
  for (const r of [...values.values()].sort(dd.by(r => r.발표시점))) {
    if (r.기관 === ARTICLE_IV && r.발표시점 >= (times.IMF?.[0] ?? '')) put(r, 'IMF', times.IMF?.[0], r.발표시점)
  }
  return out
}

const number = v => dd.fixed(v, 1).replace('-', '−')
const moved = d => d === null ? '' : d === 0 ? '그대로' : `${d > 0 ? '+' : ''}${number(d)}%p`

export function view(state, rows, today) {
  const [thisYear, month] = dd.ymd(today), span = [thisYear, thisYear + 1, thisYear + 2]
  // 하반기에는 다음 해를 먼저 보여준다
  const year = span.find(y => String(y) === state.y) ?? span[month > 6 ? 1 : 0]
  const indicator = Object.hasOwn(INDICATORS, state.f) ? state.f : '성장률', label = INDICATORS[indicator]
  const times = editions(rows), cells = table(rows, indicator, year), all = [...cells.values()], title = `${year}년 ${label} 전망`
  const bar = '<div class="bar second picks-row"><span class="label">지표</span><span class="group main">'
    + Object.entries(INDICATORS).map(([k, v]) => go(state, v, { f: k, y: String(year) }, { on: k === indicator })).join('')
    + '</span></div><div class="bar second"><span class="label">대상 연도</span><span class="group">'
    + span.map(y => go(state, `${y}년`, { f: indicator, y: String(y) }, { on: y === year })).join('') + '</span></div>'
  if (!all.length) return `${bar}<main class="forecast"><section class="panel"><h1>${title}</h1><p>아직 이 연도의 전망이 없습니다.</p></section></main>`

  const present = list => list.filter(w => all.some(c => c.who === w)), columns = present(GLOBAL), home = present(HOME)
  const countries = dd.inOrder(all.map(c => c.country), dd.COUNTRY_ORDER)
  // 기준이 같은 전망을 작은 값부터. 인도는 모두 회계연도라 그대로 견준다
  const ranges = Object.fromEntries(countries.map(c => [c, all.filter(x => x.country === c && (GLOBAL.includes(x.who) || !x.basis))
    .sort((a, b) => a.value - b.value || dd.by(x => x.who)(a, b))]))
  const ends = [...Object.values(ranges).flat().map(x => x.value), 0], low = Math.min(...ends), width = (Math.max(...ends) - low) || 1
  const slots = Math.max(...countries.map(c => home.filter(w => cells.has(`${c}|${w}`)).length))

  const copied = []
  const body = countries.map(c => {
    let tds = columns.map(w => cells.get(`${c}|${w}`)).map(x => x
      ? `<td><b>${number(x.value)}</b><small>${moved(x.diff)}</small>${x.revised ? `<small>연례협의 ${x.revised}</small>` : ''}</td>` : '<td class="none">–</td>').join('')
    const mine = home.map(w => cells.get(`${c}|${w}`)).filter(Boolean)
    for (let i = 0; i < slots; i++) { // 값의 간격이 고르도록 자국 기관도 기관마다 한 칸씩 쓴다
      const x = mine[i]
      tds += !x ? '<td class="own"></td>' : `<td class="own"><span><i>${esc(x.who)}<small>${times[x.who][0]}</small></i><span><b>${number(x.value)}${x.basis ? '<sup>*</sup>' : ''}</b>`
        + `<small>${moved(x.diff)}</small></span></span></td>`
    }
    const r = ranges[c], a = r[0]?.value, b = r.at(-1)?.value
    const text = !r.length ? '' : a === b ? number(a) : `${number(a)} ~ ${number(b)}`
    const strip = !r.length ? '' : `<span class="strip"><i style="left:min(${dd.fixed((a - low) / width * 100, 1)}%, 100% - 4px);width:${dd.fixed((b - a) / width * 100, 1)}%"></i></span>`
    copied.push([c, ...[...columns, ...home].map(w => { const x = cells.get(`${c}|${w}`); return x ? number(x.value) + (HOME.includes(w) && x.basis ? '*' : '') : '' }), text])
    return `<tr><th>${esc(c)}</th>${tds}<td class="range">${strip}<span>${text}</span></td></tr>`
  }).join('')

  const korea = ranges.한국 ?? [], [low1, high1] = [korea[0], korea.at(-1)]
  const lead = korea.length < 2 ? '' : high1.value > low1.value
    ? `한국은 ${number(low1.value)}%(${esc(low1.who)})부터 ${number(high1.value)}%(${esc(high1.who)})까지 ${dd.fixed(high1.value - low1.value, 1)}%p 차이가 납니다.`
    : `한국은 모든 기관이 ${number(low1.value)}%로 봅니다.`
  const inTable = countries.flatMap(c => home.map(w => cells.get(`${c}|${w}`))).filter(x => x?.basis)
  const revised = countries.map(c => cells.get(`${c}|IMF`)).filter(x => x?.revised)
  const firstTime = [...columns, ...home].filter(w => !times[w][1])
  const star = inTable.length ? `* 기준이 달라 전망 범위에서 뺀 값입니다. ${inTable.map(x => `${x.who}: ${x.basis}`).join('. ')}.` : ''
  const note = [
    revised.length && `IMF 칸의 '연례협의'는 정기 전망(${times.IMF[0]}) 뒤에 그 나라와의 연례협의에서 고친 값이고, %p는 정기 전망과의 차이입니다.`,
    all.some(x => x.country === '인도' && x.basis) && '인도는 회계연도(4월~다음 해 3월) 기준입니다.',
    firstTime.length && `직전 정기 전망이 아직 쌓이지 않은 기관: ${firstTime.join(', ')}.`,
    "'–'는 전망이 없거나 공개 데이터에 들어 있지 않은 칸입니다.",
  ].filter(Boolean).join(' ')
  let sources = [...columns, ...home].map(w => `${rows.findLast(r => r.기관 === w).출처}(${times[w][0]})`).join(', ')
  if (revised.length) sources += `, IMF, Article IV Consultation(${revised.map(x => `${x.country} ${x.revised}`).join(', ')})`
  const copy = tools(title, ['국가', ...columns, ...home, '범위'], copied, [star, '단위 %.', note, '출처:', sources].filter(Boolean).join(' '), { chart: false })
  return `${bar}<main class="forecast"><section class="panel"><div class="title"><h1>${title}</h1><p>${lead}</p></div>`
    + `<div class="scroll"><table class="outlook"><thead><tr><th></th>${columns.map(w => `<th>${esc(w)}<small>${times[w][0]}</small></th>`).join('')}`
    + `${slots ? `<th class="own" colspan="${slots}">자국 기관</th>` : ''}<th>전망 범위</th></tr></thead><tbody>${body}</tbody></table></div>`
    + `${star && `<p class="basis">${esc(star)}</p>`}<p class="foot">단위 %. 기관 이름 옆의 연월은 발표 시점, 값 아래의 %p는 같은 기관이 직전에 낸 전망과의 차이입니다. 범위 막대는 모든 나라가 같은 눈금입니다. ${esc(note)}<br>출처: ${esc(sources)}</p>${copy}</section></main>`
}
