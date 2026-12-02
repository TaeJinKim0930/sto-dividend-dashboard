# -*- coding: utf-8 -*-
"""토큰화 펀드 배당 검증 사이트 (Streamlit).

실행: python -m streamlit run dashboard/app.py
화면
  써 보기   홈 · 배당 계산기 · 투자설명서 AI에게 묻기 · 지갑·거래 조회   (방문자용)
  담당자용  분석 자세히 · AI 감사 관제실                                  (검증·결재용)
데이터: 검증/data/clean/ (매일 자동 갱신). 공통 코드는 common.py, 화면은 views/.
"""
import importlib
import os
import sys

import streamlit as st

# 화면 파일은 매번 새로 읽히지만 common.py·qa.py는 한 번 import되면 서버가 꺼질 때까지 그대로 남는다.
# 코드를 고쳐 올리면(배포·git pull) 예전 함수가 남아 NameError가 나므로, 파일이 바뀌었으면 다시 읽는다.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _name in ("common", "qa", "market", "whale_ai", "guide"):
    _m = sys.modules.get(_name)
    if _m is not None and getattr(_m, "_mtime", None) != os.path.getmtime(_m.__file__):
        importlib.reload(_m)
        _m._mtime = os.path.getmtime(_m.__file__)

st.set_page_config(page_title="토큰화 펀드 배당 검증", page_icon=":material/account_balance:", layout="wide")

pages = {
    "써 보기": [
        st.Page("views/home.py", title="홈", icon=":material/home:", default=True),
        st.Page("views/whale.py", title="AI 고래 레이더", icon=":material/radar:"),
        st.Page("views/calc.py", title="배당 계산기", icon=":material/calculate:"),
        st.Page("views/ask.py", title="투자설명서 AI에게 묻기", icon=":material/forum:"),
        st.Page("views/lookup.py", title="지갑·거래 조회", icon=":material/search:"),
    ],
    "담당자용": [
        st.Page("views/review.py", title="검토할 항목", icon=":material/fact_check:"),
        st.Page("views/analysis.py", title="분석 자세히", icon=":material/query_stats:"),
        st.Page("views/console.py", title="AI 감사 관제실", icon=":material/hub:"),
    ],
}
pg = st.navigation(pages, position="top")
import guide  # noqa: E402  가이드 모드 (발표자용, ?guide=n). 설계: 발표_준비/가이드모드_설계.md
guide.mount()
pg.run()
