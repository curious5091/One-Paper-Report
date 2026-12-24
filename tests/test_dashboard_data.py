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


@pytest.mark.parametrize("ind,val,out", [("기준금리", 3.25, "3.25"), ("CPI", 2.66, "2.7"), ("수출", 1234.5, "1,234.5"), ("CPI", None, "–")])
def test_fmt(ind, val, out):
    assert dd.fmt(ind, val) == out


def monthly(country, ind, values, base="전동비", unit="%", start="2023-01"):
    days = pd.date_range(start + "-01", periods=len(values), freq="MS")
    return [(country, ind, "매월", f"{d.year}-{d.month}", v, unit, "2026-12-10", "기관", base) for d, v in zip(days, values)]


def book(rows, extra=()):
    return dd.build(dd.clean(raw(*rows)), dd.clean(raw(*extra)) if extra else None)


def test_yoy_is_main_and_qoq_is_sub_whichever_tab_holds_them():
    b = book(monthly("한국", "CPI", [2, 3]) + monthly("미국", "산업생산", [.1, .2], "전기비"),
             monthly("한국", "CPI", [.4, .5], "전기비") + monthly("미국", "산업생산", [1, 2]))
    kr, us = b["한국", "CPI"], b["미국", "산업생산"]
    assert (kr.basis, kr.last["값"], kr.sub_basis, kr.sub_last["값"]) == ("전동비", 3, "전기비", .5)
    assert (us.basis, us.last["값"], us.sub_basis, us.sub_last["값"]) == ("전동비", 2, "전기비", .2)


def test_only_one_basis_and_level_series():
    b = book(monthly("일본", "산업생산", [1, 2], "전기비") + [rate("한국", "2026-11", 3.0)])
    assert b["일본", "산업생산"].yoy is None and b["일본", "산업생산"].qoq is not None
    assert b["한국", "기준금리"].basis == "" and b["한국", "기준금리"].qoq is None


def test_sheet_value_wins_over_auto_collected_same_basis():
    b = book(monthly("한국", "CPI", [2, 3]), monthly("한국", "CPI", [9, 9]))
    assert b["한국", "CPI"].main["값"].tolist() == [2, 3]


def test_blank_basis_follows_the_rest_of_the_series():
    b = book(monthly("한국", "CPI", [2, 3]) + [cpi("한국", "2023-03", 4, base=None)])
    assert b["한국", "CPI"].basis == "전동비" and b["한국", "CPI"].last["값"] == 4


def test_us_trade_is_converted_and_mislabeled_rows_are_excluded():
    # 앞의 21개월은 증가율이 금액 단위로 적혀 있다
    rows = monthly("미국", "수출", [5.0] * 21 + [2000.0] * 12 + [2200.0], "당월", "억USD")
    s = book(rows)["미국", "수출"]
    assert s.converted and s.unit == "%" and s.main["기준시점_text"].tolist() == ["2025-10"]
    assert round(s.last["값"], 6) == 10 and round(s.sub_last["값"], 6) == 10 and len(s.sub) == 12


def test_position_needs_eight_values():
    assert dd.position(book(monthly("한국", "CPI", range(7)))["한국", "CPI"]) is None
    assert dd.position(book(monthly("한국", "CPI", range(8)))["한국", "CPI"]) == 1


def test_late_from_three_months():
    b = book([rate("한국", "2026-12", 3), rate("미국", "2026-10", 4), rate("일본", "2026-9", 1)])
    assert [dd.is_late(b[c, "기준금리"], b) for c in ("미국", "일본")] == [False, True]


def test_late_policy_rate():
    b = book([rate("한국", "2026-12", 3), rate("미국", "2026-11", 4), rate("베트남", "2026-4", 4.5)])
    assert [dd.is_late(b[c, "기준금리"], b) for c in ("한국", "미국", "베트남")] == [False, False, True]


def test_releases_show_values_as_first_published():
    rows, missing = dd.releases(dd.parse(raw(
        cpi("한국", "2026-10", 2.4, "2026-11-04"), cpi("한국", "2026-11", 2.7, "2026-12-02"),
        cpi("한국", "2026-10", 2.5, "2026-12-02"), cpi("한국", "2026-11", 2.8, "2026-12-20"),
        cpi("미국", "2026-11", 3.0, None), cpi("일본", "2026-11", 2.0, "2027-12-01"))), TODAY)
    assert rows["발표일"].dt.strftime("%m-%d").tolist() == ["12-20", "12-02", "11-04"]
    assert rows["값"].tolist() == [2.8, 2.7, 2.4]
    assert rows.loc[1, "이전치"] == 2.5 and rows.loc[1, "수정"] == 1
    assert missing == 2


def test_releases_handle_no_dates():
    rows, missing = dd.releases(dd.parse(raw(cpi("한국", "2026-11", 2.0, None))), TODAY)
    assert rows.empty and missing == 1


def test_moves_compare_displayed_values():
    b = book(monthly("한국", "CPI", [2.71, 2.74]) + monthly("미국", "CPI", [3, 2]) + monthly("일본", "CPI", [1, 2]))
    assert dd.moves(b.values()) == (["일본"], ["미국"], ["한국"])


def test_real_rates_mark_late_values():
    b = book([rate("한국", "2026-12", 3.25), cpi("한국", "2026-11", 2.7), rate("베트남", "2026-4", 4.5), cpi("베트남", "2026-11", 3.1)])
    got = dd.real_rates(b)
    assert [(c, round(d, 2), late) for c, _, _, d, late in got] == [("베트남", 1.4, "금리 2026-04"), ("한국", .55, "")]


def test_wrong_frequency_or_month_does_not_duplicate_a_period():
    rows = monthly("한국", "CPI", [2, 3, 4]) + [("한국", "CPI", "분기", "2023-3", 5, "%", "2026-12-20", "기관", "전동비")]
    rows = [r for r in rows if r[3] != "2023-2"]
    s = book(rows)["한국", "CPI"]
    assert s.main["기준시점_text"].tolist() == ["2023-01", "2023-03"] and s.last["값"] == 5
    assert len(dd.timeline(s.main)) == 3


def test_future_year_typo_is_dropped():
    got = dd.clean(raw(cpi("한국", "2026-11", 2.7), cpi("한국", "2027-11", 9), rate("한국", "2026-12", 3),
                       ("한국", "GDP(분기)", "분기", "2026-12", 1, "%", None, "한국은행", "전동비")), today=TODAY)
    assert sorted(got["기준시점_text"]) == ["2026 Q4", "2026-11", "2026-12"]


def test_other_basis_in_the_same_sheet_does_not_replace_the_main_value():
    df = dd.clean(raw(*monthly("한국", "CPI", [2, 3]), ("한국", "CPI", "매월", "2023-2", .3, "%", "2026-12-22", "기관", "전기비")))
    s = dd.build(df)["한국", "CPI"]
    assert s.last["값"] == 3 and s.sub_last["값"] == .3
    assert dd.primary(df)["값"].tolist() == [3, 2]


def test_blank_value_does_not_hide_the_published_one():
    assert dd.clean(raw(cpi("한국", "2026-11", 2.7), cpi("한국", "2026-11", None, "2026-12-22")))["값"].tolist() == [2.7]


def test_empty_sheet():
    df = dd.clean(raw().astype("float64"), today=TODAY)
    assert df.empty and dd.build(df) == {} and dd.releases(dd.parse(raw(), TODAY), TODAY)[1] == 0
