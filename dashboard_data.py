"""조회 앱의 데이터 가공과 그래프 정의. Streamlit이나 구글 시트에 의존하지 않는다."""
import pandas as pd

COUNTRY_ORDER = ['한국', '미국', '중국', '일본', '유로존', '베트남', '인도', '인도네시아', '폴란드']
INDICATOR_ORDER = [
    'GDP(연간)', 'GDP(분기)', '기준금리', '실업률', 'PCE', 'CPI', 'PPI',
    '무역수지', '수출', '수입', '소매판매', '산업생산', '건설투자', '설비투자', '부동산투자', '실질임금'
]
SUMMARY_INDICATORS = ['GDP(분기)', '기준금리', 'CPI', '실업률']

# 나라별 고정 색. 한국은 먹색, 나머지는 색각 이상 구분 검사를 통과한 순서
COUNTRY_COLORS = {
    '한국': '#222222', '미국': '#257de0', '중국': '#f47230', '일본': '#00b894', '유로존': '#f2a600',
    '베트남': '#ee7fac', '인도': '#008a17', '인도네시아': '#6a4ce2', '폴란드': '#ec4647',
}

# 기준점 표기가 달라도 함께 비교할 수 있는 지표
BASIS_FREE = ('기준금리', '실업률')


def in_order(items, order):
    """order에 있는 것은 그 순서대로, 없는 것은 뒤에 가나다순으로."""
    items = {i for i in items if pd.notna(i)}
    return [i for i in order if i in items] + sorted(items - set(order))


def format_period(date, indicator, freq):
    if pd.isnull(date):
        return ""
    if indicator == 'GDP(분기)' or freq == '분기':
        return f"{date.year} Q{(date.month - 1) // 3 + 1}"
    if indicator == 'GDP(연간)' or freq == '연도':
        return f"{date.year}"
    return date.strftime('%Y-%m')


def clean(raw, tie='first', today=None):
    """시트 원본을 정리한다. 같은 국가·지표·시점은 발표일이 가장 늦은 값만 남긴다.

    발표일까지 같으면 tie='first'는 위쪽 행, 'last'는 아래쪽 행을 쓴다.
    today를 주면 기준시점이 1년 넘게 미래인 행(연도 오타)도 뺀다.
    """
    df = raw.dropna(how='all').copy()
    df.columns = df.columns.str.strip()
    for col in ['국가', '지표', '빈도', '단위', '출처', '기준점']:
        df[col] = df[col].astype('object').where(df[col].notna(), None)
        df[col] = [(str(v).strip() or None) if v is not None else None for v in df[col]]
    df = df[df['국가'].notna() & df['지표'].notna()]
    df['값'] = pd.to_numeric(df['값'], errors='coerce')
    df['기준시점'] = pd.to_datetime(df['기준시점'], format='%Y-%m', errors='coerce')
    df['발표일'] = pd.to_datetime(df['발표일'], errors='coerce')
    df = df[df['기준시점'].notna()]
    if today is not None:
        df = df[df['기준시점'] <= pd.Timestamp(today) + pd.DateOffset(years=1)]
    df['기준시점_text'] = [format_period(*r) for r in zip(df['기준시점'], df['지표'], df['빈도'])]

    df['_행'] = range(len(df))
    df = df.sort_values(['국가', '지표', '기준시점', '발표일', '_행'],
                        ascending=[True, True, False, False, tie == 'first'])
    df = df.drop_duplicates(subset=['국가', '지표', '기준시점_text'], keep='first')
    df = df[df['값'].notna()].drop(columns='_행')

    # 일본의 '단칸' 지표 제외
    return df[~((df['국가'] == '일본') & df['지표'].str.contains('단칸', na=False))]


def fmt(indicator, value):
    if pd.isna(value):
        return '–'
    return f"{value:,.2f}" if indicator == '기준금리' else f"{value:,.1f}"


def unit_label(unit, basis, indicator=''):
    """'%, 전동비'처럼 단위와 기준을 합친다. 기준이 없으면 단위만."""
    unit = '단위 미입력' if pd.isna(unit) else unit
    if indicator == '기준금리' or pd.isna(basis) or basis in ('', '-'):
        return str(unit)
    return f"{unit}, {basis}"


