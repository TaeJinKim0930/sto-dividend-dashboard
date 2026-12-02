# -*- coding: utf-8 -*-
"""투자설명서 AI에게 묻기: 질문 → 원문 근거와 함께 답 (qa.py 에이전트)."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
import streamlit as st

import qa
from common import gmark, guide_on

st.title("투자설명서 AI에게 묻기")
st.markdown("- 대상: **BENJI 투자설명서** (Franklin Templeton, 미국 SEC 공시 2026-08-01, 영문 약 41만 자)\n"
            "- 한국어 질문 → AI가 원문에서 관련 문장 검색 → **근거 문장과 함께** 답변\n"
            "- 근거 문장의 원문 존재 여부, 답변 속 숫자의 근거 포함 여부는 코드가 재확인")
st.caption("문서 안내용, 투자 권유 아님")

live = qa.ollama_up()
EX = qa.load_examples()


@st.cache_data(ttl=3600, show_spinner=False)
def cached_ask(question):
    return qa.ask(question)


def show(r, cached=False):
    gmark("answer-a")
    with st.chat_message("assistant", avatar=":material/description:"):
        if not r.get("answer"):
            st.warning("답변 생성 실패 · 질문 표현을 바꿔 재시도 필요")
            return
        st.markdown(r["answer"])
        if r["found"] and r["ok"]:
            st.badge("근거 확인 통과", icon=":material/check:", color="green")
        elif not r["found"]:
            st.badge("문서에서 찾지 못함", color="gray")
        else:
            st.badge("근거 확인 미통과: 아래 원문 직접 확인 필요", color="orange")
        for i, s in enumerate(r["evidence"] or (r["candidates"][:3] if not r["ok"] else []), 1):
            with st.expander(f"근거 원문 {i}", expanded=i == 1):
                st.markdown(f"> {s.replace('$', chr(92) + '$')}")
        st.caption(("사전 생성 답변 · " if cached else "") +
                   f"{r['model']} · {r['seconds']}초 · " + " → ".join(r["steps"][1:]))
    gmark("answer-b")


clicked = st.pills("예시 질문 (선택 시 바로 답변)", qa.EXAMPLE_QS, selection_mode="single", key="ex")

if not live:
    st.info("AI 서버(발표 PC의 GPU) 꺼짐 → 새 질문 불가 · 예시 질문은 사전 생성 답변으로 확인 가능")

typed = st.chat_input("질문 입력 (예: 환매 신청 마감 시각은?)", disabled=not live)
q = typed or clicked or (qa.EXAMPLE_QS[2] if guide_on() else None)   # 가이드: 운용 보수 예시 자동 표시
if q:
    with st.chat_message("user"):
        st.markdown(q)
    if q in EX and not typed:   # 예시(가이드 포함)는 사전 생성 답변
        show(EX[q], cached=True)
    elif not live:
        st.warning("AI 서버 꺼짐 → 답변 불가")
    else:
        with st.status("답변 생성 중…", expanded=True) as box:
            st.write("① 질문 → 투자설명서 검색어 변환 (LLM)")
            st.write("② 원문 약 2,000문장 중 관련 문장 검색 (코드)")
            st.write("③ 해당 문장만으로 답변 작성 (LLM) → ④ 근거·숫자 확인 (코드)")
            try:
                r = cached_ask(q)
                box.update(label=f"답변 완료 ({r['seconds']}초)", state="complete", expanded=False)
            except Exception as e:
                box.update(label="AI 서버 응답 없음", state="error")
                st.error(f"AI 서버 연결 실패 ({type(e).__name__}) · 잠시 후 재시도 필요")
                st.stop()
        show(r)
