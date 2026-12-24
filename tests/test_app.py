import base64
import io
import json
import zipfile
from unittest import mock

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import dashboard_data as dd
import excel
import report
import views

COLS = ["국가", "지표", "빈도", "기준시점", "값", "단위", "발표일", "출처", "기준점"]
MONTHS = [f"2026-{m}" for m in range(1, 12)]


def database():
    rows = []
    for c in ["한국", "미국", "유로존"]:
        for i, m in enumerate(MONTHS):
            rows.append((c, "CPI", "매월", m, 2 + i / 10, "%", "2026-12-10", "통계청", "전동비"))
            rows.append((c, "기준금리", "수시", m, 3, "%", None, "중앙은행", "-"))
    rows += [("한국", "설비투자", "매월", m, 5, "%", "2026-12-01", "통계청", "전동비") for m in MONTHS]
    rows += [("한국", "GDP(연간)", "연도", "2025", 1.1, "%", "2026-10-27", "한국은행", "전동비"),
             ("미국", "PCE", "매월", "2026-11", 2.8, "%", "2026-12-20", "<b>BEA</b>", "전동비")]
    return pd.DataFrame(rows, columns=COLS)


def qoq():
    return pd.DataFrame([("한국", "CPI", "매월", m, 0.2, "%", "2026-12-23", "한국은행", "전기비") for m in MONTHS], columns=COLS)


@pytest.fixture
def run():
    patches = []

    def start(qoq_sheet, **params):
        def read(sheet):
            if sheet == "Database":
                return database()
            if qoq_sheet is None:
                raise RuntimeError("no tab")
            return qoq_sheet
        client = mock.Mock()
        client.open_by_key.return_value.worksheet.side_effect = lambda name: name
        for target, kw in [("google.oauth2.service_account.Credentials.from_service_account_info", {}),
                           ("gspread.authorize", {"return_value": client}),
                           ("gspread_dataframe.get_as_dataframe", {"side_effect": read})]:
            p = mock.patch(target, **kw)
            p.start()
            patches.append(p)
        st.cache_data.clear()
        st.cache_resource.clear()
        at = AppTest.from_file("../app.py", default_timeout=30)
        at.secrets["gcp"] = {}
        for k, v in params.items():
            at.query_params[k] = v
        at.run()
        assert not at.exception, at.exception
        return at

    yield start
    for p in patches:
        p.stop()


def page(at):
    """화면 부품에 넘긴 HTML."""
    return json.loads(at.get("bidi_component")[0].proto.json)["html"]


@pytest.mark.parametrize("view, words", [
    ("board", ["9개국 지표 상황판", "한국 소비자물가", "전기비 <b>0.2</b>"]),
    ("week", ["다음 기준금리 결정", "자주 보는 지표", "&lt;b&gt;BEA&lt;/b&gt;"]),
    ("theme", ["나라별 소비자물가", "최신 값 순위", "실질금리 (물가를 뺀 기준금리)"]),
    ("country", ["소비자물가", "설비투자"]),
    ("forecast", ["전망치 자료를 읽지 못했습니다"]),
    ("report", ["인쇄용 리포트"]),
])
def test_every_menu_opens(run, view, words):
    text = page(run(qoq(), view=view))
    for w in words:
        assert w in text
    assert "<b>BEA</b>" not in text


def test_wrong_address_falls_back_to_defaults(run):
    text = page(run(qoq(), view="theme", theme="없음", ind="<x>", c="프랑스,한국,한국", p="99"))
    assert "나라별 소비자물가" in text and "<x>" not in text


def test_overlay_shows_both_bases_and_caps_countries(run):
    text = page(run(qoq(), view="theme", ind="CPI", c="한국,미국"))
    assert "한국 전동비" in text and "한국 전기비" in text and "전기비 자료가 없는 나라: 미국" in text


def test_missing_qoq_tab_keeps_the_rest(run):
    text = page(run(None))
    assert "전기비 자료를 읽지 못해" in text and "9개국 지표 상황판" in text


def test_report_puts_qoq_under_yoy():
    df = dd.clean(database())
    text = report.build(df, dd.build(df, dd.clean(qoq())), "2026-12-23 17:00")
    assert text.index("<b>CPI</b>") < text.index("%, 전기비") < text.index("<b>설비투자</b>")
    assert "2026-12-23 17:00" in text


def test_report_labels_us_gdp_basis():
    rows = [("미국", "GDP(분기)", "분기", f"2026-{m}", 4.3, "%", "2026-11-25", "BEA", "전기비연율") for m in (3, 6, 9)]
    extra = [(*r[:4], 2.3, *r[5:8], "전동비") for r in rows]
    df = dd.clean(pd.DataFrame(rows, columns=COLS))
    text = report.build(df, dd.build(df, dd.clean(pd.DataFrame(extra, columns=COLS))), "")
    assert text.index("<b>전동비</b>") < text.index("<td>2.3</td>") < text.index("<b>전기비연율</b>") < text.index("<td>4.3</td>")


def test_excel_keeps_numbers_as_numbers():
    data = base64.b64decode(excel.build("제목", ["기준시점", "값"], [["2026-11", "−1,216.6"], ["2026-10", ""]], "출처"))
    sheet = zipfile.ZipFile(io.BytesIO(data)).read("xl/worksheets/sheet1.xml").decode()
    assert "<v>-1216.6</v>" in sheet


def test_report_escapes_cells_and_uses_the_common_basis():
    rows = [("미국", "GDP(분기)", "분기", f"2026-{m}", 4.3, "%", "2026-11-25", "BEA", b) for m, b in ((3, "전기비연율"), (6, "전기비연율"), (9, None))]
    rows.append(("<img src=x>", "CPI", "매월", "2026-11", 1, "<i>", "2026-12-01", "x", "전동비"))
    df = dd.clean(pd.DataFrame(rows, columns=COLS))
    text = report.build(df, dd.build(df), "")
    assert "<b>전동비</b>" not in text and "<b>전기비연율</b>" in text
    assert "<img src=x>" not in text and "(<i>" not in text


