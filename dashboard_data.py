"""조회 앱의 데이터 가공과 그래프 정의. Streamlit이나 구글 시트에 의존하지 않는다."""
from dataclasses import dataclass

import pandas as pd

COUNTRY_ORDER = ['한국', '미국', '중국', '일본', '유로존', '베트남', '인도', '인도네시아', '폴란드']
# 정해진 표시 순서. 화면과 리포트가 모두 따른다. 여기에 없는 지표는 맨 뒤에 온다.
INDICATOR_ORDER = [
    'GDP(연간)', 'GDP(분기)', '기준금리', 'PCE', 'CPI', 'PPI', '실업률', '무역수지', '수출', '수입',
    '소매판매', '산업생산', '건설투자', '설비투자', '부동산투자', '실질임금', 'EU 천연가스 비축률', '단칸'
]
GAS = 'EU 천연가스 비축률'
GAS_YOY = f'{GAS} 전년동월대비'  # 따로 보이지 않고 비축률에 붙인다

# 나라별 고정 색. 한국은 먹색, 나머지는 색각 이상 구분 검사를 통과한 순서
COUNTRY_COLORS = {
    '한국': '#222222', '미국': '#257de0', '중국': '#f47230', '일본': '#00b894', '유로존': '#f2a600',
    '베트남': '#ee7fac', '인도': '#008a17', '인도네시아': '#6a4ce2', '폴란드': '#ec4647',
}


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


YOY, QOQ, ANNUALIZED = '전동비', '전기비', '전기비연율'


def common(values):
    """가장 많이 쓰인 표기. 모두 비었으면 ''."""
    values = values.dropna()
    return values.mode().iloc[0] if len(values) else ''


def growth_kind(basis):
    """증감률의 종류. 당월, 계절조정, '-'처럼 증감률이 아니면 ''."""
    return basis if basis in (YOY, QOQ, ANNUALIZED) else ''


def step_months(indicator):
    return {'GDP(연간)': 12, 'GDP(분기)': 3}.get(indicator, 1)


