"""화면 네 개의 HTML. 화면 상태는 State(주소의 값) 하나로만 정해진다."""
import html
from dataclasses import dataclass, replace
from datetime import timedelta
from urllib.parse import urlencode

import pandas as pd

import charts
import dashboard_data as dd
import excel
from charts import signed

MENUS = {'board': '상황판', 'week': '이번 주', 'theme': '주제별', 'country': '국가별', 'forecast': '전망치', 'report': '인쇄용 리포트'}
BASES = {'': '전체', 'yoy': '전동비', 'qoq': '전기비'}
PERIODS = {'1': '1년', '3': '3년', '5': '5년', 'all': '전체'}
BOARD = ['GDP(분기)', '기준금리', 'CPI', '실업률', '수출', '소매판매', '산업생산']
THEMES = {
    '물가·금리': ['기준금리', 'PCE', 'CPI', 'PPI', dd.GAS],
    '성장': ['GDP(연간)', 'GDP(분기)', '소매판매', '산업생산', '건설투자', '설비투자', '부동산투자'],
    '고용': ['실업률', '실질임금'],
    '무역': ['무역수지', '수출', '수입'],
}
NAMES = {'CPI': '소비자물가', 'PPI': '생산자물가', 'PCE': 'PCE 물가', 'GDP(분기)': '성장률(분기)', 'GDP(연간)': '성장률(연간)'}
HEADLINES = {'CPI': '소비자물가 상승률', 'PPI': '생산자물가 상승률', 'PCE': 'PCE 물가 상승률',
             'GDP(분기)': '분기 성장률', 'GDP(연간)': '연간 성장률', '기준금리': '기준금리', '실업률': '실업률', '무역수지': '무역수지'}
FIRST = {'물가·금리': 'CPI', '성장': 'GDP(분기)', '무역': '수출'}  # 주제를 눌렀을 때 먼저 보일 지표
LATE = '회색 막대는 최종 데이터가 타 국가 대비 3개월 이상 늦은 것을 의미.<br>국가명 하단에 해당 기준 시점 표기.'
WEEKDAYS = '월화수목금토일'


def esc(value):
    return html.escape('' if value is None or (not isinstance(value, str) and pd.isna(value)) else str(value))


def name(indicator):
    return NAMES.get(indicator, indicator)


def full_name(s):
    """'한국 소비자물가'. 이름에 이미 EU가 든 비축률에는 나라를 붙이지 않는다."""
    return name(s.indicator) if s.indicator == dd.GAS else f'{s.country} {name(s.indicator)}'


@dataclass(frozen=True)
class State:
    view: str = 'board'
    cell: str = '한국|CPI'
    theme: str = '물가·금리'
    ind: str = 'CPI'
    c: str = ''          # 겹쳐 볼 나라, 쉼표로 구분
    country: str = '한국'
    p: str = '3'
    b: str = ''          # 차트에 보일 기준. 비면 둘 다
    week: str = ''
    f: str = ''          # 전망치의 지표
    y: str = ''          # 전망치의 대상 연도

    @property
    def years(self):
        return None if self.p == 'all' else int(self.p)

    @property
    def picked(self):
        return [c for c in self.c.split(',') if c]


# 메뉴마다 주소에 담는 값
FIELDS = {'board': ('cell', 'p'), 'week': ('week',), 'theme': ('theme', 'ind', 'c', 'p', 'b'), 'country': ('country', 'p', 'b'), 'forecast': ('f', 'y'), 'report': ()}


def read_state(params, book):
    """주소를 읽는다. 없는 메뉴·나라·지표가 적혀 있으면 그 값만 기본값으로 바꾼다."""
    s = State(**{k: params[k] for k in State.__dataclass_fields__ if params.get(k)})
    inds = {i for _, i in book}
    countries = dd.in_order([c for c, _ in book], dd.COUNTRY_ORDER)
    if s.view not in MENUS:
        s = replace(s, view='board')
    if s.p not in PERIODS:
        s = replace(s, p='3')
    if s.b not in BASES:
        s = replace(s, b='')
    if tuple(s.cell.split('|')) not in book:
        s = replace(s, cell='한국|CPI' if ('한국', 'CPI') in book else next(iter(book.values())).key)
    if s.theme not in THEMES:
        s = replace(s, theme='물가·금리')
    options = [i for i in (FIRST.get(s.theme), *THEMES[s.theme]) if i in inds]
    if s.ind not in options and options:
        s = replace(s, ind=options[0])
    if s.country not in countries:
        s = replace(s, country=countries[0])
    return replace(s, c=','.join([c for c in dd.in_order(s.picked, dd.COUNTRY_ORDER) if (c, s.ind) in book][:5]))


def query(state, **changes):
    s = replace(state, **changes)
    return urlencode({'view': s.view, **{k: getattr(s, k) for k in FIELDS[s.view] if getattr(s, k)}})


def go(state, label, on=False, cls='chip', **changes):
    """누르면 주소가 바뀌는 단추."""
    return (f'<button class="{cls}{" on" if on else ""}" data-go="{esc(query(state, **changes))}"'
            f'{" aria-current=true" if on else ""}>{label}</button>')


LOGO = 'https://raw.githubusercontent.com/curious5091/One-Paper-Report/main/app_icon.png'


