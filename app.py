import json
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl

import gspread
import streamlit as st
from google.oauth2.service_account import Credentials
from gspread_dataframe import get_as_dataframe
from pytz import timezone

import dashboard_data as dd
import forecasts
import report
import views

HERE = Path(__file__).parent
SHEET_ID = "1OSzr7Kb0CrfFSXaD60BLoPknJDo28kC1B_L6CgxxMOw"
# 프로그램이 채우는 '자동수집_전기비', '전망치' 탭은 담당자가 쓰는 시트와 다른 파일에 있다
AUTO_ID = "1PxdJCkq4uHhNaN4GlRwxdNcCZLYX329f46vcYrv9nKE"

st.set_page_config(page_title="One Page Economic Report - IBK ERI", layout="wide")
# 화면을 창 끝까지 쓴다
st.html("<style>.stMainBlockContainer{padding:0;max-width:none} [data-testid=stHeader]{display:none} .stMainBlockContainer .stVerticalBlock{gap:0}</style>")

# 등록은 한 번만 하고 화면 내용은 data로 넘긴다
screen = st.components.v2.component("eri_screen", html='<div class="root"></div>',
                                    css=(HERE / "board.css").read_text(encoding="utf-8"),
                                    js=(HERE / "board.js").read_text(encoding="utf-8"))


def today_kst():
    return datetime.now(timezone("Asia/Seoul")).date()


@st.cache_resource(ttl=3000, show_spinner=False)
def open_sheet(file):
    scope = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
    credentials = Credentials.from_service_account_info(st.secrets["gcp"], scopes=scope)
    return gspread.authorize(credentials).open_by_key(file)


@st.cache_data(ttl=600, show_spinner=False, refresh_mode="background")
def load_database():
    """(정리한 자료, 최근 1년 발표 목록, 발표일이 없는 최신 값의 수, 읽은 시각)

    10분이 지나면 먼저 갖고 있던 자료로 화면을 띄우고 뒤에서 새로 읽는다. 다음에 누를 때 새 자료가 보인다.
    갖고 있던 자료를 얼마나 오래 쓸지는 .streamlit/config.toml에서 정한다.
    """
    raw = get_as_dataframe(open_sheet(SHEET_ID).worksheet("Database"))
    today = today_kst()
    return dd.clean(raw, today=today), *dd.releases(dd.parse(raw, today), today), datetime.now(timezone("Asia/Seoul"))


@st.cache_data(ttl=600, show_spinner=False, refresh_mode="background")
def load_other_basis():
    return dd.clean(get_as_dataframe(open_sheet(AUTO_ID).worksheet("자동수집_전기비")), tie="last", today=today_kst())


def other_basis():
    """자동수집된 다른 기준 자료. 읽지 못하면 None을 돌려주고 전동비만 보여준다.

    실패는 캐시하지 않으므로 다음 조회에서 다시 읽는다.
    """
    try:
        return load_other_basis()
    except Exception as e:
        print(f"자동수집_전기비 탭을 읽지 못했습니다: {type(e).__name__}")
        return None


@st.cache_data(ttl=600, show_spinner=False, refresh_mode="background")
def load_forecasts():
    return forecasts.clean(get_as_dataframe(open_sheet(AUTO_ID).worksheet(forecasts.TAB)))


def forecast_view(state):
    """전망치 탭이 없거나 읽지 못해도 다른 화면은 그대로 쓸 수 있게 한다."""
    try:
        return forecasts.view(state, load_forecasts(), today_kst())
    except Exception as e:
        print(f"전망치 탭을 보여주지 못했습니다: {type(e).__name__}")
        return '<p class="warn">전망치 자료를 읽지 못했습니다. 첫 자동수집 전이라면 수집이 끝난 뒤 보입니다.</p>'


def move():
    go = st.session_state.screen.go
    if go:
        st.query_params.from_dict(dict(parse_qsl(go)))


try:
    with st.spinner("자료를 불러오는 중입니다"):
        df, recent, missing, read_at = load_database()
        other = other_basis()
    book = dd.build(df, other)
    if not book:
        st.info("시트에서 읽을 수 있는 값이 없습니다.")
        st.stop()
    state = views.read_state(st.query_params.to_dict(), book)
    # 운영 주소가 아닌 곳(시험용 앱)에서는 제목 옆에 표시한다
    is_test_app = bool(st.context.url) and "oper-ibkeri.streamlit.app" not in st.context.url
    body = views.top(state, book, is_test_app)
    if other is None:
        body += '<p class="warn">전기비 자료를 읽지 못해 시트에 있는 값만 보여줍니다. 잠시 뒤 새로 고쳐 주세요.</p>'
    if state.view == "board":
        body += views.board(state, book, recent)
    elif state.view == "week":
        meetings = json.loads((HERE / "rate_calendar.json").read_text(encoding="utf-8"))
        body += views.week(state, book, recent, missing, meetings, today_kst())
    elif state.view == "theme":
        body += views.theme(state, book)
    elif state.view == "country":
        body += views.country(state, book)
    elif state.view == "forecast":
        body += forecast_view(state)
    if state.view != "report":  # 리포트에는 QR이 이미 들어 있다
        body += views.footer(report.QR_CODE_URL, read_at)
    here = f'<i hidden data-here="{views.esc(views.query(state))}"></i>'
    screen(key="screen", data={"html": here + body}, on_go_change=move)
    if state.view == "report":
        now = datetime.now(timezone("Asia/Seoul")).strftime("%Y-%m-%d %H:%M")
        st.iframe(report.build(df, book, now), height=1200)
except Exception as e:
    st.error("데이터 처리 중 오류 발생")
    st.exception(e)
