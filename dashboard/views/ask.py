# -*- coding: utf-8 -*-
"""투자설명서 AI에게 묻기: 질문 → 원문 근거와 함께 답 (qa.py 에이전트)."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
import streamlit as st

import qa

st.title("투자설명서 AI에게 묻기")
st.markdown("**BENJI 투자설명서**(Franklin Templeton, 미국 SEC 공시 2026-08-01)는 영어로 약 41만 자입니다. 궁금한 것을 한국어로 물으면, AI가 원문에서 관련 문장을 찾아 "
            "**근거 문장과 함께** 답합니다. 근거 문장이 실제로 원문에 있는지, 답 속 숫자가 근거에 있는지는 코드가 다시 확인합니다.")
st.caption("BUIDL은 공식 투자설명서를 구하지 못해 BENJI 문서만 다룹니다. 답은 문서 안내일 뿐 투자 권유가 아닙니다.")

live = qa.ollama_up()
EX = qa.load_examples()


@st.cache_data(ttl=3600, show_spinner=False)
def cached_ask(question):
    return qa.ask(question)


def show(r, cached=False):
    with st.chat_message("assistant", avatar=":material/description:"):
        if not r.get("answer"):
            st.warning("답을 만들지 못했습니다. 질문을 조금 바꿔 다시 물어봐 주세요.")
            return
        st.markdown(r["answer"])
        if r["found"] and r["ok"]:
            st.badge("근거 확인 통과", icon=":material/check:", color="green")
        elif not r["found"]:
            st.badge("문서에서 찾지 못함", color="gray")
        else:
            st.badge("근거 확인을 통과하지 못함: 아래 원문을 직접 확인하세요", color="orange")
        for i, s in enumerate(r["evidence"] or (r["candidates"][:3] if not r["ok"] else []), 1):
            with st.expander(f"근거 원문 {i}", expanded=i == 1):
                st.markdown(f"> {s.replace('$', chr(92) + '$')}")
        st.caption(("미리 만들어 둔 답 · " if cached else "") +
                   f"{r['model']} · {r['seconds']}초 · " + " → ".join(r["steps"][1:]))


clicked = st.pills("이런 걸 물어볼 수 있어요 (누르면 바로 답)", qa.EXAMPLE_QS, selection_mode="single", key="ex")

if not live:
    st.info("지금은 AI 서버(발표 PC의 GPU)가 꺼져 있어 새 질문은 받을 수 없습니다. 위 예시 질문은 미리 만들어 둔 답으로 볼 수 있습니다.")

typed = st.chat_input("투자설명서에 물어볼 것을 입력하세요 (예: 환매는 언제까지 신청하나요?)", disabled=not live)
q = typed or clicked
if q:
    with st.chat_message("user"):
        st.markdown(q)
    if q in EX and not typed:
        show(EX[q], cached=True)
    elif not live:
        st.warning("AI 서버가 꺼져 있어 답할 수 없습니다.")
    else:
        with st.status("답을 찾는 중…", expanded=True) as box:
            st.write("① 질문을 투자설명서 검색어로 바꾸는 중 (LLM)")
            st.write("② 원문 약 2,000문장에서 관련 문장 찾기 (코드)")
            st.write("③ 그 문장만 보고 답 쓰기 (LLM) → ④ 근거·숫자 확인 (코드)")
            try:
                r = cached_ask(q)
                box.update(label=f"답 완료 ({r['seconds']}초)", state="complete", expanded=False)
            except Exception as e:
                box.update(label="AI 서버 응답 없음", state="error")
                st.error(f"AI 서버에 연결하지 못했습니다 ({type(e).__name__}). 잠시 뒤 다시 시도해 주세요.")
                st.stop()
        show(r)