def latest(df):
    """국가·지표별 가장 최근 시점의 행. 바로 앞 값이 이전치, 그 시점이 이전시점."""
    df = df.sort_values('기준시점')
    g = df.groupby(['국가', '지표'])
    df = df.assign(이전치=g['값'].shift(), 이전시점=g['기준시점_text'].shift())
    return df.groupby(['국가', '지표']).tail(1)


def recent(df, today):
    """발표일이 늦은 순의 최신 값 목록과, 발표일이 비었거나 읽을 수 없거나 미래여서 빠진 건수."""
    rows = latest(df)
    total = len(rows)
    rows = rows[rows['발표일'] <= pd.Timestamp(today)]
    missing = total - len(rows)
    countries = {c: i for i, c in enumerate(in_order(rows['국가'], COUNTRY_ORDER))}
    indicators = {c: i for i, c in enumerate(in_order(rows['지표'], INDICATOR_ORDER))}
    rows = rows.assign(_c=rows['국가'].map(countries), _i=rows['지표'].map(indicators))
    rows = rows.sort_values(['발표일', '_c', '_i'], ascending=[False, True, True])
    return rows.drop(columns=['_c', '_i']), missing


def summary(df):
    """{(국가, 지표): 최신 행} — 요약표에 넣는 지표만."""
    rows = latest(df[df['지표'].isin(SUMMARY_INDICATORS)])
    return {(r['국가'], r['지표']): r for r in rows.to_dict('records')}


