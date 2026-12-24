"""조회 화면에 넣는 SVG 그래프. 글자와 색을 속성으로 직접 넣어 PNG로 저장해도 모양이 같다."""
import html
import json
import math

import pandas as pd

import dashboard_data as dd

INK, MUTED, GRID = '#14233b', '#5d6b80', '#dce2eb'
MAIN, BAR, BAR_LAST, OTHER, SPARK = '#0c4da2', '#9db3d1', '#0c4da2', '#c0c9d6', '#5b6b82'
INSET = 9
STEPS = (.1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000)


def signed(indicator, value):
    return dd.fmt(indicator, value).replace('-', '−')


def text(x, y, content, size=11, fill=MUTED, anchor='start', weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{html.escape(str(content))}</text>')


def spark(frame, w=96, h=22, color=SPARK, width=1.6):
    """최근 3년 추이선. 축이 없으므로 모양만 보여준다."""
    t = dd.timeline(dd.last_years(frame, 3))
    known = t['그림값'].dropna()
    lo, hi = known.min(), known.max()
    span, n = (hi - lo) or 1, max(len(t) - 1, 1)
    points = [(3 + k * (w - 8) / n, None if pd.isna(v) else h - 3 - (v - lo) / span * (h - 6)) for k, v in enumerate(t['그림값'])]
    x, y = [p for p in points if p[1] is not None][-1]
    return (f'<svg class="spark" width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-hidden="true">'
            f'<path d="{_path(points, frame["지표"].iloc[0] == "기준금리")}" fill="none" stroke="{color}" stroke-width="{width}"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{color}"/></svg>')


def _path(points, step=False):
    d, pen = '', False
    for x, y in points:
        if y is None:
            pen = False
            continue
        d += f'M{x:.1f} {y:.1f}' if not pen else f'H{x:.1f}V{y:.1f}' if step else f'L{x:.1f} {y:.1f}'
        pen = True
    return d


def value_range(frames, zero=False):
    values = pd.concat([f['값'] for f in frames])
    lo, hi = float(values.min()), float(values.max())
    if zero:
        lo, hi = min(lo, 0), max(hi, 0)
    pad = (hi - lo) * .08 or 1
    return (lo - pad if lo < 0 or not zero else 0), (hi + pad if hi > 0 or not zero else 0)


class Panel:
    """그래프 한 칸의 좌표계."""

    def __init__(self, x0, x1, left, right, top, bottom, yrange, inset=INSET):
        self.x0, self.span = x0, (x1 - x0).days or 1
        self.left, self.right, self.top, self.bottom = left, right, top, bottom
        self.lo, self.hi = yrange
        self.inset = inset  # 양 끝 막대가 눈금 글자를 덮지 않도록 띄운다

    def x(self, day):
        inner = self.right - self.left - 2 * self.inset
        return self.left + self.inset + (day - self.x0).days / self.span * inner

    def y(self, value):
        return self.bottom - (value - self.lo) / (self.hi - self.lo) * (self.bottom - self.top)

    def grid(self, lines=5):
        step = next((s for s in STEPS if (self.hi - self.lo) / s <= lines), 10000)
        v, out = math.ceil(self.lo / step - 1e-9) * step, ''
        while v <= self.hi + 1e-9:
            y = self.y(v)
            zero = abs(v) < 1e-9
            out += (f'<line x1="{self.left}" x2="{self.right}" y1="{y:.1f}" y2="{y:.1f}" stroke="{"#9aa7ba" if zero else GRID}"/>'
                    + text(self.left - 7, y + 4, f'{0 if zero else round(v, 2):,g}'.replace('-', '−'), anchor='end'))
            v += step
        return out

    def line(self, frame, color, width=2.2, dot=True):
        t = dd.timeline(frame)
        points = [(self.x(a), None if pd.isna(b) else self.y(b)) for a, b in zip(t['기준시점'], t['그림값'])]
        out = f'<path d="{_path(points, frame["지표"].iloc[0] == "기준금리")}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"/>'
        if not dot:
            return out
        # 앞뒤가 비어 선이 이어지지 않는 값은 점으로 보인다
        for k, (x, y) in enumerate(points):
            alone = y is not None and all(points[j][1] is None for j in (k - 1, k + 1) if 0 <= j < len(points))
            if y is not None and (alone or k == len(points) - 1):
                out += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.4" fill="{color}"/>'
        return out

    def bars(self, frame, months):
        slot = (self.right - self.left - 2 * self.inset) / (self.span / 30.44 / months + 1)
        w, zero, out = max(1.5, min(16, slot * .66)), self.y(0), ''
        for n, (day, v) in enumerate(zip(frame['기준시점'], frame['값'])):
            y = self.y(v)
            color = BAR_LAST if n == len(frame) - 1 else BAR
            out += f'<rect x="{self.x(day) - w / 2:.1f}" y="{min(y, zero):.1f}" width="{w:.1f}" height="{max(abs(y - zero), .8):.1f}" fill="{color}"/>'
        return out

    def grouped(self, rows, months):
        """나라별 막대를 시점마다 나란히 세운다. rows는 [(색, 자료)]."""
        slot = (self.right - self.left - 2 * self.inset) / (self.span / 30.44 / months + 1)
        w, zero, out = min(16, slot * .8 / len(rows)), self.y(0), ''
        for n, (color, frame) in enumerate(rows):
            for day, v in zip(frame['기준시점'], frame['값']):
                y, x = self.y(v), self.x(day) + (n - len(rows) / 2) * w
                out += f'<rect x="{x:.1f}" y="{min(y, zero):.1f}" width="{w * .92:.1f}" height="{max(abs(y - zero), .8):.1f}" fill="{color}"/>'
        return out


def time_axis(p, x1, y):
    first, last = p.x0.year, x1.year
    every = max(1, math.ceil((last - first + 1) * 40 / (p.right - p.left)))
    out = ''
    if (x1 - p.x0).days < 500:  # 1년 보기에서는 달을 적는다
        for k in range(0, 13, 3):
            day = p.x0 + pd.DateOffset(months=k)
            if day <= x1:
                out += text(p.x(day), y, f'{day:%y-%m}', anchor='middle')
        return out
    for year in range(first, last + 1):
        day = pd.Timestamp(year, 1, 1)
        if day >= p.x0 and (last - year) % every == 0:
            out += text(p.x(day), y, year, anchor='middle')
    return out


def window(frames, years, end=None):
    """여러 자료를 같은 기간으로 자른다. (자른 자료들, 시작, 끝)

    end까지의 기간에 값이 하나도 없으면 자료가 끝나는 시점에 맞춘다.
    """
    newest = max(f['기준시점'].max() for f in frames)
    if end is None or (years is not None and newest <= end - pd.DateOffset(years=years)):
        end = newest
    cut = [f if years is None else f[f['기준시점'] > end - pd.DateOffset(years=years)] for f in frames]
    known = [f for f in cut if not f.empty]
    return cut, min(f['기준시점'].min() for f in known), end


def _svg(w, h, body, points, title, note):
    return (f'<svg class="chart" viewBox="0 0 {w} {h}" data-w="{w}" data-h="{h}" role="img" aria-label="{html.escape(title)}" '
            f'data-title="{html.escape(title)}" data-note="{html.escape(note)}" '
            f"data-points='{html.escape(json.dumps(points, ensure_ascii=False))}'>{body}</svg>")


def _points(p, groups):
    """마우스를 올렸을 때 보여줄 값. groups는 [(이름, 자료)]."""
    at = {}
    for name, frame in groups:
        ind = frame['지표'].iloc[0] if len(frame) else ''
        for day, label, v in zip(frame['기준시점'], frame['기준시점_text'], frame['값']):
            at.setdefault(day, [round(p.x(day), 1), label, []])[2].append([name, signed(ind, v)])
    return [at[d] for d in sorted(at)]


def pair(series, years=3, w=356, line_h=170, bar_h=84, others=(), main_range=None, bar_range=None, note='', end=None, show=''):
    """위에는 큰 기준(전동비 등)의 선, 아래에는 전기비 막대. 시간축을 함께 쓴다.

    show가 'yoy'면 선만, 'qoq'면 막대만 그린다. 그 자료가 없으면 빈 글자를 돌려준다.
    """
    bars_only = series.basis in (dd.QOQ, dd.ANNUALIZED)
    line = None if bars_only or show == 'qoq' else series.main
    bars = None if show == 'yoy' else series.qoq
    frames = [f for f in (line, bars) if f is not None]
    if not frames:
        return ''
    cut, x0, x1 = window(frames, None if series.indicator == 'GDP(연간)' else years, end)
    line = cut[0] if line is not None else None
    bars = cut[-1] if bars is not None and not cut[-1].empty else None
    left, right, y, body = 40, w - 6, 0, ''
    if bars is None or line is None:  # 한 칸만 그릴 때도 옆 그래프와 높이를 맞춘다
        line_h += bar_h + 36
    groups, p = [], None
    label = series.basis or '값'
    if line is not None and not line.empty:
        other = [f[(f['기준시점'] >= x0) & (f['기준시점'] <= x1)] for f in others]
        other = [f for f in other if not f.empty]
        p = Panel(x0, x1, left, right, 22, 22 + line_h, main_range or value_range([line, *other]))
        body += text(left, 12, f'{label} ({series.unit})', weight=600) + p.grid()
        body += ''.join(p.line(f, OTHER, 1.1, dot=False) for f in other) + p.line(line, MAIN, 2.4)
        groups.append((label, line))
        y = p.bottom + 14
    if bars is not None:
        q = Panel(x0, x1, left, right, y + 22, y + 22 + (bar_h if p else line_h), bar_range or value_range([bars], zero=True))
        body += text(left, y + 12, f'{series.qoq_basis} (%)', weight=600) + q.grid(4) + q.bars(bars, dd.step_months(series.indicator))
        groups.append((series.qoq_basis, bars))
        p, y = p or q, q.bottom + 14
    body += time_axis(p, x1, y + 6)
    return _svg(w, round(y + 12), body, _points(p, groups), f'{series.country} {series.indicator}', note)


def overlay(items, years, title, note, w=820, height=230, show=''):
    """여러 나라를 겹친 그래프. 전동비는 선, 전기비는 막대로 위아래에 나눈다. items는 Series 목록."""
    step = [s for s in items if s.basis not in (dd.QOQ, dd.ANNUALIZED)] if show != 'qoq' else []
    first = [(s.country, s.main) for s in step]
    second = [(s.country, s.qoq) for s in items if s.qoq is not None and s.qoq_basis == dd.QOQ] if show != 'yoy' else []
    frames = [f for _, f in first + second]
    if not frames:
        return ''
    cut, x0, x1 = window(frames, None if items[0].indicator == 'GDP(연간)' else years)
    left, right, y, body, p, groups = 46, w - 84, 0, '', None, []
    months = dd.step_months(items[0].indicator)
    inset = max(INSET, (right - left) / ((x1 - x0).days / 30.44 / months + 1) / 2) if second else INSET
    if not first or not second:
        height = height * 3 // 2
    for label, rows, start in ((step[0].basis or '값' if step else '', first, 0), (dd.QOQ, second, len(first))):
        rows = [(c, cut[start + k]) for k, (c, _) in enumerate(rows) if not cut[start + k].empty]
        if not rows:
            continue
        lines = label != dd.QOQ
        p = Panel(x0, x1, left, right, y + 24, y + 24 + height, value_range([f for _, f in rows], zero=not lines), inset)
        body += text(left, y + 13, label + (f' ({step[0].unit})' if lines else ' (%)'), 12, weight=600) + p.grid(5)
        colors = [dd.COUNTRY_COLORS.get(c, '#666666') for c, _ in rows]
        if lines:
            body += ''.join(p.line(f, color) for color, (_, f) in zip(colors, rows))
            ends = sorted([p.y(f['값'].iloc[-1]), c] for c, f in rows)
            for k in range(1, len(ends)):
                ends[k][0] = max(ends[k][0], ends[k - 1][0] + 15)
            body += ''.join(text(right + 4, a + 4, c, 12, INK, weight=600) for a, c in ends)
        else:
            body += p.grouped([(color, f) for color, (_, f) in zip(colors, rows)], months)
            for k, (color, (c, _)) in enumerate(zip(colors, rows)):  # 막대는 놓인 순서대로 이름을 적는다
                body += (f'<rect x="{right + 6}" y="{p.top + k * 18:.1f}" width="10" height="10" fill="{color}"/>'
                         + text(right + 20, p.top + 9 + k * 18, c, 12, INK, weight=600))
        groups += [(f'{c} {label}'.strip(), f) for c, f in rows]
        y = p.bottom + 20
    body += time_axis(p, x1, y + 4)
    return _svg(w, round(y + 12), body, _points(p, groups), title, note)