def top(state, book, test_app):
    menus = ''.join(go(state, m, state.view == k, 'menu', view=k) for k, m in MENUS.items())
    options = ''.join(f'<option value="{esc(c)} {esc(i)}">' for c, i in _ordered(book))
    badge = '<span class="badge">시험용</span>' if test_app else ''
    return (f'<header><b class="brand"><span class="logo"><img src="{LOGO}" alt=""></span>IBK ERI OPER{badge}</b><nav>{menus}</nav>'
            f'<input id="find" list="find-list" placeholder="지표 찾기 (예: 한국 CPI)" aria-label="지표 찾기" autocomplete="off">'
            f'<datalist id="find-list">{options}</datalist></header>')


# 화면을 고칠 때마다 0.01씩 올립니다 (N.NN)
VERSION = '3.17'


def footer(qr_url, read_at):
    return (f'<footer><p><span><b class="onepage">One Page Economic Report</b> - IBK ERI (ver.{VERSION}).<br>Made by curious@ibk.co.kr with ChatGPT / Version up with Gemini, Claude</span>'
            f'<small>DB에서 자료를 읽은 시각 {read_at:%m-%d %H:%M}</small></p>'
            f'<div><img src="{esc(qr_url)}" alt="텔레그램 알림 구독 QR 코드"><b>텔레그램 알림 구독 QR</b></div></footer>')


def _ordered(book):
    return [(c, i) for c in dd.in_order([c for c, _ in book], dd.COUNTRY_ORDER)
            for i in dd.in_order([i for k, i in book if k == c], dd.INDICATOR_ORDER)]


def periods(state):
    return '<span class="label">기간</span><span class="group" aria-label="기간">' + ''.join(go(state, t, state.p == k, p=k) for k, t in PERIODS.items()) + '</span>'


def has_views(items):
    """전동비와 전기비를 나눠 볼 지표인지. 금리·실업률·무역수지와 연간 성장률은 나누지 않는다."""
    return any(s.basis and s.indicator != 'GDP(연간)' for s in items) and any(s.qoq is not None for s in items)


def bases(state):
    """화면의 모든 차트를 한꺼번에 바꾸는 단추."""
    return '<span class="label">차트</span><span class="group" aria-label="차트에 보일 기준">' + ''.join(
        go(state, t, state.b == k, b=k).replace('<button ', f'<button data-all="{k}" ', 1) for k, t in BASES.items()) + '</span>'


def _source(frames, attr=''):
    """차트 제목 옆에 작게 적는 출처. 전동비와 전기비의 출처가 다르면 둘 다 적는다."""
    names = ', '.join(dict.fromkeys(str(f.iloc[-1]['출처']) for f in frames if f is not None and pd.notna(f.iloc[-1]['출처'])))
    return f'<span class="src" title="{esc(names)}"{attr}>{esc(names)}</span>'


def _card(state, s, title, unit, size, note, others=(), main_range=None, bar_range=None, end=None):
    """격자 한 칸. 전체·전동비·전기비 차트를 모두 담아 두고 칸마다 골라 보인다."""
    draw = lambda show, r=None: charts.pair(s, state.years, *size, others, main_range, r, note, end, show)
    small = f'<small>{esc(unit)}</small>' if unit else ''
    value = f'<span class="v"{{}}>{signed(s.indicator, s.last["값"])}{small}</span>'
    sub = f'<div class="cardsub"{{}}><span>{esc(s.last["기준시점_text"])}</span>{second(s, False)}</div>'
    head = go(state, esc(title), cls='plain', view='board', cell=s.key)
    if not s.basis or s.indicator == 'GDP(연간)':
        return f'<div class="card"><div class="cardhead">{head}{_source([s.main])}{value.format("")}</div>{sub.format("")}<div class="picks"></div>{draw("", bar_range)}</div>'
    yoy, qoq = draw('yoy') if s.basis == dd.YOY else '', draw('qoq')
    now = state.b
    at = lambda *keys: f' data-pane="{" ".join(k or "all" for k in keys)}"' + ('' if now in keys else ' hidden')
    none = f'<div class="nodata" style="aspect-ratio: {size[0]} / {sum(size[1:]) + 84}"{{}}>{{}} 자료 없음</div>'
    source = _source([s.main, s.sub])
    if s.sub is not None and s.basis == dd.YOY:  # 전기비만 볼 때는 큰 숫자도 전기비로 바꾼다
        source = _source([s.main, s.sub], at('')) + _source([s.main], at('yoy')) + _source([s.sub], at('qoq'))
        when = '' if s.sub_last['기준시점_text'] == s.last['기준시점_text'] else f" <i>{short_period(s.last, s.sub_last)}</i>"
        value = value.format(at('', 'yoy')) + f'<span class="v"{at("qoq")}>{signed(s.indicator, s.sub_last["값"])}{small and "<small>%</small>"}</span>'
        sub = sub.format(at('', 'yoy')) + (f'<div class="cardsub"{at("qoq")}><span>{esc(s.sub_last["기준시점_text"])}</span>'
                                          f"<span class='q'>{s.basis} <b>{signed(s.indicator, s.last['값'])}</b>{when}</span></div>")
    else:  # 없는 기준을 볼 때는 큰 숫자를 비우고, 있는 값은 이름을 붙여 작게 적는다
        has, lacks = ('yoy', 'qoq') if yoy else ('qoq', 'yoy')
        value = value.format(at('', has)) + f'<span class="v"{at(lacks)}>–</span>'
        sub = sub.format(at('', has)) + (f'<div class="cardsub"{at(lacks)}><span>{esc(s.last["기준시점_text"])}</span>'
                                         f"<span class='q'>{s.basis} <b>{signed(s.indicator, s.last['값'])}</b></span></div>")
    if yoy and qoq:
        panes = f'<div{at("")}>{draw("", bar_range)}</div><div{at("yoy")}>{yoy}</div><div{at("qoq")}>{qoq}</div>'
    elif yoy:
        panes = f'<div{at("", "yoy")}>{yoy}</div>' + none.format(at('qoq'), '전기비')
    else:
        panes = f'<div{at("")}>{draw("", bar_range)}</div><div{at("qoq")}>{qoq}</div>' + none.format(at('yoy'), '전동비')
    missing = {'yoy': not yoy, 'qoq': not qoq}
    tabs = ''.join(f'<button data-pick="{k or "all"}" class="{"on" if k == now else ""}" aria-pressed="{str(k == now).lower()}"'
                   f'{" disabled" if missing.get(k) else ""}>{t}</button>' for k, t in BASES.items())
    return (f'<div class="card" data-card="{esc(s.key)}"><div class="cardhead">{head}{source}{value}</div>{sub}'
            f'<div class="picks" role="group" aria-label="{esc(title)} 차트">{tabs}</div>{panes}</div>')


