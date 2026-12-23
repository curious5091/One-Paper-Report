import html as html_lib

import streamlit as st
import gspread
from gspread_dataframe import get_as_dataframe
import pandas as pd
from collections import defaultdict
from google.oauth2.service_account import Credentials
from datetime import datetime
from pytz import timezone

import dashboard_data as dd

# 1. 인증 및 설정
scope = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
credentials = Credentials.from_service_account_info(st.secrets["gcp"], scopes=scope)
gc = gspread.authorize(credentials)

st.set_page_config(page_title="One Page Economic Report - IBK ERI", layout="wide")

# 업로드하신 QR 코드 이미지의 Raw 링크 설정
QR_CODE_URL = "https://raw.githubusercontent.com/curious5091/One-Paper-Report/main/QR_ibk_eri_bot.png"

# 운영 주소가 아닌 곳(시험용 앱)에서는 제목 옆에 표시한다
is_test_app = bool(st.context.url) and 'oper-ibkeri.streamlit.app' not in st.context.url
test_badge = "<span style='font-size:11pt; background:#fff3cd; color:#664d03; border-radius:6px; padding:3px 10px; margin-left:12px; vertical-align:middle; white-space:nowrap;'>시험용</span>" if is_test_app else ""

# [메인 페이지] 화면 표시용 헤더
st.markdown(f"""
    <div style='display: flex; align-items: center; justify-content: space-between; gap: 24px; margin-bottom: 8px;'>
        <div style='display: flex; align-items: center; gap: 14px;'>
            <img src='https://raw.githubusercontent.com/curious5091/One-Paper-Report/main/ibk_eri_oper.png' width='64'/>
            <div>
                <h1 style='font-size:21pt; margin:0; padding:0;'>One Page Economic Report - IBK ERI   (ver.2.1){test_badge}</h1>
                <div style='font-size:9pt; color:#555; margin-top:4px;'>Made by curious@ibk.co.kr with ChatGPT / Version up with Gemini</div>
            </div>
        </div>
        <div style='text-align: center; flex-shrink: 0;'>
            <img src='{QR_CODE_URL}' width='84' style='display: block; margin: 0 auto;'/>
            <span style='font-size:8pt; color:#0b57d0; font-weight: bold;'>모바일 실시간 봇</span>
        </div>
    </div>
""", unsafe_allow_html=True)

if 'view_mode' not in st.session_state:
    st.session_state.view_mode = 'recent'

SHEET_ID = "1OSzr7Kb0CrfFSXaD60BLoPknJDo28kC1B_L6CgxxMOw"


# 2. 데이터 로딩 (정리 규칙은 dashboard_data.clean)
@st.cache_data(ttl=600, show_spinner=False)
def get_clean_data():
    worksheet = gc.open_by_key(SHEET_ID).worksheet("Database")
    return dd.clean(get_as_dataframe(worksheet), today=datetime.now(timezone('Asia/Seoul')).date())


@st.cache_data(ttl=600, show_spinner=False)
def load_qoq_data():
    worksheet = gc.open_by_key(SHEET_ID).worksheet("자동수집_전기비")
    return dd.clean(get_as_dataframe(worksheet), tie='last')


def get_qoq_data():
    """자동수집된 전기비 자료. 읽지 못하면 None을 돌려주고 전기비 선택만 숨긴다.

    실패는 캐시하지 않으므로 다음 조회에서 다시 읽는다.
    """
    try:
        return load_qoq_data()
    except Exception as e:
        print(f"자동수집_전기비 탭을 읽지 못했습니다: {type(e).__name__}")
        return None


TABLE_STYLE = """<style>
.t {border-collapse:collapse; width:100%; font-size:15px; color:#222;}
.t th {text-align:left; font-weight:600; color:#555; font-size:13px; border-bottom:1px solid #bbb; padding:6px 10px; white-space:nowrap;}
.t td {border-bottom:1px solid #e6e6e6; padding:7px 10px; font-variant-numeric:tabular-nums;}
.t .n {text-align:right; white-space:nowrap;}
.t .s {color:#666; font-size:13px;}
</style>"""


def esc(value):
    return html_lib.escape('' if pd.isna(value) else str(value))


