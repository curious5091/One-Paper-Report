"""전망치 메뉴. 구글 시트 '전망치' 탭에 쌓인 기관별 경제전망을 나라별로 견준다. 인쇄용 리포트에는 넣지 않는다."""
import pandas as pd

import dashboard_data as dd
from views import esc, go, tools

TAB = '전망치'
INDICATORS = {'성장률': '성장률', '물가': '물가상승률', '실업률': '실업률'}
GLOBAL = ['IMF', 'OECD', '세계은행']  # 모든 나라를 전망하는 기관
HOME = ['한국은행', 'KDI', 'Fed', 'ECB', '일본은행']  # 자기 나라만 전망하는 기관


def clean(raw):
    """같은 발표분에 고친 값이 뒤에 쌓이면 뒤의 것을 쓴다."""
    df = raw.dropna(subset=['기관', '발표시점', '국가', '지표']).copy()
    df['값'], df['대상연도'] = pd.to_numeric(df['값'], errors='coerce'), pd.to_numeric(df['대상연도'], errors='coerce')
    df = df.dropna(subset=['값', '대상연도'])
    df['대상연도'], df['발표시점'] = df['대상연도'].astype(int), df['발표시점'].astype(str).str.strip()
    for column in ('기준', '출처'):
        df[column] = df[column].fillna('').astype(str)
    return df.drop_duplicates(['기관', '발표시점', '국가', '지표', '대상연도'], keep='last')


def editions(df):
    """{기관: (최근 발표시점, 그 직전 발표시점 또는 None)}"""
    out = {}
    for who, group in df.groupby('기관'):
        times = sorted(group['발표시점'].unique(), reverse=True)
        out[who] = (times[0], times[1] if len(times) > 1 else None)
    return out


def choices(state, today):
    """(고를 수 있는 연도, 고른 연도, 고른 지표). 하반기에는 다음 해를 먼저 보여준다."""
    years = [today.year + i for i in range(3)]
    year = int(state.y) if state.y.isdigit() and int(state.y) in years else years[today.month > 6]
    return years, year, state.f if state.f in INDICATORS else '성장률'


def table(df, indicator, year):
    """{(국가, 기관): (값, 직전 전망과의 차이 또는 None, 기준)}"""
    times, picked = editions(df), df[(df['지표'] == indicator) & (df['대상연도'] == year)]
    values = {(r['국가'], r['기관'], r['발표시점']): r for r in picked.to_dict('records')}
    out = {}
    for (country, who, issued), r in values.items():
        if issued == times[who][0]:
            before = values.get((country, who, times[who][1]))
            out[(country, who)] = (r['값'], None if before is None else round(r['값'] - before['값'], 1) + 0.0, r['기준'])
    return out


def _number(v):
    return f'{v:.1f}'.replace('-', '−')


def _moved(diff):
    return '' if diff is None else '그대로' if diff == 0 else f'{diff:+.1f}%p'.replace('-', '−')


def _range(country, cells):
    """기준이 같은 전망의 [(값, 기관)]을 작은 값부터. 인도는 모두 회계연도라 그대로 견준다."""
    return sorted((v, who) for (c, who), (v, _, basis) in cells.items() if c == country and (who in GLOBAL or not basis))