# --- 가져가기 ---
def tools(title, head, rows, note, chart=True, drawn=()):
    """표 복사, 그래프 저장, 엑셀 단추와 거기에 쓰는 표. 값은 화면과 같은 글자로 담는다."""
    cells = ''.join('<tr>' + ''.join(f'<td>{esc(v)}</td>' for v in r) + '</tr>' for r in rows)
    table = (f'<table class="copy" border="1" hidden><caption>{esc(title)}</caption><thead><tr>'
             + ''.join(f'<th>{esc(h)}</th>' for h in head) + f'</tr></thead><tbody>{cells}</tbody><tfoot><tr>'
             f'<td colspan="{len(head)}">{esc(note)}</td></tr></tfoot></table>')
    save = '<button class="btn" data-do="png">그래프 저장</button>' if chart else ''
    return (f'<div class="tools"><button class="btn main" data-do="copy">표 복사</button>{save}'
            f'<button class="btn" data-do="xlsx" data-name="{esc(title)}" data-file="{excel.build(title, head, rows, note, drawn)}">엑셀</button>'
            f'<button class="btn" data-do="link">링크 복사</button>{table}</div>')


def source_note(items):
    """'출처: 통계청, 한국은행. 기준시점 2026-11' — 붙여 넣은 표와 그림에 남는다."""
    names = []
    for s in items:
        for frame in (s.main, s.sub):
            if frame is not None and pd.notna(frame.iloc[-1]['출처']) and frame.iloc[-1]['출처'] not in names:
                names.append(frame.iloc[-1]['출처'])
    texts = sorted({s.last['기준시점_text'] for s in items})
    when = texts[0] if len(texts) == 1 else f'{texts[0]}~{texts[-1]}'
    converted = ' 미국 수출·수입은 금액을 증가율로 환산.' if any(s.converted for s in items) else ''
    gas = ' 비축률은 유로존이 아닌 EU 전체의 월말 값.' if any(s.indicator == dd.GAS for s in items) else ''
    if any(dd.month_open(s) for s in items):
        gas = gas[:-1] + '이며 이번 달은 최근 집계일 값(전년동월대비는 1년 전 같은 날과의 차이).'
    return f"출처: {', '.join(map(str, names)) or '표기 없음'}. 최신 값의 기준시점 {when}.{converted}{gas}"


def rows_of(items, years):
    """[기준시점, 나라별 (전동비, 전기비)...] 최신 순."""
    head, columns, days = ['기준시점'], [], {}
    for s in items:
        for frame, basis in ((s.main, s.basis), (s.sub, s.sub_basis)):
            if frame is None:
                continue
            frame = dd.last_years(frame, None if s.indicator == 'GDP(연간)' else years)
            head.append(' '.join(x for x in (s.country, s.indicator if len({t.indicator for t in items}) > 1 else '', basis) if x))
            columns.append({t: signed(s.indicator, v) for t, v in zip(frame['기준시점_text'], frame['값'])})
            days.update(zip(frame['기준시점_text'], frame['기준시점']))
    for s in items:
        if s.versus is not None:
            head.append(f'{s.indicator} 전년동월대비(%p)' if len(items) > 1 else '전년동월대비(%p)')
            columns.append({t: signed(s.indicator, v) for t, v in zip(s.versus['기준시점_text'], s.versus['값'])})
    order = sorted(days, key=lambda t: (days[t], t), reverse=True)
    return head, [[t] + [c.get(t, '') for c in columns] for t in order]


# --- 전기비와 직전 대비 ---
def change(indicator, now, before):
    """금리, 실업률, 가스 비축률이 직전 값에서 몇 %p 움직였는지. 다른 지표는 ''."""
    if indicator not in ('기준금리', '실업률', dd.GAS) or before is None or pd.isna(before):
        return ''
    d = round(now - before, 2)
    return f"<s>직전 대비 </s><b>{'+' if d > 0 else '−'}{abs(d):g}%p</b>" if d else '직전과 같음'


def points(d):
    return f"{'+' if d > 0 else '−' if d < 0 else ''}{abs(d):.1f}%p"