def recent_table(rows):
    body = ''
    for _, r in rows.iterrows():
        prev = f"{dd.fmt(r['지표'], r['이전치'])} <span class='s'>({esc(r['이전시점'])})</span>" if pd.notna(r['이전치']) else '–'
        body += (f"<tr><td style='white-space:nowrap'>{r['발표일']:%m-%d}</td><td style='white-space:nowrap'>{esc(r['국가'])}</td>"
                 f"<td style='white-space:nowrap'><b>{esc(r['지표'])}</b></td><td class='s'>{esc(r['기준시점_text'])}</td>"
                 f"<td class='n'><b>{dd.fmt(r['지표'], r['값'])}</b></td><td class='n'>{prev}</td>"
                 f"<td class='s'>{esc(dd.unit_label(r['단위'], r['기준점'], r['지표']))}</td><td class='s'>{esc(r['출처'])}</td></tr>")
    return (f"{TABLE_STYLE}<table class='t'><tr><th>발표일</th><th>국가</th><th>지표</th><th>기준시점</th>"
            f"<th class='n'>값</th><th class='n'>이전치</th><th>단위·기준</th><th>출처</th></tr>{body}</table>")


def summary_table(cells, countries, today):
    """요약표와, 열 제목의 기준과 다른 칸에 대한 주석."""
    basis = {}
    for ind in dd.SUMMARY_INDICATORS:
        labels = [dd.unit_label(r['단위'], r['기준점'], ind) for (_, i), r in cells.items() if i == ind]
        basis[ind] = max(sorted(set(labels)), key=labels.count) if labels else ''
    notes, body = [], ''
    for c in countries:
        body += f"<tr><td style='white-space:nowrap'><b>{esc(c)}</b></td>"
        for ind in dd.SUMMARY_INDICATORS:
            r = cells.get((c, ind))
            if r is None:
                body += "<td class='n'>–</td>"
                continue
            value, mark = dd.fmt(ind, r['값']), ''
            label = dd.unit_label(r['단위'], r['기준점'], ind)
            if ind != '실업률' and label != basis[ind]:
                mark = '*'
                notes.append(f"{c} {ind}: {label}")
            if pd.notna(r['발표일']) and 0 <= (today - r['발표일'].date()).days <= 7:
                value = f"<b>{value}</b>"
            body += f"<td class='n'>{mark}{value} <span class='s'>({esc(r['기준시점_text'])})</span></td>"
        body += '</tr>'
    head = ''.join(f"<th class='n'>{esc(i)} ({esc('%' if i == '실업률' else basis[i])})</th>" for i in dd.SUMMARY_INDICATORS)
    return f"{TABLE_STYLE}<table class='t'><tr><th>국가</th>{head}</tr>{body}</table>", notes


def set_view(mode):
    st.session_state.view_mode = mode


# 상단 버튼
views = [('recent', "🕒 최근 발표"), ('report', "📥 인쇄용 리포트 조회"), ('dashboard', "📊 대시보드 시각화 조회")]
for col, (mode, label) in zip(st.columns([1, 1, 1, 1]), views):
    col.button(label, key=f"view_{mode}", on_click=set_view, args=(mode,), width='stretch',
               type='primary' if st.session_state.view_mode == mode else 'secondary')

PERIODS = {'최근 1년': 1, '최근 3년': 3, '최근 5년': 5, '전체': None}

