from datetime import date

import pandas as pd

import forecasts
from views import State

TODAY = date(2026, 12, 24)
COLS = ["기관", "발표시점", "국가", "지표", "대상연도", "값", "단위", "기준", "출처", "수집일"]


def sheet():
    rows = [("IMF", "2026-10", "한국", "성장률", 2027, 2.8, ""), ("OECD", "2026-06", "한국", "성장률", 2027, 1.9, ""),
            ("OECD", "2026-12", "한국", "성장률", 2027, 3.1, ""), ("한국은행", "2026-08", "한국", "성장률", 2027, 2.9, ""),
            ("한국은행", "2026-11", "한국", "성장률", 2027, 4.0, ""), ("한국은행", "2026-11", "한국", "성장률", 2027, "4.1", ""),
            ("IMF", "2026-10", "일본", "성장률", 2027, 0.7, None), ("일본은행", "2026-10", "일본", "성장률", 2027, -0.7, "회계연도(4월~다음 해 3월)"),
            ("OECD", "2026-06", "인도", "성장률", 2027, 6.4, "회계연도(4월~다음 해 3월)"), (None, None, None, None, None, None, None)]
    return pd.DataFrame([(*r[:6], "%", r[6], "출처", "2026-12-24") for r in rows], columns=COLS)


def test_latest_edition_with_change_from_previous():
    got = forecasts.table(forecasts.clean(sheet()), "성장률", 2027)
    assert got[("한국", "한국은행")] == (4.1, 1.2, "", "")  # 고쳐 쌓인 값과 직전 발표분
    assert got[("한국", "OECD")][:2] == (3.1, 1.2) and got[("한국", "IMF")][1] is None
    assert ("인도", "OECD") not in got  # 지난 발표분에만 있는 값을 최신처럼 보이지 않는다


def test_other_basis_is_marked_and_left_out_of_range():
    out = forecasts.view(State(view="forecast"), forecasts.clean(sheet()), TODAY)
    assert "2027년 성장률 전망" in out and "2.8%(IMF)부터 4.1%(한국은행)까지 1.3%p" in out
    assert "−0.7<sup>*</sup>" in out and "−0.7 ~" not in out and "일본은행: 회계연도" in out


def test_default_year_and_bad_address():
    years, year, indicator = forecasts.choices(State(y="2050", f="없음"), TODAY)
    assert (years, year, indicator) == ([2026, 2027, 2028], 2027, "성장률")
    assert forecasts.choices(State(), date(2027, 1, 5))[1] == 2027


def test_empty_year():
    assert "아직" in forecasts.view(State(view="forecast", f="실업률"), forecasts.clean(sheet()), TODAY)


def test_article_iv_replaces_older_weo_only():
    def with_row(issued):
        return pd.concat([sheet(), pd.DataFrame([("IMF 연례협의", issued, "한국", "성장률", 2027, 3.3, "%", "", "IMF, Article IV", "2026-12-24")], columns=COLS)])
    got = forecasts.table(forecasts.clean(with_row("2026-11")), "성장률", 2027)
    assert got[("한국", "IMF")] == (3.3, 0.5, "", "2026-11") and got[("일본", "IMF")][0] == 0.7 and ("한국", "IMF 연례협의") not in got
    assert forecasts.table(forecasts.clean(with_row("2026-09")), "성장률", 2027)[("한국", "IMF")][0] == 2.8
    out = forecasts.view(State(view="forecast"), forecasts.clean(with_row("2026-11")), TODAY)
    assert "연례협의 2026-11" in out and out.index('class="basis"') < out.index("단위 %. 기관") < out.index("<br>출처")