def short_period(row, beside):
    """옆에 적힌 값과 시점이 다를 때 쓰는 짧은 시점. 해가 같은 월 자료만 '11월'로 줄인다."""
    same_year = row['기준시점'].year == beside['기준시점'].year and 'Q' not in row['기준시점_text']
    return f"{row['기준시점'].month}월" if same_year else row['기준시점_text']


def second(s, short=True):
    """큰 값 아래에 붙는 작은 값. 전기비가 있으면 전기비, 금리·실업률은 직전 값과의 차이."""
    if s.sub is not None:
        when = f" <i>{short_period(s.sub_last, s.last)}</i>" if s.sub_last['기준시점_text'] != s.last['기준시점_text'] else ''
        return f"<span class='q'>{s.sub_basis} <b>{signed(s.indicator, s.sub_last['값'])}</b>{when}</span>"
    moved = change(s.indicator, s.last['값'], s.prev['값'] if s.prev is not None else None)
    if moved:
        year = dd.versus_last(s)
        year = '' if year is None else f' <span class="y"><s>전년동월대비</s> <b>{points(year)}</b></span>'
        return f"<span class='q'>{moved}{year}</span>"
    if s.basis in (dd.QOQ, dd.ANNUALIZED):
        return f"<span class='q'>{s.basis}</span>"
    if s.basis == dd.YOY and s.indicator != 'GDP(연간)':
        return f"<span class='q none'>전기비 {'–' if short else '자료 없음'}</span>"
    return "<span class='q'></span>"


# --- 상황판 ---
def shade(p):
    return '' if p is None else 'h2' if p >= .9 else 'h1' if p >= .7 else 'l2' if p <= .1 else 'l1' if p <= .3 else 'mid'


def board(state, book, recent):
    head = ''.join(f'<th scope="col">{name(i)}</th>' for i in BOARD)
    body = ''
    for c in dd.in_order([c for c, _ in book], dd.COUNTRY_ORDER):
        body += f'<tr><th scope="row">{go(state, esc(c), cls="plain", view="country", country=c)}</th>'
        for i in BOARD:
            s = book.get((c, i))
            if s is None:
                body += '<td class="empty"></td>'
                continue
            late = f"<em>{s.last['기준시점_text']}</em>" if dd.is_late(s, book) else ''
            on = state.cell == s.key
            body += (f'<td><button class="cell {shade(dd.position(s))}{" on" if on else ""}" data-go="{esc(query(state, cell=s.key))}" '
                     f'aria-label="{esc(c)} {name(i)} {signed(i, s.last["값"])}"><span class="v">{signed(i, s.last["값"])}{late}</span>'
                     f'{second(s)}{charts.spark(s.main)}</button></td>')
        body += '</tr>'
    news = ''.join(
        f'<button class="news" data-go="{esc(query(state, cell=r["국가"] + "|" + r["지표"]))}"><span>{r["발표일"]:%m-%d}</span>'
        f'<span>{esc(r["국가"])} {esc(r["지표"])} <small>{esc(dd.growth_kind(r["기준점"]))}</small></span><b>{signed(r["지표"], r["값"])}</b><span>{signed(r["지표"], r["이전치"])}</span></button>'
        for _, r in recent.head(7).iterrows())
    return (f'<main class="board"><section class="panel"><div class="title"><h1>9개국 지표 상황판</h1>'
            '<p>큰 숫자는 전동비, 작은 숫자는 전기비입니다. 칸 색은 그 나라의 최근 3년 범위에서 지금 값의 위치이며 좋고 나쁨이 아닙니다.</p>'
            '<span class="legend"><i class="l2">낮음</i><i class="mid">중간</i><i class="h2">높음</i></span></div>'
            f'<div class="scroll"><table class="grid"><thead><tr><th></th>{head}</tr></thead><tbody>{body}</tbody></table></div>'
            '<p class="foot">선은 최근 3년 추이. 단위 %. 금리와 실업률은 전기비 대신 직전 값과의 차이를 적습니다. 미국 수출은 금액을 증가율로 환산했습니다.</p></section>'
            f'<aside>{detail(state, book)}<section class="panel"><h2>새로 나온 값</h2><div class="news head"><span>발표일</span><span></span><span>값</span><span>직전</span></div>'
            f'{news or "<p>최근 1년 안에 발표일이 적힌 값이 없습니다.</p>"}</section></aside></main>')


def detail(state, book):
    s = book[tuple(state.cell.split('|'))]
    ago = dd.year_ago(s)
    facts = [f"{s.last['기준시점_text']}", f"직전 {signed(s.indicator, s.prev['값'])} ({s.prev['기준시점_text']})" if s.prev is not None else '',
             f"1년 전 {signed(s.indicator, ago['값'])}" if ago is not None and not dd.month_open(s) else '']  # 월중 값을 1년 전 월말 값과 견주지 않는다
    peers = [o for (c, i), o in book.items() if i == s.indicator and c in dd.COUNTRY_ORDER[:5] and c != s.country
             and o.basis == s.basis and o.unit == s.unit and s.basis not in (dd.QOQ, dd.ANNUALIZED)]
    note = source_note([s])
    head, rows = rows_of([s], state.years)
    title = f'{s.country} {s.indicator}'
    gray = f"회색 선은 {', '.join(dd.in_order([o.country for o in peers], dd.COUNTRY_ORDER))}. " if peers else ''
    return (f'<section class="panel detail take"><div class="title"><h2>{esc(full_name(s))}</h2>'
            f'<button class="star" data-star="{esc(s.key)}" aria-label="자주 보는 지표에 담기">담기</button></div>'
            f'<div class="big"><div><span>{esc(s.basis or "최신 값")}</span><b>{signed(s.indicator, s.last["값"])}</b><small>{esc(s.unit)}</small></div>'
            f'{second_big(s)}</div><p>{esc(", ".join(f for f in facts if f))}</p>'
            f'{periods(state)}{charts.pair(s, state.years, others=[o.main for o in peers], note=note)}'
            f'<p class="foot">{esc(gray + note)}</p>{tools(title, head, rows, note, drawn=excel.plan([s], state.years))}</section>')


