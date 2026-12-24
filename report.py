"""인쇄용 리포트(A4 세로 3쪽)의 HTML."""
import html as html_lib
from collections import defaultdict

import pandas as pd

import dashboard_data as dd

LOGO_URL = "https://raw.githubusercontent.com/curious5091/One-Paper-Report/main/ibk_eri_oper.png"
# 업로드하신 QR 코드 이미지의 Raw 링크 설정
QR_CODE_URL = "https://raw.githubusercontent.com/curious5091/One-Paper-Report/main/QR_ibk_eri_bot.png"


def _other_basis(book, value_map, meta):
    """{(국가, 지표): [(기준, {시점: 값})]}. 시트 원래 기준과 다른 쪽만 담는다."""
    out = {}
    for key in value_map:
        s = book.get(key)
        if s is None or key[1] == 'GDP(연간)':
            continue
        for frame, basis in ((s.main, s.basis), (s.sub, s.sub_basis)):
            if frame is None or not basis or basis == meta[key][1]:
                continue
            values = {t: dd.fmt(key[1], v) for t, v in zip(frame['기준시점_text'], frame['값'])}
            out.setdefault(key, []).append((basis + (' 환산' if s.converted else ''), values))
    return out


def _esc(value):
    return html_lib.escape('' if pd.isna(value) else str(value))


def _gdp_rows(country, value_map, meta, others):
    """GDP 표의 행. [(기준, 연간 값, 분기 값)] 전동비 행이 먼저 온다."""
    key_y, key_q = (country, 'GDP(연간)'), (country, 'GDP(분기)')
    rows = {}
    if key_y in value_map:
        rows.setdefault(dd.growth_kind(meta[key_y][1]) or dd.YOY, [{}, {}])[0] = value_map[key_y]
    if key_q in value_map:
        rows.setdefault(dd.growth_kind(meta[key_q][1]) or dd.YOY, [{}, {}])[1] = value_map[key_q]
    for basis, values in others.get(key_q, []):
        rows.setdefault(basis, [{}, {}])[1] = values
    return [(b, *v) for b, v in sorted(rows.items(), key=lambda r: r[0] != dd.YOY)]