def period_end(day, months):
    """분기는 끝 달, 연간은 12월로 맞춘다. 같은 분기를 다른 달로 적은 행이 섞여도 한 시점에 놓인다."""
    return day.replace(month=-(-day.month // months) * months)


def parse(raw, today=None):
    """시트 원본의 글자와 날짜를 정리한다. 수정 발표가 겹친 행도 모두 남긴다.

    today를 주면 아직 오지 않은 시점의 행(연도 오타)을 뺀다.
    빈도, 단위, 기준점이 비었거나 빈도가 한두 행만 다르면 같은 지표의 나머지 행을 따른다.
    """
    df = raw.dropna(how='all').copy()
    df.columns = df.columns.astype(str).str.strip()
    for col in ['국가', '지표', '빈도', '단위', '출처', '기준점']:
        df[col] = df[col].astype('object').where(df[col].notna(), None)
        df[col] = pd.Series([(str(v).strip() or None) if v is not None else None for v in df[col]], index=df.index, dtype='object')
    df = df[df['국가'].notna() & df['지표'].notna()]
    df['값'] = pd.to_numeric(df['값'], errors='coerce')
    df['기준시점'] = pd.to_datetime(df['기준시점'], format='%Y-%m', errors='coerce')
    df['발표일'] = pd.to_datetime(df['발표일'], errors='coerce')
    df = df[df['기준시점'].notna() & df['값'].notna()]
    if today is not None:
        now = pd.Timestamp(today).replace(day=1)
        limit = pd.Series([period_end(now, step_months(i)) for i in df['지표']], index=df.index, dtype='datetime64[ns]')
        df = df[df['기준시점'] <= limit]
    if df.empty:
        return df.assign(기준시점_text=pd.Series(dtype='object'))
    groups = df.groupby(['국가', '지표'])
    df['빈도'] = groups['빈도'].transform(lambda v: common(v) or None)
    for col in ['단위', '기준점']:
        df[col] = df[col].fillna(groups[col].transform(lambda v: common(v) or None))
    df['기준시점_text'] = [format_period(*r) for r in zip(df['기준시점'], df['지표'], df['빈도'])]

    # 일본의 '단칸' 지표 제외
    return df[~((df['국가'] == '일본') & df['지표'].str.contains('단칸', regex=False))]


def clean(raw, tie='first', today=None):
    """같은 국가·지표·시점·증감률 종류는 발표일이 가장 늦은 값만 남긴다.

    발표일까지 같으면 tie='first'는 위쪽 행, 'last'는 아래쪽 행을 쓴다.
    """
    df = parse(raw, today)
    df['_행'] = range(len(df))
    df['_종류'] = [growth_kind(b) for b in df['기준점']]
    df = df.sort_values(['국가', '지표', '기준시점', '발표일', '_행'],
                        ascending=[True, True, False, False, tie == 'first'])
    df = df.drop_duplicates(subset=['국가', '지표', '기준시점_text', '_종류'], keep='first')
    return df.drop(columns=['_행', '_종류'])


def primary(df):
    """국가·지표마다 시트에서 주로 쓰는 기준의 행만."""
    if df.empty:
        return df
    kinds = df['기준점'].map(growth_kind)
    return df[kinds == kinds.groupby([df['국가'], df['지표']]).transform(common)]


def fmt(indicator, value):
    if pd.isna(value):
        return '–'
    text = f"{value:,.2f}" if indicator == '기준금리' else f"{value:,.1f}"
    return text[1:] if text.startswith('-') and not text.strip('-0.,') else text  # '-0.0' 방지


def unit_label(unit, basis, indicator=''):
    """'%, 전동비'처럼 단위와 기준을 합친다. 기준이 없으면 단위만."""
    unit = '단위 미입력' if pd.isna(unit) else unit
    if indicator == '기준금리' or pd.isna(basis) or basis in ('', '-'):
        return str(unit)
    return f"{unit}, {basis}"


def align(df, indicator):
    months = step_months(indicator)
    if months == 1:
        return df
    return df.assign(기준시점=[period_end(d, months) for d in df['기준시점']])


def timeline(df):
    """한 국가·한 지표의 자료를 시간순으로 놓고, 빠진 시점을 빈 값으로 채운다.

    '그림값'은 그래프용이다. 기준금리는 다음 결정까지 유지되므로 입력된 두 시점 사이만
    앞의 금리로 잇고, 다른 지표는 빈 채로 두어 선이 끊기게 한다.
    """
    if df.empty:
        return df.assign(그림값=df['값'])
    df = df.sort_values('기준시점')
    ind, freq, country = df['지표'].iloc[0], df['빈도'].iloc[-1], df['국가'].iloc[0]
    months = step_months(ind)
    df = align(df, ind)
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


# --- 전동비와 전기비를 묶은 계열 ---
@dataclass
class Series:
    """한 국가·한 지표. main은 큰 값으로 보여줄 자료, sub는 같은 지표의 다른 기준(없으면 None)."""
    country: str
    indicator: str
    main: pd.DataFrame
    basis: str          # main의 기준. 기준금리·실업률처럼 증감률이 아니면 ''
    unit: str
    sub: pd.DataFrame = None
    sub_basis: str = ''
    converted: bool = False   # 금액을 증가율로 환산한 자료인지
    versus: pd.DataFrame = None  # 비축률의 전년동월대비(%p)

    @property
    def key(self):
        return f"{self.country}|{self.indicator}"

    @property
    def last(self):
        return self.main.iloc[-1]

    @property
    def prev(self):
        return self.main.iloc[-2] if len(self.main) > 1 else None

    @property
    def sub_last(self):
        return self.sub.iloc[-1] if self.sub is not None else None

    @property
    def yoy(self):
        return self.main if self.basis == YOY else None

    @property
    def qoq(self):
        return self.sub if self.sub is not None else self.main if self.basis in (QOQ, ANNUALIZED) else None

    @property
    def qoq_basis(self):
        return self.sub_basis or (self.basis if self.basis != YOY else '')


def _growth(level, months):
    """금액을 months개월 전과 비교한 증가율(%)로 바꾼다. 비교할 달이 없으면 뺀다."""
    amount = level.set_index('기준시점')['값']
    before = level['기준시점'].map(lambda d: amount.get(d - pd.DateOffset(months=months)))
    out = level.assign(값=(level['값'] / pd.to_numeric(before) - 1) * 100, 단위='%')
    return out[out['값'].notna()]


def build(df, extra=None):
    """{(국가, 지표): Series}. extra는 자동수집된 '다른 기준' 자료로, 시트에 있는 값이 우선한다."""
    frames = [df] + ([extra] if extra is not None and not extra.empty else [])
    parts = {}
    for frame in frames:
        for (c, i), g in frame.sort_values('기준시점').groupby(['국가', '지표']):
            g = align(g, i).sort_values('기준시점', kind='stable')
            if (c, i) == ('미국', '수출') or (c, i) == ('미국', '수입'):
                # 2023-01~2024-09는 증가율이 '억USD'로 적혀 있다. 고쳐지면 저절로 포함된다.
                level = g[g['값'].abs() >= 200]
                parts.setdefault((c, i), {}).setdefault(YOY, _growth(level, 12))
                parts[(c, i)].setdefault(QOQ, _growth(level, 1))
                parts[(c, i)]['환산'] = True
                continue
            for kind, rows in g.groupby(g['기준점'].map(growth_kind)):
                parts.setdefault((c, i), {}).setdefault(kind, rows)
    out = {}
    for (c, i), p in parts.items():
        kinds = [k for k in (YOY, '', ANNUALIZED, QOQ) if k in p and not p[k].empty]
        if not kinds:
            continue
        main = p[kinds[0]]
        sub = next((k for k in kinds[1:] if k), None)
        out[(c, i)] = Series(c, i, main, kinds[0], common(main['단위']) or '단위 미입력',
                             p[sub] if sub else None, sub or '', bool(p.get('환산')))
    for key in [k for k in out if k[1] == GAS_YOY]:
        versus, gas = out.pop(key), out.get((key[0], GAS))
        if gas is not None:
            gas.versus = versus.main
    return out


def is_late(series, book):
    """같은 지표의 가장 최근 시점보다 3개월 이상 늦은 자료인지. 분기와 연간은 두 시점 이상."""
    newest = max(s.last['기준시점'] for s in book.values() if s.indicator == series.indicator)
    gap = (newest.year - series.last['기준시점'].year) * 12 + newest.month - series.last['기준시점'].month
    return gap >= max(3, 2 * step_months(series.indicator))


def position(series):
    """최근 3년 최저(0)와 최고(1) 사이에서 지금 값의 위치. 값이 8개보다 적으면 None."""
    v = last_years(series.main, 3)['값']
    if len(v) < 8 or v.max() == v.min():
        return None
    return float((v.iloc[-1] - v.min()) / (v.max() - v.min()))


def year_ago(series):
    day = series.last['기준시점'] - pd.DateOffset(years=1)
    row = series.main[series.main['기준시점'] == day]
    return row.iloc[0] if len(row) else None


def versus_last(series):
    """최신 시점의 전년동월대비(%p). 같은 시점의 값이 없으면 None."""
    return at_period(series.versus, series.last['기준시점_text'])


def month_open(series):
    """비축률처럼 날마다 바뀌는 지표의 마지막 값이 그 달이 끝나기 전에 받은 것인지."""
    last = series.last
    return series.indicator == GAS and last['발표일'] < last['기준시점'] + pd.DateOffset(months=1)


def at_period(frame, text):
    """그 시점의 값. 없으면 None."""
    if frame is None:
        return None
    row = frame.loc[frame['기준시점_text'] == text, '값']
    return row.iloc[0] if len(row) else None


def releases(history, today):
    """최근 1년의 발표 한 건(국가·지표·발표일)마다 한 줄과, 최신 값의 발표일이 없거나 잘못된 건수.

    값은 그날 발표된 가장 최근 시점의 값이고, 직전 값은 그날까지 알려진 값이다.
    """
    rows, missing = [], 0
    now = pd.Timestamp(today)
    since = now - pd.DateOffset(years=1)
    for (c, i), g in history[history['값'].notna()].groupby(['국가', '지표'], sort=False):
        newest = g[g['기준시점'] == g['기준시점'].max()]
        missing += not (newest['발표일'] <= now).any()
        known = g.assign(_d=g['발표일'].where(g['발표일'] <= now, pd.Timestamp.min))
        for day, now_out in g[(g['발표일'] <= now) & (g['발표일'] > since)].groupby('발표일'):
            head = now_out.sort_values('기준시점', kind='stable').iloc[-1]
            same = known['기준점'].map(growth_kind) == growth_kind(head['기준점'])
            before = known[same & (known['기준시점'] < head['기준시점']) & (known['_d'] <= day)]
            before = before.sort_values(['기준시점', '_d'], kind='stable')
            last = before.iloc[-1] if len(before) else None
            older = now_out[now_out['기준시점'] < head['기준시점']]['기준시점']
            rows.append({'국가': c, '지표': i, '발표일': day, '값': head['값'], '기준시점': head['기준시점'],
                         '기준시점_text': head['기준시점_text'], '단위': head['단위'], '기준점': head['기준점'],
                         '출처': head['출처'], '이전치': last['값'] if last is not None else None,
                         '이전시점': last['기준시점_text'] if last is not None else '',
                         '수정': older.nunique()})
    out = pd.DataFrame(rows, columns=['국가', '지표', '발표일', '값', '기준시점', '기준시점_text', '단위', '기준점',
                                      '출처', '이전치', '이전시점', '수정'])
    countries = {c: n for n, c in enumerate(in_order(out['국가'], COUNTRY_ORDER))}
    indicators = {i: n for n, i in enumerate(in_order(out['지표'], INDICATOR_ORDER))}
    out = out.assign(_c=out['국가'].map(countries), _i=out['지표'].map(indicators))
    out = out.sort_values(['발표일', '_c', '_i'], ascending=[False, True, True])
    return out.drop(columns=['_c', '_i']).reset_index(drop=True), missing


def moves(items):
    """직전 값보다 오른 나라, 내린 나라, 같은 나라."""
    up, down, same = [], [], []
    for s in items:
        if s.prev is None:
            continue
        now, before = float(fmt(s.indicator, s.last['값']).replace(',', '')), float(fmt(s.indicator, s.prev['값']).replace(',', ''))
        (up if now > before else down if now < before else same).append(s.country)
    return up, down, same


def real_rates(book):
    """[(국가, 기준금리, 물가 상승률, 차이, 늦은 자료의 시점)] 차이가 큰 순."""
    out = []
    for c in in_order([c for c, _ in book], COUNTRY_ORDER):
        rate, cpi = book.get((c, '기준금리')), book.get((c, 'CPI'))
        if not rate or not cpi or cpi.basis != YOY:
            continue
        late = ', '.join(f"{n} {s.last['기준시점_text']}" for n, s in (('금리', rate), ('물가', cpi)) if is_late(s, book))
        r, p = rate.last['값'], round(cpi.last['값'], 1)  # 화면에 보이는 물가로 뺀다
        out.append((c, r, p, r - p, late))
    return sorted(out, key=lambda t: -t[3])