def second_big(s):
    if s.sub is not None:
        when = '' if s.sub_last['기준시점_text'] == s.last['기준시점_text'] else f" ({s.sub_last['기준시점_text']})"
        return f'<div class="sub"><span>{s.sub_basis}{when}</span><b>{signed(s.indicator, s.sub_last["값"])}</b><small>%</small></div>'
    if dd.versus_last(s) is not None:
        both = (('직전 대비', round(s.last['값'] - s.prev['값'], 1)) if s.prev is not None else None, ('전년동월대비', dd.versus_last(s)))
        return ''.join(f'<div class="sub"><span>{t}</span><b>{points(d)[:-2]}</b><small>%p</small></div>' for t, d in filter(None, both))
    if s.basis == dd.YOY and s.indicator != 'GDP(연간)':
        return '<div class="sub none"><span>전기비</span><b>–</b><small>자료 없음</small></div>'
    return ''


# --- 이번 주 ---
def week(state, book, recent, missing, meetings, today):
    if recent.empty:
        days, monday = recent, today - timedelta(days=today.weekday())
        first = monday
    else:
        newest = recent['발표일'].iloc[0].date()
        monday = newest - timedelta(days=newest.weekday())
        first = recent['발표일'].iloc[-1].date()
        first -= timedelta(days=first.weekday())
        try:
            asked = pd.Timestamp(state.week).date()
            asked -= timedelta(days=asked.weekday())
            chosen = min(max(asked, first), monday)
        except (ValueError, TypeError):
            chosen = monday
        newest_week, monday = monday, chosen
        days = recent[(recent['발표일'] >= pd.Timestamp(monday)) & (recent['발표일'] < pd.Timestamp(monday + timedelta(days=7)))]
    sunday = monday + timedelta(days=6)
    older = go(state, '이전 주', cls='btn', week=str(monday - timedelta(days=7))) if monday > first else '<button class="btn" disabled>이전 주</button>'
    newer = go(state, '다음 주', cls='btn', week=str(monday + timedelta(days=7))) if not recent.empty and monday < newest_week else '<button class="btn" disabled>다음 주</button>'
    feed = ''
    for day, g in days.groupby('발표일', sort=False):
        feed += (f'<section class="panel"><h2>{day.month}월 {day.day}일 ({WEEKDAYS[day.weekday()]})</h2><table class="feed"><thead><tr><th>지표</th><th>전동비</th><th>전기비</th>'
                 '<th>직전 값</th><th>최근 3년</th><th>단위, 출처</th></tr></thead><tbody>' + ''.join(_release(state, r, book) for _, r in g.iterrows()) + '</tbody></table></section>')
    soon = [m for m in meetings if m['한국시간'][:10] >= str(today)][:6]
    schedule = ''.join(
        f"<li><span>{int(m['한국시간'][5:7])}월 {int(m['한국시간'][8:10])}일 {m['한국시간'][11:]}{' 전후' if m['전후'] else ''}</span><b>{esc(m['국가'])}</b>"
        f"<span>현재 {signed('기준금리', book[(m['국가'], '기준금리')].last['값']) if (m['국가'], '기준금리') in book else '–'}</span></li>" for m in soon)
    stars = ''.join(
        f'<button class="fav" hidden data-fav="{esc(s.key)}" data-go="{esc(query(state, view="board", cell=s.key))}"><span>{esc(c)} {esc(i)}</span>'
        f'{charts.spark(s.main, 90, 24)}<b>{signed(i, s.last["값"])}</b>{second(s)}</button>' for (c, i), s in ((k, book[k]) for k in _ordered(book)))
    note = f'<p class="foot">발표일이 비었거나 잘못 적혀 이 목록에 나오지 않는 최신 값이 {missing}건 있습니다.</p>' if missing else ''
    return (f'<main class="week"><div><div class="lead"><h1>{f"발표 {len(days)}건" if len(days) else "이 주에는 발표된 값이 없습니다"}</h1>'
            f'<p>{monday.month}월 {monday.day}일부터 {sunday.month}월 {sunday.day}일까지. 값은 발표 당시 숫자입니다.</p><span class="right">{older}{newer}</span></div>{feed}{note}</div>'
            f'<aside><section class="panel"><h2>다음 기준금리 결정</h2><p>한국시간 기준</p><ul class="meet">{schedule or "<li>등록된 다음 일정이 없습니다.</li>"}</ul></section>'
            f'<section class="panel"><h2>자주 보는 지표</h2><p id="fav-empty">상황판에서 지표를 고르고 담기를 누르면 여기에 모입니다. 이 브라우저에만 저장됩니다.</p>{stars}</section></aside></main>')