def test_board_news_names_the_basis(run):
    assert "미국 PCE <small>전동비</small>" in page(run(qoq()))


def card(text, key):
    return text.split(f'data-card="{key}"')[1].split('<div class="card"')[0]


def test_chart_basis_in_the_address(run):
    both, only = (page(run(qoq(), view="theme", ind="CPI", b=b)) for b in ("", "qoq"))
    korea = card(only, "한국|CPI")
    assert '<div data-pane="qoq"><svg' in korea and '<div data-pane="all" hidden>' in korea
    assert '<div data-pane="all"><svg' in card(both, "한국|CPI")
    assert '<span class="v" data-pane="qoq">0.2</span>' in korea  # 큰 숫자도 전기비


def test_missing_basis_is_not_mislabeled(run):
    usa = card(page(run(qoq(), view="theme", ind="CPI", b="qoq")), "미국|CPI")
    assert '<span class="v" data-pane="qoq">–</span>' in usa and "전기비 자료 없음" in usa
    assert 'data-pick="qoq" class="on" aria-pressed="true" disabled' in usa


def test_no_basis_switch_for_policy_rate(run):
    text = page(run(qoq(), view="theme", ind="기준금리", b="qoq"))
    assert "data-pick" not in text and "data-all" not in text and 'class="chart"' in text


def test_overlay_draws_only_the_chosen_basis(run):
    chart = page(run(qoq(), view="theme", ind="CPI", c="한국,미국", b="yoy")).split('<svg class="chart"')[1].split("</svg>")[0]
    assert "전동비 (%)" in chart and "전기비 (%)" not in chart


def excel_parts(text):
    data = text.split('data-do="xlsx"')[1].split('data-file="')[1].split('"')[0]
    book = zipfile.ZipFile(io.BytesIO(base64.b64decode(data)))
    return [book.read(n).decode() for n in sorted(book.namelist()) if n.startswith("xl/charts/chart")]


def test_excel_has_a_line_for_yoy_and_bars_for_qoq(run):
    line, bars = excel_parts(page(run(qoq(), view="board", cell="한국|CPI")))
    assert "<c:lineChart>" in line and "한국 CPI 전동비 (%)" in line
    assert "<c:barChart>" in bars and "한국 CPI 전기비 (%)" in bars


def test_excel_charts_follow_the_screen(run):
    assert len(excel_parts(page(run(qoq(), view="theme", ind="CPI")))) == 4  # 세 나라 전동비와 한국 전기비
    line, bars = excel_parts(page(run(qoq(), view="theme", ind="CPI", c="한국,미국")))
    assert line.count("<c:ser>") == 2 and bars.count("<c:ser>") == 1


def gas(published):
    return dd.clean(pd.DataFrame([("유로존", dd.GAS, "매월", f"{y}-{m}", v, "%", published, "GIE AGSI(EU 전체)", "-")
                                  for y, m, v in ((2025, 12, 62), (2026, 11, 64.5), (2026, 12, 55.2))], columns=COLS))


def test_gas_storage_appears_and_is_labeled_as_eu(run):
    text = page(run(gas("2026-12-24"), view="board", cell=f"유로존|{dd.GAS}"))
    assert "유로존이 아닌 EU 전체" in text and "이번 달은 최근 집계일 값" in text
    df = dd.clean(database())
    text = report.build(df, dd.build(df, gas("2026-12-24")), "")
    assert "<b>EU 천연가스 비축률</b>" in text and "<td>55.2</td>" in text


def test_gas_storage_compares_with_last_year_only_after_the_month_ends():
    for published, shown in (("2026-12-31", False), ("2027-01-02", True)):
        s = dd.build(gas(published))["유로존", dd.GAS]
        assert dd.month_open(s) is not shown
        assert ("1년 전 62.0" in views.detail(views.State(cell=s.key), {("유로존", dd.GAS): s})) is shown


def test_single_country_headline():
    assert views.headline(dd.GAS, [dd.build(gas("2026-12-24"))["유로존", dd.GAS]])[0] == "EU 천연가스 비축률, 직전 값보다 내림"


def test_gas_storage_shows_change_from_last_year_beside_the_last_move(run):
    diff = pd.DataFrame([("유로존", dd.GAS_YOY, "매월", "2026-12", -11.7, "%p", "2026-12-24", "GIE AGSI", "-")], columns=COLS)
    extra = pd.concat([gas("2026-12-24"), dd.clean(diff)])
    book = dd.build(dd.clean(database()), extra)
    assert ("유로존", dd.GAS_YOY) not in book
    text = views.second(book["유로존", dd.GAS])
    assert "−9.3%p" in text and "−11.7%p" in text
    assert "%p, 전년동월대비" in report.build(dd.clean(database()), book, "")
    assert "전년동월대비(%p)" in views.rows_of([book["유로존", dd.GAS]], 3)[0]


def test_menus_follow_the_fixed_order():
    for names in (views.BOARD, *views.THEMES.values()):
        assert names == dd.in_order(names, dd.INDICATOR_ORDER)


def test_card_names_the_source_of_the_shown_basis(run):
    text = card(page(run(qoq(), view="theme", ind="CPI", b="qoq")), "한국|CPI")
    shown = [t for t in text.split('<span class="src"')[1:] if " hidden" not in t.split(">")[0]]
    assert len(shown) == 1 and shown[0].split(">")[1].startswith("한국은행<")
    assert ">통계청, 한국은행<" in text
