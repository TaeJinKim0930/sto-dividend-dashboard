# -*- coding: utf-8 -*-
"""토큰화 펀드 배당 검증 사이트 (Streamlit).

실행: python -m streamlit run dashboard/app.py
화면
  써 보기   홈 · 배당 계산기 · 투자설명서 AI에게 묻기 · 지갑·거래 조회   (방문자용)
  담당자용  분석 자세히 · AI 감사 관제실                                  (검증·결재용)
데이터: 검증/data/clean/ (매일 자동 갱신). 공통 코드는 common.py, 화면은 views/.
"""
import streamlit as st

st.set_page_config(page_title="토큰화 펀드 배당 검증", page_icon=":material/account_balance:", layout="wide")

pages = {
    "써 보기": [
        st.Page("views/home.py", title="홈", icon=":material/home:", default=True),
        st.Page("views/calc.py", title="배당 계산기", icon=":material/calculate:"),
        st.Page("views/ask.py", title="투자설명서 AI에게 묻기", icon=":material/forum:"),
        st.Page("views/lookup.py", title="지갑·거래 조회", icon=":material/search:"),
    ],
    "담당자용": [
        st.Page("views/analysis.py", title="분석 자세히", icon=":material/query_stats:"),
        st.Page("views/console.py", title="AI 감사 관제실", icon=":material/hub:"),
    ],
}
st.navigation(pages, position="top").run()