def _release(state, r, book):
    s = book.get((r['국가'], r['지표']))
    i, value = r['지표'], f"<b class='num'>{signed(r['지표'], r['값'])}</b>"
    cols = {dd.YOY: '', dd.QOQ: '', '': ''}
    kind = dd.growth_kind(r['기준점'])
    converted = s is not None and s.converted  # 금액으로 발표된 미국 수출·수입
    cols[dd.QOQ if kind == dd.ANNUALIZED else kind] = value + (' <small>연율</small>' if kind == dd.ANNUALIZED else '')
    note = ''
    if s is not None:
        for frame, basis in ((s.yoy, dd.YOY), (s.qoq, s.qoq_basis)):
            slot = dd.QOQ if basis == dd.ANNUALIZED else basis
            other = dd.at_period(frame, r['기준시점_text'])
            if basis and not cols[slot] and other is not None:
                cols[slot] = f"<span class='num'>{signed(i, other)}</span>" + (' <small>연율</small>' if basis == dd.ANNUALIZED else '')
        if s.last['기준시점_text'] == r['기준시점_text'] and s.basis == kind:
            v = dd.last_years(s.main, 3)['값']
            note = '' if len(v) < 8 or v.max() == v.min() else '최근 3년 중 가장 높음' if s.last['값'] >= v.max() else '최근 3년 중 가장 낮음' if s.last['값'] <= v.min() else ''
    if kind == '' and not converted:
        cols[''] += f" <small>{change(i, r['값'], r['이전치']) or esc(r['기준점'] if r['기준점'] != '-' else '')}</small>"
    shown = None if s is None else s.sub if s.sub is not None and kind == s.sub_basis else s.main
    value_cells = f"<td colspan='2'>{cols['']}</td>" if kind == '' and not converted else f"<td>{cols[dd.YOY] or '–'}</td><td>{cols[dd.QOQ] or '–'}</td>"
    more = f"{esc(r['기준시점_text'])}" + (f", 과거 {r['수정']}개 시점 수정" if r['수정'] else '')
    amount = f"금액 {signed(i, r['값'])}" if converted else ''
    title = go(state, f'{esc(r["국가"])} {esc(i)}', cls='plain', view='board', cell=s.key) if s is not None else f'{esc(r["국가"])} {esc(i)}'
    prev = f"{signed(i, r['이전치'])} <small>{esc(r['이전시점'])}</small>" if pd.notna(r['이전치']) else '–'
    return (f"<tr><td>{title}<small class='line'>{more}</small></td>{value_cells}<td>{prev}</td>"
            f"<td>{charts.spark(shown, 120, 28, charts.MAIN, 1.8) if shown is not None else ''}</td><td>{f'<b>{note}</b><br>' if note else ''}<small>{amount}{esc(r['단위'])}, {esc(r['출처'])}</small></td></tr>")


# --- 주제별 ---
def headline(indicator, items):
    """직전 값과 비교한 나라 수만 센다. 원인은 해석하지 않는다."""
    base = [s for s in items if s.basis not in (dd.QOQ, dd.ANNUALIZED)]
    other = [s.country for s in items if s not in base]
    base = base or items
    up, down, same = dd.moves(base)
    label = HEADLINES.get(indicator, f'{indicator} 증가율' if base[0].basis else indicator)
    ups, downs = ('늘고', '줄어') if indicator == '무역수지' else ('오르고', '내려')
    if up and down:
        title = f'{label}, {len(up)}개국 {ups} {len(down)}개국 {downs}'
    elif up or down:
        title = f"{label}, {len(up or down)}개국 {'올라' if up and ups == '오르고' else '늘어' if up else downs}"
    else:
        title = f'{label}, 직전 값과 모두 같음'
    if len(items) == 1:
        return f"{label if indicator == dd.GAS else items[0].country + ' ' + label}, 직전 값{'보다 오름' if up else '보다 내림' if down else '과 같음'}", '가장 최근 값을 직전 값과 비교했습니다.'
    parts = [f"{t}: {', '.join(c)}." for t, c in (('오른 곳', up), ('내린 곳', down), ('같은 곳', same)) if c]
    if other and len(other) < len(items):
        parts.append(f"전동비가 없는 {', '.join(other)}은(는) 세지 않았습니다.")
    return title, '나라마다 가장 최근 값을 직전 값과 비교했습니다. ' + ' '.join(parts)


