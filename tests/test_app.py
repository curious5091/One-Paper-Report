from unittest import mock

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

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

    def start(qoq_sheet):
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
        at = AppTest.from_file("../app.py", default_timeout=30)
        at.secrets["gcp"] = {}
        at.run()
        assert not at.exception, at.exception
        return at

    yield start
    for p in patches:
        p.stop()


def click(at, key):
    at.button(key=key).click().run()
    assert not at.exception, at.exception
    return at


def page(at):
    return " ".join(h.proto.body for h in at.get("html"))


def test_first_screen_lists_recent_releases_and_summary(run):
    at = run(qoq())
    assert [s.value for s in at.subheader] == ["최근 발표", "주요 지표 요약"]
    body = page(at)
    assert "&lt;b&gt;BEA&lt;/b&gt;" in body and "<b>BEA</b>" not in body
    assert any("잘못 적힌 3건" in c.value for c in at.caption)


def test_country_switch_keeps_working_when_indicator_is_absent(run):
    at = click(run(qoq()), "view_dashboard")
    at.multiselect(key="indicators_한국").set_value(["설비투자", "CPI"]).run()
    at.selectbox(key="country").set_value("미국").run()
    assert not at.exception
    assert "설비투자" not in at.multiselect(key="indicators_미국").options


def test_dashboard_offers_qoq_when_collected(run):
    at = click(run(qoq()), "view_dashboard")
    assert [b for b in at.get("button_group") if b.key == "basis"]
    at.button_group(key="basis").set_value("전기비").run()
    assert not at.exception
    assert any("**CPI** (%, 전기비)" in m.value for m in at.markdown)


def test_dashboard_without_auto_collected_tab(run):
    for sheet in (None, pd.DataFrame(columns=COLS)):
        at = click(run(sheet), "view_dashboard")
        assert not [b for b in at.get("button_group") if b.key == "basis"]
        assert "CPI (%, 전기비)" not in at.selectbox(key="group").options


def test_compare_without_country_shows_guide(run):
    at = click(run(qoq()), "view_dashboard")
    at.multiselect(key="countries_CPI (%, 전동비)").set_value([]).run()
    assert not at.exception
    assert any("국가를 하나 이상" in i.value for i in at.info)


def test_compare_survives_country_without_data_in_period(run):
    global database
    original = database
    rows = [("베트남", "기준금리", "수시", "2025-4", 4.5, "%", None, "SBV", "-"),
            ("한국 ", "CPI", "매월", "2026-12", 2.2, "%", "2026-12-20", "통계청", None),
            ("한국", "CPI", "매월", "2062-12", 9.9, "%", "2026-12-20", "통계청", "전동비"),
            (None, "CPI", "매월", "2026-11", 1, "%", None, None, "전동비"),
            ("대만", "근원CPI", "매월", "2026-11", 1, "%", "2026-12-20", "DGBAS", "전동비")]
    database = lambda: pd.concat([original(), pd.DataFrame(rows, columns=COLS)])
    try:
        at = click(run(qoq()), "view_dashboard")
        assert any("빠진 값: 한국 2026-12" in c.value for c in at.caption)
        assert at.selectbox(key="country").options.count("한국") == 1
        at.selectbox(key="group").set_value("기준금리 (%)").run()
        at.multiselect(key="countries_기준금리 (%)").set_value(["한국", "베트남"]).run()
        at.button_group(key="compare_period").set_value("최근 1년").run()
        assert not at.exception, at.exception
        assert any("베트남: 이 기간에 값이 없습니다" in c.value for c in at.caption)
    finally:
        database = original


def test_report_still_renders(run):
    click(run(qoq()), "view_report")
