import datetime as dt

import pandas as pd
import pytest

import dashboard_data as dd

COLS = ["국가", "지표", "빈도", "기준시점", "값", "단위", "발표일", "출처", "기준점"]
TODAY = dt.date(2026, 12, 23)


def raw(*rows):
    return pd.DataFrame(rows, columns=COLS)


def cpi(country, period, value, released="2026-12-10", base="전동비"):
    return (country, "CPI", "매월", period, value, "%", released, "통계청", base)


def rate(country, period, value, released="2026-12-10"):
    return (country, "기준금리", "수시", period, value, "%", released, "중앙은행", "-")


def test_clean_drops_unreadable_period_and_non_numeric_value():
    df = dd.clean(raw(cpi("한국", "2024", 2.2), cpi("한국", "2026-10", "n/a"), cpi("한국", "2026-11", 2.7)))
    assert df["기준시점_text"].tolist() == ["2026-11"]


def test_clean_keeps_latest_release_and_tie_rule():
    rows = raw(cpi("한국", "2026-11", 1.0, "2026-12-01"), cpi("한국", "2026-11", 2.0, "2026-12-10"),
               cpi("한국", "2026-11", 3.0, "2026-12-10"), cpi("한국", "2026-11", 9.0, None))
    assert dd.clean(rows)["값"].tolist() == [2.0]
    assert dd.clean(rows, tie="last")["값"].tolist() == [3.0]


def test_recent_previous_value_names_its_own_period():
    df = dd.clean(raw(cpi("미국", "2026-9", 3.7), cpi("미국", "2026-11", 3.7, "2026-12-11")))
    table, missing = dd.recent(df, TODAY)
    assert missing == 0
    row = table.iloc[0]
    assert (row["기준시점_text"], row["이전치"], row["이전시점"]) == ("2026-11", 3.7, "2026-09")


def test_recent_order_missing_and_future_release():
    df = dd.clean(raw(cpi("유로존", "2026-11", 1), cpi("한국", "2026-11", 2), cpi("일본", "2026-11", 3, "2026-12-18"),
                      cpi("중국", "2026-11", 4, None), cpi("미국", "2026-11", 5, "2027-12-10")))
    table, missing = dd.recent(df, TODAY)
    assert table["국가"].tolist() == ["일본", "한국", "유로존"]
    assert missing == 2


def test_recent_handles_empty():
    table, missing = dd.recent(dd.clean(raw(cpi("한국", "2024", 1))), TODAY)
    assert table.empty and missing == 0


def test_summary_latest_only():
    df = dd.clean(raw(cpi("한국", "2026-10", 2.8), cpi("한국", "2026-11", 2.7), rate("한국", "2026-11", 3.25)))
    s = dd.summary(df)
    assert s[("한국", "CPI")]["값"] == 2.7
    assert ("한국", "실업률") not in s


def test_timeline_breaks_missing_month():
    t = dd.timeline(dd.clean(raw(cpi("미국", "2026-9", 3.7), cpi("미국", "2026-11", 3.7))))
    assert t["기준시점_text"].tolist() == ["2026-09", "2026-10", "2026-11"]
    assert pd.isna(t["값"].iloc[1]) and pd.isna(t["그림값"].iloc[1])


def test_timeline_holds_policy_rate_between_rows_only():
    t = dd.timeline(dd.clean(raw(rate("인도", "2026-8", 5.5), rate("인도", "2026-10", 5.75))))
    assert t["그림값"].tolist() == [5.5, 5.5, 5.75]
    assert pd.isna(t["값"].iloc[1])
    assert t["기준시점_text"].iloc[-1] == "2026-10"


def test_timeline_quarterly_and_annual_labels():
    q = dd.clean(raw(("미국", "GDP(분기)", "매월", "2026-3", 2.1, "%", None, "BEA", "전기비연율"),
                     ("미국", "GDP(분기)", "분기", "2026-9", 4.3, "%", None, "BEA", "전기비연율")))
    assert dd.timeline(q)["기준시점_text"].tolist() == ["2026 Q1", "2026 Q2", "2026 Q3"]
    y = dd.clean(raw(("일본", "GDP(연간)", "수시", "2023-12", 1, "%", None, "내각부", "전동비"),
                     ("일본", "GDP(연간)", "연도", "2025-12", 2, "%", None, "내각부", "전동비")))
    assert dd.timeline(y)["기준시점_text"].tolist() == ["2023", "2024", "2025"]