def build(df, book, now):
    """df는 정리한 시트 자료, book은 dd.build의 결과, now는 표시할 기준일시."""
    country_order = dd.COUNTRY_ORDER
    indicator_sort_dict = {ind: i for i, ind in enumerate(dd.INDICATOR_ORDER)}
    df = dd.primary(df)
    # Database에 없고 자동수집에만 있는 지표(천연가스 비축률)
    known = set(zip(df['국가'], df['지표']))
    added = [s.main for key, s in book.items() if key not in known]
    if added:
        df = pd.concat([df, *added], ignore_index=True)
    value_map = defaultdict(dict)
    meta = {}

    grouped_obj = df.groupby(['국가', '지표'])
    for (c_name, i_name), group in grouped_obj:
        freq = group['빈도'].iloc[0]
        n = 8 if i_name == 'GDP(분기)' else (4 if freq in ['연도', '분기'] else 12)
        recent_data = group.sort_values('기준시점', ascending=False).head(n)

        key = (c_name, i_name)
        meta[key] = (recent_data.iloc[0]['단위'], recent_data.iloc[0]['기준점'], freq)
        for _, row in recent_data.iterrows():
            val = row['값']
            f_val = f"{float(val):,.2f}" if i_name == '기준금리' else f"{float(val):,.1f}"
            value_map[key][row['기준시점_text']] = f_val

    # 같은 지표의 다른 기준(대부분 전기비, 미국은 전동비)을 원래 행 바로 아래에 붙인다
    others = _other_basis(book, value_map, meta)

    omit_base = {'기준금리'}
    all_found_countries = df['국가'].unique()
    display_order = [c for c in country_order if c in all_found_countries] + [c for c in sorted(all_found_countries) if c not in country_order]

    color_map = {
        '한국': '#f9f9f9', '미국': '#e6f0ff', '중국': '#ffe6e6', 
        '일본': '#f3e6ff', '유로존': '#e6ffe6', 
        '베트남': '#fff7e6', '인도': '#fff7e6', '인도네시아': '#fff7e6', '폴란드': '#fff7e6'
    }

    html = f'''
    <html><head><style>
    @page {{ size: A4 portrait; margin: 12mm 6mm 6mm 6mm; }}
    body {{ font-family: "Malgun Gothic"; font-size: 10pt; color: #000; -webkit-print-color-adjust: exact; }}

    /* [간격 조정] 테이블 자체의 하단 마진 축소 */
    table {{ border-collapse: collapse; width: 100%; margin-bottom: 6px; page-break-inside: avoid; }}
    th, td {{ border: 1px solid black; padding: 1px 2px; font-size: 8pt; text-align: center; color: #000; }}

    /* [간격 조정] 국가명 h3 타이틀의 상하 마진 여백을 슬림하게 축소 */
    h3 {{ margin: 2px 0 6px 0; font-size: 15pt; font-weight: bold; border-left: 6px solid #222; padding-left: 12px; }}

    .print-button-container {{ text-align: left; margin-bottom: 25px; }}
    .print-button {{ padding: 8px 16px; font-weight: bold; cursor: pointer; border: 2px solid #333; background: #fff; border-radius: 4px; }}
    @media print {{ .print-button-container {{ display: none !important; }} }}
    </style></head><body>

    <div class="print-button-container">
        <button class="print-button" onclick="window.print()">🖨️ 인쇄 또는 PDF 저장</button>
    </div>

    <!-- 인쇄용 고해상도 헤더 영역 -->
    <div style="display: flex; align-items: center; justify-content: space-between; border-bottom: 2px solid #000; padding-bottom: 12px; margin-bottom: 35px;">
        <div style="display: flex; align-items: center; gap: 14px;">
            <img src="{LOGO_URL}" style="height:45px;" />
            <div>
                <div style="font-size:20pt; font-weight: bold; color:#000; letter-spacing: -0.5px;">One Page Economic Report - IBK ERI</div>
                <div style="font-size:9pt; color:#444; margin-top: 4px;">기준일시: {now}</div>
            </div>
        </div>
        <div style="text-align: center; min-width: 80px;">
            <img src="{QR_CODE_URL}" style="height: 70px; width: 70px; display: block; margin: 0 auto; border: 1px solid #ccc; padding: 2px; background: #fff;" />
            <span style="font-size: 7.5pt; color: #000; display: block; margin-top: 3px; font-weight: bold;">모바일 봇</span>
        </div>
    </div>
    '''

    triggered_page_2 = False
    triggered_page_3 = False
    countries_printed = 0

    for country in display_order:
        bg_color = color_map.get(country, '#ffffff')
        country_keys = [k for k in value_map if k[0] == country]
        if not country_keys: continue

        if country in ['중국', '일본', '유로존']:
            if not triggered_page_2 and countries_printed > 0:
                html += '<div style="page-break-before: always;"></div>'
                triggered_page_2 = True

        elif country not in ['한국', '미국', '중국', '일본', '유로존']:
            if not triggered_page_3 and countries_printed > 0:
                html += '<div style="page-break-before: always;"></div>'
                triggered_page_3 = True

        countries_printed += 1

        # [간격 조정] 박스 자체의 상하 패딩을 12px에서 5px로 줄여 내부 공백을 타이트하게 조절
        html += f'<div style="background-color:{bg_color}; padding: 5px 12px; margin-bottom:16px; border:1px solid #ddd; page-break-inside: avoid;">'
        html += f'<h3>{_esc(country)}</h3>'

        key_y, key_q = (country, 'GDP(연간)'), (country, 'GDP(분기)')
        show_y = key_y in country_keys
        show_q = key_q in country_keys

        if show_y or show_q:
            p_y = sorted(value_map[key_y].keys(), reverse=True)[:4][::-1] if show_y else []
            p_q = sorted(value_map[key_q].keys(), reverse=True)[:8][::-1] if show_q else []
            html += '<table><tr><th style="width:110px;" rowspan="2">기준</th>'
            if p_y: html += f'<th colspan="{len(p_y)}"><b>GDP(연간)</b> ({_esc(meta[key_y][0])})</th>'
            if p_q: html += f'<th colspan="{len(p_q)}"><b>GDP(분기)</b> ({_esc(meta[key_q][0])})</th>'
            html += '</tr><tr>' + ''.join(f'<th style="white-space: nowrap;">{p}</th>' for p in p_y + p_q) + '</tr>'
            for basis, y_values, q_values in _gdp_rows(country, value_map, meta, others):
                html += f'<tr><td style="text-align:left; padding-left:5px;"><b>{basis}</b></td>'
                html += ''.join(f'<td>{y_values.get(p, "")}</td>' for p in p_y)
                html += ''.join(f'<td>{q_values.get(p, "")}</td>' for p in p_q)
                html += '</tr>'
            html += '</table>'

        other_keys = [k for k in country_keys if k[1] not in ['GDP(연간)', 'GDP(분기)']]
        if other_keys:
            all_p = sorted({p for k in other_keys for p in value_map[k]}, reverse=True)[:12][::-1]
            html += '<table><tr><th style="width:110px;">지표명</th>' + ''.join(f'<th style="white-space: nowrap;">{p}</th>' for p in all_p) + '</tr>'
            for k in sorted(other_keys, key=lambda x: indicator_sort_dict.get(x[1], 99)):
                unit, base, _ = meta[k]
                b_text = f", {_esc(base)}" if k[1] not in omit_base and not pd.isna(base) and base != '-' else ""
                html += f'<tr><td style="text-align:left; padding-left:5px; white-space: nowrap;"><b>{_esc(k[1])}</b> <span style="font-size:7pt;">({_esc(unit)}{b_text})</span></td>'
                html += ''.join(f'<td>{value_map[k].get(p, "")}</td>' for p in all_p)
                html += '</tr>'
                extra = [(f'%, {basis}', values) for basis, values in others.get(k, [])]
                versus = book[k].versus if k in book else None
                if versus is not None:
                    extra.append(('%p, 전년동월대비', {t: dd.fmt(k[1], v) for t, v in zip(versus['기준시점_text'], versus['값'])}))
                for text, values in extra:
                    html += f'<tr><td style="text-align:left; padding-left:16px;"><span style="font-size:7pt;">{text}</span></td>'
                    html += ''.join(f'<td>{values.get(p, "")}</td>' for p in all_p)
                    html += '</tr>'
            html += '</table>'
        html += '</div>'

    html += '<div style="font-size:7.5pt; color:#444;">들여 쓴 행은 같은 지표의 다른 기준입니다. 한국은행 ECOS와 Eurostat에서 자동수집하며, 미국 수출·수입은 금액을 증가율로 환산했습니다.'
    if any(i == dd.GAS for _, i in value_map):
        html += ' EU 천연가스 비축률은 월말 값(이번 달은 최근 집계일 값, 전년동월대비는 1년 전 같은 날과의 차이)이며 출처는 GIE AGSI입니다.'
    html += '</div>'
    html += '</body></html>'
    return html