def timeline(df):
    """한 국가·한 지표의 자료를 시간순으로 놓고, 빠진 시점을 빈 값으로 채운다.

    '그림값'은 그래프용이다. 기준금리는 다음 결정까지 유지되므로 입력된 두 시점 사이만
    앞의 금리로 잇고, 다른 지표는 빈 채로 두어 선이 끊기게 한다.
    """
    if df.empty:
        return df.assign(그림값=df['값'])
    df = df.sort_values('기준시점')
    ind, freq, country = df['지표'].iloc[0], df['빈도'].iloc[-1], df['국가'].iloc[0]
    months = 12 if ind == 'GDP(연간)' else 3 if ind == 'GDP(분기)' else 1
    if months > 1:  # 같은 분기·연도를 다른 달로 적은 행이 섞여도 한 칸에 놓이도록 끝 달로 맞춘다
        ends = [d.replace(month=-(-d.month // months) * months) for d in df['기준시점']]
        df = df.assign(기준시점=ends)
    first, last = df['기준시점'].iloc[0], df['기준시점'].iloc[-1]
    index = pd.date_range(first, last, freq=pd.DateOffset(months=months)).union(df['기준시점'])
    out = df.set_index('기준시점')[['값']].reindex(index).rename_axis('기준시점').reset_index()
    out['국가'], out['지표'] = country, ind
    out['기준시점_text'] = [format_period(d, ind, freq) for d in out['기준시점']]
    out['그림값'] = out['값'].ffill() if ind == '기준금리' else out['값']
    return out


def last_years(df, years):
    """가장 늦은 시점부터 거꾸로 years년. None이면 전체."""
    if years is None or df.empty:
        return df
    return df[df['기준시점'] > df['기준시점'].max() - pd.DateOffset(years=years)]


def compare_groups(df, qoq=None):
    """서로 비교할 수 있는 자료끼리 묶는다. 이름은 '산업생산 (%, 전기비)' 형태."""
    if qoq is not None and not qoq.empty:
        df = pd.concat([df, qoq])
    basis = df['기준점'].where(~df['지표'].isin(BASIS_FREE))
    names = [f"{i} ({unit_label(u, b, i)})" for i, u, b in zip(df['지표'], df['단위'], basis)]
    groups = {n: g for n, g in df.assign(_이름=names).groupby('_이름')}
    rank = {i: n for n, i in enumerate(in_order(df['지표'], INDICATOR_ORDER))}
    order = sorted(groups, key=lambda n: (rank[groups[n]['지표'].iloc[0]], -groups[n]['국가'].nunique(), n))
    # 시트에 이미 있는 값이 자동수집 값보다 우선한다
    return {n: groups[n].drop(columns='_이름').drop_duplicates(['국가', '기준시점_text']) for n in order}


def unlabeled(df, indicator, countries):
    """단위나 기준점이 비어 비교 묶음에 들어가지 못한 값. ['한국 2026-12', ...]"""
    rows = df[(df['지표'] == indicator) & df['국가'].isin(countries)].sort_values('기준시점')
    blank = rows['단위'].isna() | (rows['기준점'].isna() & (indicator not in BASIS_FREE))
    return [f"{c} {t}" for c, t in zip(rows.loc[blank, '국가'], rows.loc[blank, '기준시점_text'])]


def _x_axis(periods):
    # 순서를 직접 지정하지 않으면, 기간을 바꿀 때 브라우저가 이전 축 뒤에 새 시점을 덧붙인다
    return {'field': '기준시점_text', 'type': 'ordinal', 'title': None, 'sort': None,
            'scale': {'domain': list(periods)},
            'axis': {'labelAngle': 0, 'labelOverlap': 'greedy', 'labelSeparation': 8}}


def _line_mark(step):
    mark = {'type': 'line', 'strokeWidth': 2, 'invalid': 'break-paths-filter-domains'}
    return {**mark, 'interpolate': 'step-after'} if step else mark


def _y_axis(step):
    return {'field': '그림값', 'type': 'quantitative', 'title': None,
            'axis': {'format': '.2f' if step else ',.1f'}, 'scale': {'zero': False, 'padding': 16}}


def line_spec(step, periods):
    """한 계열 그래프. step이면 계단형(기준금리), periods는 가로축 시점의 순서."""
    color = {'value': COUNTRY_COLORS['미국']}
    x, y = _x_axis(periods), _y_axis(step)
    point = {**y, 'field': '값'}
    return {
        'height': 260,
        'layer': [
            {'mark': _line_mark(step), 'encoding': {'x': x, 'y': y, 'color': color}},
            {'transform': [{'filter': 'isValid(datum["값"])'}],
             'mark': {'type': 'point', 'filled': True, 'size': 40, 'opacity': 1},
             'encoding': {'x': x, 'y': point, 'color': color,
                          'tooltip': [{'field': '기준시점_text', 'title': '기준시점'},
                                      {'field': '값', 'type': 'quantitative', 'format': ',.2f' if step else ',.1f'}]}},
        ],
    }


def compare_spec(countries, step, periods):
    """여러 나라를 겹친 그래프. 마우스를 올리면 그 시점의 모든 나라 값을 함께 보여준다."""
    x, y = _x_axis(periods), _y_axis(step)
    color = {'field': '국가', 'type': 'nominal', 'title': None,
             'scale': {'domain': countries, 'range': [COUNTRY_COLORS.get(c, '#666666') for c in countries]},
             'legend': {'orient': 'top', 'labelFontSize': 13, 'symbolStrokeWidth': 3}}
    fmt_ = ',.2f' if step else ',.1f'
    return {
        'height': 380,
        'layer': [
            {'mark': _line_mark(step), 'encoding': {'x': x, 'y': y, 'color': color}},
            {'transform': [{'filter': 'isValid(datum["값"])'}],
             'mark': {'type': 'point', 'filled': True, 'size': 36, 'opacity': 1},
             'encoding': {'x': x, 'y': {**y, 'field': '값'}, 'color': color}},
            {'transform': [{'filter': 'isValid(datum["값"])'},
                           {'pivot': '국가', 'value': '값', 'groupby': ['기준시점_text']}],
             'params': [{'name': 'hover', 'select': {'type': 'point', 'on': 'pointerover', 'nearest': True,
                                                     'fields': ['기준시점_text'], 'clear': 'pointerout'}}],
             'mark': {'type': 'rule', 'color': '#888888', 'strokeWidth': 1},
             'encoding': {'x': x,
                          'opacity': {'condition': {'param': 'hover', 'empty': False, 'value': 0.6}, 'value': 0},
                          'tooltip': [{'field': '기준시점_text', 'title': '기준시점'}] +
                                     [{'field': c, 'type': 'quantitative', 'format': fmt_} for c in countries]}},
        ],
    }