# 3. 메인 로직 실행부
if st.session_state.view_mode:
    with st.spinner("⏳ 데이터를 처리 중입니다..."):
        try:
            df = get_clean_data()
            now_kst = datetime.now(timezone('Asia/Seoul'))
            now = now_kst.strftime("%Y-%m-%d %H:%M")
            today = now_kst.date()

            # 정렬 기준 정의
            country_order = dd.COUNTRY_ORDER
            indicator_order = dd.INDICATOR_ORDER
            indicator_sort_dict = {ind: i for i, ind in enumerate(indicator_order)}

            # --- [첫 화면] 최근 발표와 주요 지표 요약 ---
            if st.session_state.view_mode == 'recent':
                rows, missing = dd.recent(df, today)
                st.subheader("최근 발표")
                st.html(recent_table(rows.head(10)))
                month = rows[(pd.Timestamp(today) - rows['발표일']).dt.days <= 30]
                if len(month) > 10:
                    with st.expander(f"최근 30일 모두 보기 ({len(month)}건)"):
                        st.html(recent_table(month))
                if missing:
                    st.caption(f"최신 값의 발표일이 비었거나 잘못 적힌 {missing}건은 이 목록에 나오지 않습니다.")

                st.subheader("주요 지표 요약")
                table, notes = summary_table(dd.summary(df), dd.in_order(df['국가'], country_order), today)
                st.html(table)
                st.caption(' · '.join(["굵은 값은 최근 7일 안에 발표된 값입니다."] + [f"* {n}" for n in notes]))

            # --- [MODE 1] 인쇄용 리포트 ---
            elif st.session_state.view_mode == 'report':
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
                th, td {{ border: 1px solid black; padding: 2px; font-size: 8pt; text-align: center; color: #000; }}
                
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
                        <img src="https://raw.githubusercontent.com/curious5091/One-Paper-Report/main/ibk_eri_oper.png" style="height:45px;" />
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
                    html += f'<div style="background-color:{bg_color}; padding: 5px 12px; margin-bottom:24px; border:1px solid #ddd; page-break-inside: avoid;">'
                    html += f'<h3>{country}</h3>'
                    
                    key_y, key_q = (country, 'GDP(연간)'), (country, 'GDP(분기)')
                    show_y = key_y in country_keys
                    show_q = key_q in country_keys
                    
                    if show_y or show_q:
                        p_y = sorted(value_map[key_y].keys(), reverse=True)[:4][::-1] if show_y else []
                        p_q = sorted(value_map[key_q].keys(), reverse=True)[:8][::-1] if show_q else []
                        html += '<table><tr>'
                        if p_y: html += f'<th colspan="{len(p_y)}"><b>GDP(연간)</b> ({meta[key_y][0]})</th>'
                        if p_q: html += f'<th colspan="{len(p_q)}"><b>GDP(분기)</b> ({meta[key_q][0]})</th>'
                        html += '</tr><tr>' + ''.join(f'<th style="white-space: nowrap;">{p}</th>' for p in p_y + p_q) + '</tr><tr>'
                        html += ''.join(f'<td>{value_map[key_y].get(p, "")}</td>' for p in p_y)
                        html += ''.join(f'<td>{value_map[key_q].get(p, "")}</td>' for p in p_q)
                        html += '</tr></table>'

                    other_keys = [k for k in country_keys if k[1] not in ['GDP(연간)', 'GDP(분기)']]
                    if other_keys:
                        all_p = sorted({p for k in other_keys for p in value_map[k]}, reverse=True)[:12][::-1]
                        html += '<table><tr><th style="width:110px;">지표명</th>' + ''.join(f'<th style="white-space: nowrap;">{p}</th>' for p in all_p) + '</tr>'
                        for k in sorted(other_keys, key=lambda x: indicator_sort_dict.get(x[1], 99)):
                            unit, base, _ = meta[k]
                            b_text = f", {base}" if k[1] not in omit_base and not pd.isna(base) and base != '-' else ""
                            html += f'<tr><td style="text-align:left; padding-left:5px;"><b>{k[1]}</b> <span style="font-size:7pt;">({unit}{b_text})</span></td>'
                            html += ''.join(f'<td>{value_map[k].get(p, "")}</td>' for p in all_p)
                            html += '</tr>'
                        html += '</table>'
                    html += '</div>'
                
                html += '</body></html>'
                st.iframe(html, height=1200, width=1700)

            # --- [MODE 2] 대시보드 시각화 ---
            elif st.session_state.view_mode == 'dashboard':
                qoq = get_qoq_data()
                by_country, compare = st.tabs(["국가별 지표", "국가 비교"])

                with by_country:
                    c1, c2, c3 = st.columns([1, 2, 1])
                    target_country = c1.selectbox("국가", dd.in_order(df['국가'], country_order), key='country')
                    period = c2.segmented_control("기간", list(PERIODS), default='최근 3년', required=True, key='period')
                    c_df = df[df['국가'] == target_country]
                    c_qoq = qoq[qoq['국가'] == target_country] if qoq is not None else None
                    use_qoq = False
                    if c_qoq is not None and not c_qoq.empty:
                        use_qoq = c3.segmented_control("비교 기준", ['전동비', '전기비'], default='전동비',
                                                       required=True, key='basis') == '전기비'

                    options = dd.in_order(c_df['지표'], indicator_order)
                    default = [i for i in ['GDP(연간)', 'GDP(분기)', '기준금리', 'CPI'] if i in options]
                    selected = st.multiselect("지표", options, default=default, key=f'indicators_{target_country}')
                    if use_qoq:
                        st.caption("전기비는 자동수집 자료이며 최근 1~2년치만 있습니다. 전기비가 없는 지표는 원래 기준으로 보여줍니다.")
                    if not selected:
                        st.info("지표를 하나 이상 선택하세요.")

                    cols = st.columns(2)
                    for i, ind in enumerate(selected):
                        source = c_qoq if use_qoq and ind in set(c_qoq['지표']) else c_df
                        ind_df = source[source['지표'] == ind].sort_values('기준시점')
                        last = ind_df.iloc[-1]
                        if ind != 'GDP(연간)':
                            ind_df = dd.last_years(ind_df, PERIODS[period])
                        with cols[i % 2]:
                            st.markdown(f"**{ind}** ({dd.unit_label(last['단위'], last['기준점'], ind)})　"
                                        f"최신 **{dd.fmt(ind, last['값'])}** ({last['기준시점_text']}, {last['출처']})")
                            line = dd.timeline(ind_df)[['기준시점_text', '값', '그림값']]
                            st.vega_lite_chart(line, dd.line_spec(ind == '기준금리', line['기준시점_text']), width='stretch', key=f'chart_{ind}')

                with compare:
                    groups = dd.compare_groups(df, qoq)
                    c1, c2 = st.columns([1, 1])
                    names = [n for n, g in groups.items() if g['국가'].nunique() > 1]
                    name = c1.selectbox("지표 (단위와 기준이 같은 나라끼리)", names,
                                        index=next((i for i, n in enumerate(names) if n.startswith('CPI')), 0), key='group')
                    c_period = c2.segmented_control("기간", list(PERIODS), default='최근 3년', required=True, key='compare_period')
                    group = groups[name]
                    ind = group['지표'].iloc[0]
                    available = dd.in_order(group['국가'], country_order)
                    countries = st.multiselect("국가 (최대 5개)", available, default=available[:4],
                                               max_selections=5, key=f'countries_{name}')
                    if not countries:
                        st.info("국가를 하나 이상 선택하세요.")
                    else:
                        countries = dd.in_order(countries, country_order)
                        picked = group[group['국가'].isin(countries)]
                        if ind != 'GDP(연간)':
                            picked = dd.last_years(picked, PERIODS[c_period])
                        lines = pd.concat([dd.timeline(picked[picked['국가'] == c]) for c in countries])
                        lines = lines.sort_values('기준시점', kind='stable')
                        st.vega_lite_chart(lines[['국가', '기준시점_text', '값', '그림값']],
                                           dd.compare_spec(countries, ind == '기준금리', lines['기준시점_text'].unique()), width='stretch', key='compare_chart')
                        absent = [c for c in countries if c not in set(picked['국가'])]
                        if absent:
                            st.caption(f"{', '.join(absent)}: 이 기간에 값이 없습니다.")
                        blank = dd.unlabeled(df, ind, countries)
                        if blank:
                            st.caption(f"시트에 단위나 기준점이 비어 있어 빠진 값: {', '.join(blank[-5:])}")
                        if ind == '실업률':
                            st.caption('기준 표기: ' + ', '.join(
                                f"{c} {b if pd.notna(b) and b != '-' else '표기 없음'}"
                                for c, b in picked.groupby('국가')['기준점'].last().reindex(countries).items()))
                        auto = [c for c in countries if qoq is not None and '전기비)' in name
                                and c in set(qoq.loc[qoq['지표'] == ind, '국가'])]
                        if auto:
                            st.caption(f"{', '.join(auto)}: 자동수집 자료이며 최근 1~2년치만 있습니다.")
                        table = lines.dropna(subset='값').pivot(index='기준시점_text', columns='국가', values='값')
                        table = table.reindex(index=sorted(lines['기준시점_text'].unique(), reverse=True), columns=countries)
                        table = table.map(lambda v: '' if pd.isna(v) else dd.fmt(ind, v)).rename_axis('기준시점')
                        st.dataframe(table, width='stretch', height=320,
                                     column_config={c: st.column_config.TextColumn(alignment='right') for c in countries})

        except Exception as e:
            st.error("데이터 처리 중 오류 발생")
            st.exception(e)