def test_timeline_mixed_quarter_months():
    q = dd.clean(raw(*[("한국", "GDP(분기)", "분기", p, 1, "%", None, "한국은행", "전동비") for p in ("2026-7", "2026-12")]))
    assert dd.timeline(q)["기준시점_text"].tolist() == ["2026 Q3", "2026 Q4"]


def test_clean_drops_far_future_period_and_strips_names():
    df = dd.clean(raw(cpi("한국 ", "2026-11", 1), cpi("한국", "2062-12", 1), cpi(None, "2026-11", 1)), today=TODAY)
    assert df[["국가", "기준시점_text"]].values.tolist() == [["한국", "2026-11"]]


def test_last_years():
    df = dd.clean(raw(*[cpi("한국", f"{y}-{m}", 1) for y in (2024, 2025, 2026) for m in range(1, 13)]))
    assert len(dd.last_years(df, 1)) == 12
    assert len(dd.last_years(df, None)) == 36
    assert dd.last_years(df.iloc[:0], 1).empty


def test_compare_groups_split_by_unit_and_basis():
    df = dd.clean(raw(cpi("한국", "2026-11", 1), cpi("미국", "2026-11", 1), cpi("일본", "2026-11", 1, base="전기비"),
                      rate("한국", "2026-11", 3), ("미국", "기준금리", "매월", "2026-11", 4, "%", None, "Fed", None),
                      ("한국", "실업률", "매월", "2026-11", 2.6, "%", None, "통계청", "계절조정"),
                      ("일본", "실업률", "매월", "2026-11", 2.4, "%", None, "후생노동성", "-")))
    qoq = dd.clean(raw(cpi("한국", "2026-11", 0.1, base="전기비")), tie="last")
    g = dd.compare_groups(df, qoq)
    assert set(g["CPI (%, 전동비)"]["국가"]) == {"한국", "미국"}
    assert set(g["CPI (%, 전기비)"]["국가"]) == {"일본", "한국"}
    assert set(g["기준금리 (%)"]["국가"]) == {"한국", "미국"}
    assert set(g["실업률 (%)"]["국가"]) == {"한국", "일본"}
    # 나라가 많은 기준이 먼저
    assert list(dd.compare_groups(df, None)) == ["기준금리 (%)", "실업률 (%)", "CPI (%, 전동비)", "CPI (%, 전기비)"]


def test_compare_groups_prefers_sheet_value_over_auto_collected():
    df = dd.clean(raw(cpi("한국", "2026-11", 0.3, base="전기비")))
    qoq = dd.clean(raw(cpi("한국", "2026-11", 0.1, base="전기비"), cpi("한국", "2026-10", 0.2, base="전기비")))
    g = dd.compare_groups(df, qoq)["CPI (%, 전기비)"]
    assert sorted(g["값"]) == [0.2, 0.3]


def test_specs():
    step = dd.line_spec(True, ["2026-10", "2026-11"])
    assert step["layer"][0]["encoding"]["x"]["scale"]["domain"] == ["2026-10", "2026-11"]
    assert step["layer"][0]["mark"]["interpolate"] == "step-after"
    assert "interpolate" not in dd.line_spec(False, [])["layer"][0]["mark"]
    color = dd.compare_spec(["미국", "한국"], False, [])["layer"][0]["encoding"]["color"]["scale"]
    assert dict(zip(color["domain"], color["range"]))["한국"] == dd.COUNTRY_COLORS["한국"]
    assert len(set(dd.COUNTRY_COLORS.values())) == len(dd.COUNTRY_ORDER) == 9


@pytest.mark.parametrize("ind,val,out", [("기준금리", 3.25, "3.25"), ("CPI", 2.66, "2.7"), ("수출", 1234.5, "1,234.5"), ("CPI", None, "–")])
def test_fmt(ind, val, out):
    assert dd.fmt(ind, val) == out