def theme(state, book):
    if not any(i == state.ind for _, i in book):
        return f'<main><section class="panel"><p>시트에 {esc(state.theme)} 지표가 없습니다.</p></section></main>'
    items = [book[(c, state.ind)] for c in dd.in_order([c for c, i in book if i == state.ind], dd.COUNTRY_ORDER)]
    inds = {i for _, i in book}
    tabs = ''.join(go(state, t, state.theme == t, 'tab', theme=t, ind=next((i for i in (FIRST.get(t), *v) if i in inds), v[0]), c='') for t, v in THEMES.items())
    chips = ''.join(go(state, name(i), state.ind == i, ind=i, c='') for i in THEMES[state.theme] if i in inds)
    picks = ''
    for s in items:
        on = s.country in state.picked
        after = [c for c in state.picked if c != s.country] if on else [*state.picked, s.country]
        picks += (go(state, esc(s.country), on, c=','.join(after)) if len(after) <= 5
                  else f'<button class="chip" disabled title="다섯 나라까지 고를 수 있습니다">{esc(s.country)}</button>')
    clear = go(state, '모두 보기', cls='plain', c='') if state.picked else ''
    bar = (f'<div class="bar"><nav>{tabs}</nav></div>'
           f'<div class="bar second picks-row"><span class="label">세부 지표</span><span class="group main">{chips}</span></div>'
           f'<div class="bar second"><span class="label">겹쳐 볼 나라</span><span class="group">{picks}</span>{clear}<span class="right">{bases(state) if has_views(items) else ""}{periods(state)}</span></div>')
    title, text = headline(state.ind, items)
    chosen = [s for s in items if s.country in state.picked]
    note = source_note(chosen if len(chosen) > 1 else items)
    left = _overlay(state, chosen, note) if len(chosen) > 1 else _multiples(state, items, note)
    hint = '<p class="foot">한 나라를 더 고르면 한 그래프에 겹쳐 보여줍니다.</p>' if len(chosen) == 1 else ''
    return (f'{bar}<main class="theme"><div class="lead"><h1>{esc(title)}</h1><p>{esc(text)}</p>{hint}</div>{left}<aside>{_ranking(state, items, book)}'
            + (_real(book) if state.ind in ('CPI', '기준금리') else '') + '</aside></main>')


def _multiples(state, items, note):
    same_unit = len({s.unit for s in items}) == 1
    lines = [s for s in items if s.basis not in (dd.QOQ, dd.ANNUALIZED)]
    bars = [s for s in items if s.qoq is not None and s.qoq_basis == dd.QOQ]
    years = None if state.ind == 'GDP(연간)' else state.years
    end = max(f['기준시점'].max() for s in items for f in (s.main, s.sub) if f is not None)
    main_range = charts.value_range(charts.window([s.main for s in lines], years, end)[0]) if lines and same_unit else None
    bar_range = charts.value_range(charts.window([s.qoq for s in bars], years, end)[0], zero=True) if bars else None
    cards = ''
    for s in items:
        others = [o.main for o in lines if o is not s] if same_unit and s in lines else []
        cards += _card(state, s, s.country, '', (300, 112, 62), note, others, main_range, bar_range if s.qoq_basis == dd.QOQ else None, end)
    scale = '눈금은 나라끼리 같고, 회색 선은 나머지 나라입니다.' if same_unit else '나라마다 단위가 달라 눈금도 따로입니다.'
    if len(items) == 1:
        scale = ''
    if has_views(items):
        scale = f'선은 전동비, 막대는 전기비. {scale} 전기비만 볼 때는 나라마다 눈금을 따로 맞춥니다.'
    elif lines and lines[0].basis:
        scale = f'선은 전동비. {scale}'
    head, rows = rows_of(items, state.years)
    return (f'<section class="panel take"><div class="title"><h2>{'나라별 ' if len(items) > 1 else ''}{esc(name(state.ind))}</h2><p>{scale}</p></div>'
            f'<div class="cards">{cards}</div><p class="foot">{esc(note)}</p>{tools(f"나라별 {state.ind}", head, rows, note, drawn=excel.plan(items, state.years))}</section>')


def _overlay(state, items, note):
    names, drawn = ', '.join(s.country for s in items), ()
    title = f'{state.ind} 비교 ({names})'
    if len({s.unit for s in items}) > 1:
        chart = '<p>고른 나라의 단위가 서로 달라 한 그래프에 겹칠 수 없습니다. 아래 표에서 비교해 주세요.</p>'
    else:
        drawn = excel.plan(items, state.years, together=True)
        chart = charts.overlay(items, state.years, title, note, show=state.b if has_views(items) else '')
        chart = chart or f'<p>고른 나라에 견줄 수 있는 {BASES[state.b]} 자료가 없습니다.</p>'
    apart = [f'{s.country}({s.basis if s.sub is None else s.sub_basis})' for s in items if dd.ANNUALIZED in (s.basis, s.sub_basis)]
    missing = [s.country for s in items if s.basis == dd.YOY and s.sub is None]
    more = ''.join([f" {', '.join(apart)}은 계산 방식이 달라 전기비 그래프에서 뺐습니다." if apart else '',
                    f" 전기비 자료가 없는 나라: {', '.join(missing)}." if missing and state.ind != 'GDP(연간)' else ''])
    head, rows = rows_of(items, state.years)
    shown = ''.join('<tr>' + ''.join(f'<td>{esc(v) or "–"}</td>' for v in r) + '</tr>' for r in rows)
    return (f'<section class="panel take"><h2>{esc(names)}</h2>{chart}<p class="foot">{esc(note + more)}</p>{tools(title, head, rows, note, drawn=drawn)}'
            f'<div class="scroll tall"><table class="values"><thead><tr>{"".join(f"<th>{esc(h)}</th>" for h in head)}</tr></thead><tbody>{shown}</tbody></table></div></section>')


def _bar(value, values, group='', text=''):
    """values 중 가장 큰 값에 맞춘 막대 칸. 세로선이 0이고, 음수가 하나라도 있으면 가운데에 온다."""
    plus, bar = not values or min(values) >= 0, text
    if value is not None:
        width = abs(value) / (max(map(abs, values)) or 1) * (96 if plus else 46)
        bar = f'<i class="{"neg" if value < 0 else "pos"}" style="width:{width:.1f}%"></i>'
    return f'<td class="zero{" plus" if plus else ""} {group}"><span class="track">{bar}</span></td>'


