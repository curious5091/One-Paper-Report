// 구글 시트를 브라우저에서 바로 읽는다. 시트가 '링크가 있는 사용자는 볼 수 있음'이어야 한다.
const SHEET_ID = '1OSzr7Kb0CrfFSXaD60BLoPknJDo28kC1B_L6CgxxMOw'

/** 시트의 날짜 칸은 'Date(2026,11,24)'처럼 오고 달이 0부터 시작한다. */
function plain(value) {
  const d = typeof value === 'string' && /^Date\((\d+),(\d+),(\d+)/.exec(value)
  return d ? `${d[1]}-${String(+d[2] + 1).padStart(2, '0')}-${d[3].padStart(2, '0')}` : value
}

export function rows({ cols, rows }) {
  const names = cols.map(c => c.label.trim())
  return rows.map(r => Object.fromEntries(names.map((n, k) => [n, plain(r.c[k]?.v ?? null)]).filter(([n]) => n)))
}

async function tab(name) {
  const query = new URLSearchParams({ tqx: 'out:json', headers: 1, sheet: name })
  const answer = await fetch(`https://docs.google.com/spreadsheets/d/${SHEET_ID}/gviz/tq?${query}`, { cache: 'no-store', signal: AbortSignal.timeout(20000) })
  if (!answer.ok) throw new Error(`${name}: ${answer.status}`)
  const text = await answer.text(), { status, table } = JSON.parse(text.slice(text.indexOf('{'), text.lastIndexOf('}') + 1))
  if (status !== 'ok') throw new Error(`${name}: ${status}`)
  return rows(table)
}

/** 세 탭을 한꺼번에 읽는다. Database만 꼭 있어야 하고, 나머지는 읽지 못하면 null. */
export async function load() {
  const optional = name => tab(name).catch(e => { console.warn(e.message); return null })
  const [database, other, outlook] = await Promise.all([tab('Database'), optional('자동수집_전기비'), optional('전망치')])
  return { database, other, outlook, readAt: Date.now() }
}