def view(state, df, today):
    years, year, indicator = choices(state, today)
    label, times, cells = INDICATORS[indicator], editions(df), table(df, indicator, year)
    bar = ('<div class="bar second picks-row"><span class="label">지표</span><span class="group main">'
           + ''.join(go(state, v, k == indicator, f=k, y=str(year)) for k, v in INDICATORS.items())
           + '</span></div><div class="bar second"><span class="label">대상 연도</span><span class="group">'
           + ''.join(go(state, f'{y}년', y == year, f=indicator, y=str(y)) for y in years) + '</span></div>')
    if not cells:
        return f'{bar}<main class="forecast"><section class="panel"><h1>{year}년 {label} 전망</h1><p>아직 이 연도의 전망이 없습니다.</p></section></main>'
    columns = [w for w in GLOBAL if any(who == w for _, who in cells)]
    countries = dd.in_order([c for c, _ in cells], dd.COUNTRY_ORDER)
    ranges = {c: _range(c, cells) for c in countries}
    ends = [v for r in ranges.values() for v, _ in r] + [0]
    low, span = min(ends), (max(ends) - min(ends)) or 1

    rows, copied = '', []
    home = [w for w in HOME if any(who == w for _, who in cells)]
    for c in countries:
        tds = ''
        for who in columns:
            cell = cells.get((c, who))
            tds += (f'<td><b>{_number(cell[0])}</b><small>{_moved(cell[1])}</small></td>' if cell else '<td class="none">–</td>')
        own = ''.join(f'<span><i>{esc(w)}<small>{times[w][0]}</small></i><span><b>{_number(cells[(c, w)][0])}{"*" if cells[(c, w)][2] else ""}</b>'
                      f'<small>{_moved(cells[(c, w)][1])}</small></span></span>' for w in home if (c, w) in cells)
        r = ranges[c]
        text = '' if not r else _number(r[0][0]) if r[0][0] == r[-1][0] else f'{_number(r[0][0])} ~ {_number(r[-1][0])}'
        strip = '' if not r else (f'<span class="strip"><i style="left:min({(r[0][0] - low) / span * 100:.1f}%, 100% - 4px);'
                                  f'width:{(r[-1][0] - r[0][0]) / span * 100:.1f}%"></i></span>')
        rows += f'<tr><th>{esc(c)}</th>{tds}<td class="own">{own or "–"}</td><td class="range">{strip}<span>{text}</span></td></tr>'
        copied.append([c] + [_number(cells[(c, w)][0]) + ('*' if w in HOME and cells[(c, w)][2] else '') if (c, w) in cells else ''
                             for w in columns + home] + [text])
    head = ''.join(f'<th>{esc(w)}<small>{times[w][0]}</small></th>' for w in columns)

    lead = ''
    if len(ranges.get('한국', [])) > 1:
        (a, first), (b, last) = ranges['한국'][0], ranges['한국'][-1]
        lead = (f'한국은 {_number(a)}%({esc(first)})부터 {_number(b)}%({esc(last)})까지 {b - a:.1f}%p 차이가 납니다.' if b > a
                else f'한국은 모든 기관이 {_number(a)}%로 봅니다.')
    marked = '. '.join(f'{w}: {cells[(c, w)][2]}' for c in countries for w in home if (c, w) in cells and cells[(c, w)][2])
    first_time = [w for w in columns + home if times[w][1] is None]
    india = any(c == '인도' and basis for (c, _), (_, _, basis) in cells.items())
    note = ' '.join(filter(None, [
        f'* 기준이 달라 범위에서 뺀 값입니다. {marked}.' if marked else '',
        '인도는 회계연도(4월~다음 해 3월) 기준입니다.' if india else '',
        f'직전 전망이 아직 쌓이지 않은 기관: {", ".join(first_time)}.' if first_time else '',
        "'–'는 전망이 없거나 공개 데이터에 들어 있지 않은 칸입니다."]))
    sources = ', '.join(f'{s}({times[w][0]})' for w in columns + home for s in df.loc[df['기관'] == w, '출처'].tail(1))
    title = f'{year}년 {label} 전망'
    copy = tools(title, ['국가', *columns, *home, '범위'], copied, f'단위 %. {note} 출처: {sources}', chart=False)
    return (f'{bar}<main class="forecast"><section class="panel"><div class="title"><h1>{title}</h1><p>{lead}</p></div>'
            f'<div class="scroll"><table class="outlook"><thead><tr><th></th>{head}<th>자국 기관</th><th>전망 범위</th></tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="foot">단위 %. 기관 이름 옆의 연월은 발표 시점, 값 아래의 %p는 같은 기관이 직전에 낸 전망과의 차이입니다. 범위 막대는 모든 나라가 같은 눈금입니다. {esc(note)}<br>출처: {esc(sources)}</p>{copy}</section></main>')