NO_VALUE = '<td class="num none {}">–</td>'


def _ranking(state, items, book):
    """전동비 순으로 늘어놓고 전기비를 나란히 둔다."""
    if len({s.unit for s in items}) > 1:
        rows = ''.join(f'<tr><th>{esc(s.country)}</th><td class="num">{signed(s.indicator, s.last["값"])}</td><td><small>{esc(s.unit)}</small></td>'
                       f'<td><small>{esc(s.last["기준시점_text"])}</small></td></tr>' for s in items)
        return f'<section class="panel"><h2>최신 값</h2><p>단위가 달라 순위를 매기지 않습니다.</p><table class="rank">{rows}</table></section>'
    plain = not any(s.basis for s in items)
    order = sorted(items, key=lambda s: (s.basis in (dd.QOQ, dd.ANNUALIZED), -s.last['값']))
    most = [s.last['값'] for s in items if s.basis not in (dd.QOQ, dd.ANNUALIZED)]
    most_q = [s.qoq.iloc[-1]['값'] for s in items if s.qoq_basis == dd.QOQ and s.qoq is not None]
    rows = ''
    for s in order:
        v, late = s.last['값'], dd.is_late(s, book)
        when = f"<small>{esc(s.last['기준시점_text'])}</small>" if late else ''
        first = _bar(None, most, 'yoy') + NO_VALUE.format('yoy') if s.basis in (dd.QOQ, dd.ANNUALIZED) else (
            _bar(v, most, 'yoy') + f'<td class="num yoy">{signed(s.indicator, v)}</td>')
        if plain:
            last = f'<td colspan="2" class="qoq">{second(s)}</td>'
        elif s.qoq is None:
            last = _bar(None, most_q, 'qoq') + NO_VALUE.format('qoq')
        else:
            q = s.qoq.iloc[-1]['값']
            if s.sub is not None and s.sub_last['기준시점_text'] != s.last['기준시점_text']:
                when = f"<small>{s.last['기준시점_text']}, {s.sub_basis}는 {short_period(s.sub_last, s.last)}</small>"
            last = (_bar(q, most_q, 'qoq') if s.qoq_basis == dd.QOQ else _bar(None, most_q, 'qoq', '<small>연율</small>')) + (
                f'<td class="num qoq">{signed(s.indicator, q)}</td>')
        rows += f'<tr class="{"late" if late else ""}"><th>{esc(s.country)}{when}</th>{first}<td class="gap"></td>{last}</tr>'
    head = (f'<tr class="groups"><th></th><th colspan="2" class="yoy">{"최신 값" if plain else "전동비"}</th><td class="gap"></td>'
            f'<th colspan="2" class="qoq">{"변화" if plain else "전기비"}</th></tr>')
    old = (LATE if state.ind not in ('GDP(분기)', 'GDP(연간)') else LATE.replace('3개월', '두 시점')) + '<br>' if 'class="late"' in rows else ''
    foot = '실업률 기준은 나라마다 다릅니다(한국·미국은 계절조정).' if state.ind == '실업률' else ''
    if any(s.qoq_basis == dd.ANNUALIZED for s in items):
        foot = '미국 전기비연율은 전기비를 1년치로 늘린 값이라 막대로 견주지 않습니다.'
    return f'<section class="panel"><h2>최신 값 순위</h2><table class="rank">{head}{rows}</table><p class="foot">{old}{foot}</p></section>'


def _real(book):
    rows = dd.real_rates(book)
    most = [r[3] for r in rows]
    body = ''.join(f'<tr class="{"late" if late else ""}"><th>{esc(c)}{f"<small>{esc(late)}</small>" if late else ""}</th>{_bar(d, most)}'
                   f'<td class="num">{"+" if d > 0 else ""}{signed("기준금리", d)}</td><td><small>{signed("기준금리", r)} − {signed("", p)}</small></td></tr>' for c, r, p, d, late in rows)
    old = f'<p class="foot">{LATE}</p>' if any(r[4] for r in rows) else ''
    return f'<section class="panel"><h2>실질금리 (물가를 뺀 기준금리)</h2><p>기준금리에서 최신 소비자물가 상승률을 뺀 값, %p</p><table class="rank real">{body}</table>{old}</section>'


# --- 국가별 ---
def country(state, book):
    picks = ''.join(go(state, esc(c), c == state.country, country=c) for c in dd.in_order([c for c, _ in book], dd.COUNTRY_ORDER))
    order = [book[(state.country, i)] for i in dd.in_order([i for c, i in book if c == state.country], dd.INDICATOR_ORDER)]
    note = source_note(order)
    cards = ''.join(_card(state, s, name(s.indicator), s.unit, (380, 128, 66), source_note([s])) for s in order)
    head, rows = rows_of(order, state.years)
    return (f'<div class="bar"><span class="group">{picks}</span><span class="right">{bases(state)}{periods(state)}</span></div>'
            f'<main class="country"><section class="panel take"><div class="title"><h1>{esc(state.country)}</h1><p>선은 전동비(금리·실업률·무역수지·비축률은 원래 값), 막대는 전기비입니다. 지표 이름을 누르면 크게 봅니다.</p></div>'
            f'<div class="cards wide">{cards}</div><p class="foot">{esc(note)}</p>{tools(f"{state.country} 주요 지표", head, rows, note, chart=False, drawn=excel.plan(order, state.years))}</section></main>')
