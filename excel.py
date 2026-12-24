"""화면의 표와 그래프를 담은 엑셀 파일. 그래프는 엑셀에서 고칠 수 있는 차트다."""
import base64
import io
import math

import xlsxwriter

import dashboard_data as dd
from charts import BAR, GRID, INK, MAIN, MUTED

BESIDE = 2  # 차트가 이보다 많으면 표 옆이 아니라 '그래프' 시트에 모은다


def number(text):
    try:
        return float(str(text).replace(',', '').replace('−', '-'))
    except ValueError:
        return None


def plan(items, years, together=False):
    """그릴 차트 목록 [(제목, 종류, [(이름, 색, 자료)])]. 전동비와 원래 값은 선, 전기비는 막대다.

    together면 여러 나라를 한 차트에 겹친다.
    """
    each, shared = [], {}
    for s in items:
        for frame, basis in ((s.main, s.basis), (s.sub, s.sub_basis)):
            if frame is None:
                continue
            kind = 'column' if basis in (dd.QOQ, dd.ANNUALIZED) else 'line'
            frame = dd.timeline(dd.last_years(frame, None if s.indicator == 'GDP(연간)' else years))
            label = ' '.join(x for x in (s.indicator, basis) if x) + f" ({'%' if kind == 'column' else s.unit})"
            each.append((f'{s.country} {label}', kind, [(basis or s.indicator, BAR if kind == 'column' else MAIN, frame)]))
            if basis != dd.ANNUALIZED:  # 전기비연율은 계산 방식이 달라 다른 나라와 겹치지 않는다
                shared.setdefault((label, kind), []).append((s.country, dd.COUNTRY_COLORS.get(s.country, '#666666'), frame))
    return [(label, kind, series) for (label, kind), series in shared.items()] if together else each


def build(title, head, rows, note, charts=()):
    """'자료' 시트에 표를, 차트가 있으면 그래프와 그 자료를 함께 담아 base64로 돌려준다."""
    out = io.BytesIO()
    book = xlsxwriter.Workbook(out, {'in_memory': True, 'strings_to_formulas': False, 'strings_to_urls': False})
    bold = book.add_format({'bold': True})
    sheet = book.add_worksheet('자료')
    sheet.write_string(0, 0, title, bold)
    sheet.write_string(1, 0, note)
    for k, h in enumerate(head):
        sheet.write_string(3, k, str(h), bold)
    for n, row in enumerate(rows):
        for k, v in enumerate(row):
            _write(sheet, 4 + n, k, v)
    sheet.set_column(0, len(head), 16)
    if charts:
        beside = len(charts) <= BESIDE
        board = sheet if beside else book.add_worksheet('그래프')
        if not beside:
            board.hide_gridlines(2)
            board.write_string(0, 0, title, bold)
            board.write_string(1, 0, f'{note} 차트마다 눈금이 다릅니다.')
        data = book.add_worksheet('그래프 자료')
        data.write_string(0, 0, '그래프가 읽는 자료입니다. 값을 고치면 그래프도 바뀝니다.', bold)
        place, column = _places(charts, len(head) + 1 if beside else 0, beside), 0
        for (name, kind, series), (row, col) in zip(charts, place):
            chart = _chart(book, data, column, name, kind, series)
            board.insert_chart(row, col, chart, {'object_position': 3})
            column += len(series) + 2
    book.close()
    return base64.b64encode(out.getvalue()).decode()


def _write(sheet, row, column, text):
    value = number(text)
    if value is None:
        sheet.write_string(row, column, str(text))
    else:
        sheet.write_number(row, column, value)


def _places(charts, left, beside):
    """차트를 놓을 칸. 표 옆에는 위아래로, '그래프' 시트에는 한 지표를 한 줄에, 선은 왼쪽 막대는 오른쪽에 놓는다."""
    if beside:
        return [(3 + n * 17, left) for n in range(len(charts))]
    out, row, before = [], 3 - 17, None
    for name, kind, _ in charts:
        who = name.rsplit(' (', 1)[0].removesuffix(dd.ANNUALIZED).removesuffix(dd.QOQ).removesuffix(dd.YOY).strip()
        row += 0 if who == before else 17
        out.append((row, 9 if kind == 'column' else 0))
        before = who
    return out


def _chart(book, data, column, name, kind, series):
    """'그래프 자료' 시트에 시간순으로 적고, 그 칸을 읽는 차트를 만든다."""
    days = {}
    for _, _, frame in series:
        days.update(zip(frame['기준시점'], frame['기준시점_text']))
    order = sorted(days)
    data.write_string(2, column, name)
    data.write_string(3, column, '기준시점')
    for n, day in enumerate(order):
        data.write_string(4 + n, column, days[day])
    data.set_column(column, column, 12)
    last = 3 + len(order)
    chart = book.add_chart({'type': kind})
    for k, (label, color, frame) in enumerate(series, 1):
        data.write_string(3, column + k, label)
        for day, v in zip(frame['기준시점'], frame['그림값']):
            if v == v:
                data.write_number(4 + order.index(day), column + k, number(dd.fmt(frame['지표'].iloc[0], v)))
        chart.add_series({
            'name': ['그래프 자료', 3, column + k], 'categories': ['그래프 자료', 4, column, last, column],
            'values': ['그래프 자료', 4, column + k, last, column + k], 'gap': 50, 'overlap': 0,
            **({'line': {'color': color, 'width': 2},
                'marker': {'type': 'circle', 'size': 3, 'fill': {'color': color}, 'border': {'color': color}}} if kind == 'line' else {'fill': {'color': color}, 'border': {'none': True}})})
    font = {'color': MUTED, 'size': 9}
    chart.set_title({'name': name, 'name_font': {'size': 12, 'color': INK}, 'overlay': False})
    chart.set_x_axis({'label_position': 'low', 'num_font': font, 'interval_unit': max(1, -(-len(order) // 8)),
                      'interval_tick': max(1, -(-len(order) // 8)), 'line': {'color': '#9aa7ba'}})
    chart.set_y_axis({**_floor(kind, series), 'num_font': font, 'major_gridlines': {'visible': True, 'line': {'color': GRID}}, 'line': {'none': True}})
    chart.set_legend({'position': 'bottom'} if len(series) > 1 else {'none': True})
    chart.show_blanks_as('gap')
    chart.set_size({'width': 560, 'height': 320})
    return chart


def _floor(kind, series):
    """금리나 실업률처럼 0에서 먼 선은 눈금을 0부터 두지 않아야 움직임이 보인다."""
    values = [v for _, _, f in series for v in f['값'].dropna()]
    low, span = min(values), max(values) - min(values)
    return {'min': math.floor((low - span * .2) * 2) / 2} if kind == 'line' and 0 < span < low else {}
