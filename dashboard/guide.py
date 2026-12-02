# -*- coding: utf-8 -*-
"""가이드 모드: 발표자가 '다음'만 누르면 데이터 흐름 순서로 사이트를 안내 (14단계, 약 5분).

켜기: 오른쪽 위 '가이드 모드' 토글 또는 주소 끝 ?guide=1
넘기기: 자막 띠 버튼, 키보드 ←/→ (스페이스 = 다음), Esc = 끄기
구조: 파이썬이 단계 내용(숫자는 데이터에서 계산)을 만들고, 화면에 작은 스크립트를 심어
      자막 띠·스포트라이트·확대·키보드를 처리. 비출 구간은 각 화면의 gmark("이름-a"/"이름-b") 표시 사이.
설계: 발표_준비/가이드모드_설계.md
"""
import base64
import html
import json
import re
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import common as C

DASH = Path(__file__).resolve().parent
SITE = "https://sto-dividend-dashboard-oy5krt4u3fyya5btd2fjtz.streamlit.app/"
DISCORD = "https://discord.gg/qKUCyV6CJ"


def _img(name, mime):
    p = DASH / "assets" / name
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode() if p.exists() else ""


def _ul(lines):
    return "<ul>" + "".join(f"<li>{x}</li>" for x in lines) + "</ul>"


@st.cache_data(ttl=600, show_spinner=False)
def build(sig):
    D = C.data()
    # ---- 숫자 (매일 바뀌어도 자동) ----
    j = D["BENJI"]["div"]
    ups = D["upgrades"]["BENJI"]
    up = pd.Timestamp(ups[0]) if ups else j["date_et"].max()
    post = j[j["date_et"] > up]
    wk = int(post["weekday_et"].isin(["Saturday", "Sunday"]).sum())
    h = {f: C.health(f, sig) for f in C.FUNDS}
    fails = sum(s != "ok" for f in C.FUNDS for s, _, _ in h[f])
    fr = C.fairness("BUIDL", sig)
    bad = fr[~fr["fair"]]
    top = bad.groupby("dst").size().sort_values(ascending=False)
    worst = bad[bad["dst"] == top.index[0]] if len(top) else bad
    mult = (worst.loc[worst["dev"] > 0, "dev"].median() + 1) if len(worst) else 0
    try:
        import market
        snap = json.loads(market.SNAP.read_text(encoding="utf-8"))
        rows = sorted([r for r in snap["rows"] if r["mcap"]], key=lambda r: -r["mcap"])
        rank = next((i + 1 for i, r in enumerate(rows) if r["name"] == "BUIDL"), None)
        cap = next((r["mcap"] for r in rows if r["name"] == "BUIDL"), 0)
        trad = [r["name"] for r in rows if r.get("issuer") in market.TRADITIONAL]
        tr = f", 전통 자산운용사 펀드 중 {trad.index('BUIDL') + 1}위" if "BUIDL" in trad else ""
        mtxt = f"토큰화 국채·MMF 시장 BUIDL {rank}위 (${cap / 1e9:,.2f}B){tr}" if rank else "토큰화 국채·MMF 시장 지도"
    except Exception:
        mtxt = "토큰화 국채·MMF 시장 지도"
    try:
        import whale_ai
        wb = (whale_ai.load().get("BUIDL") or {}).get("brief") or {}
        whale_line = wb.get("headline", "")
    except Exception:
        whale_line = ""

    # ---- 가이드 전용 카드 ----
    # 1번 결론 카드: 문제 · 방법 · 결과 세 칸
    def tile(tag, big, small, lines, cls=""):
        return (f'<div class="g-tile {cls}"><span class="g-tag">{tag}</span><div class="g-big">{big}</div>'
                f'<div class="g-small">{small}</div>{_ul(lines)}</div>')
    card_top = ('<div class="g-kicker">핵심 요약</div><h2>블록체인 기록 기반 투자설명서 배당 조항 일일 검증</h2><div class="g-tiles">'
                + tile("문제", f"{wk}회", "업그레이드 이후 토·일 배당 지급 (BENJI)",
                       ["투자설명서: '영업일마다 배당 선언'", "실제: 주말 지급 발생 → 문서와 불일치"], "t-red")
                + tile("방법", "매일 10:00", "무인 자동 대조",
                       ["블록체인 지급 기록 × 투자설명서", "수치 · 판정: 코드 / 문서 해석: 로컬 AI"], "t-blue")
                + tile("결과", "3일 → 3분", "수작업 추정 대비 처리 시간",
                       ["불일치 항목만 담당자에게 전달", "근거 확인 후 결론 기록 · 결재"], "t-green")
                + '</div>')

    # 9번 카드: 프롬프트 → 실제 답변 → 코드 검사 (운용 보수 예시, 저장된 사전 생성 결과 그대로)
    try:
        import qa
        ex = qa.load_examples().get(qa.EXAMPLE_QS[2]) or {}
    except Exception:
        ex = {}
    ans = ex.get("answer") or "- 연간 운용 보수 0.22%\n- 관리 수수료 0.15%\n- 기타 비용 0.07%\n- 면제 후 총 연간 운용 보수 0.20%"
    cands = ex.get("candidates") or []
    evn = [cands.index(e) + 1 for e in ex.get("evidence", []) if e in cands] or [1, 5]
    nums_ = re.findall(r"\d+(?:\.\d+)?", ans)
    ans_html = "<br>".join(re.sub(r"(\d+(?:\.\d+)?)", r"<mark>\1</mark>", "• " + html.escape(ln.lstrip("- "))) for ln in ans.split("\n") if ln.strip())
    tries = [s for s in ex.get("steps", []) if "차 답" in s]
    first_fail = next((s for s in tries if "걸림" in s), "")
    reason = "'~습니다' 문체" if "말투" in first_fail else (first_fail.split("걸림:")[-1].strip() if first_fail else "")
    timeline = (f'<div class="g-tl"><span class="x">1차 답변 ✗ {html.escape(reason)} 미통과</span><span class="ar">→</span>'
                f'<span>미통과 사유 포함 재작성 요청</span><span class="ar">→</span><span class="o">2차 답변 ✓ 통과</span><span class="ar">→</span><span>화면 표시</span></div>'
                if reason and len(tries) >= 2 else
                '<div class="g-tl"><span>LLM 답변</span><span class="ar">→</span><span>코드 검사</span><span class="ar">→</span><span class="x">미통과 시 사유 포함 재요청 (최대 3회)</span><span class="ar">→</span><span class="o">통과 시 화면 표시</span></div>')
    card_prompt = f"""<div class="g-kicker">생성형 AI 활용 방식 · 투자설명서 질의응답</div><h2>코드 검증을 통과한 AI 답변만 화면에 표시</h2>
<div class="g-three">
<div class="g-box"><h3>① LLM 지시 규칙 (프롬프트)</h3>{_ul([
        "검색된 문장 8개만 근거로 답변",
        "근거 부재 시 '찾지 못함'으로 응답",
        "숫자는 원문 표기 그대로 인용",
        "근거 문장 번호 함께 제출",
        "개조식 · 명사형 종결"])}</div>
<div class="g-ar">→</div>
<div class="g-box"><h3>② LLM 답변 (실제 사례: 운용 보수)</h3><div class="g-ans">{ans_html}</div>
<div class="g-ev">제출 근거: {' · '.join(f'{n}번' for n in evn)} 문장 (후보 8개 중)</div></div>
<div class="g-ar">→</div>
<div class="g-box"><h3>③ 코드 검증 (1개 항목이라도 미통과 시 차단)</h3>
<div class="g-chk"><b>✓ 근거 번호</b><span>{' · '.join(f'{n}번' for n in evn)} = 실제 제공 문장 · 미제공 번호 인용 시 차단</span></div>
<div class="g-chk"><b>✓ 숫자 대조</b><span>{' · '.join(dict.fromkeys(nums_))} → 근거 문장과 모두 일치 · 불일치 숫자 포함 시 차단</span></div>
<div class="g-chk"><b>✓ 문체</b><span>'~다' · '~습니다' 종결 시 차단 → 개조식 재작성</span></div>
<div class="g-chk"><b>✓ 형식</b><span>답변 · 근거 번호 · 검색 성공 여부를 지정 형식(JSON)으로 제출</span></div>
</div></div>
<h3 class="g-h3">실제 처리 과정</h3>{timeline}
<div class="g-note">3회 모두 미통과 시 '근거 확인 미통과' 표시 및 원문 제공 · 고래 브리핑: AI 자체 계산 수치($5.53M) 3회 연속 차단 → 차액 계산을 코드로 이관</div>"""
    brief_html = ""
    try:
        logs = sorted((C.ROOT / "logs").glob("brief_*.json"))
        if logs:
            b = json.loads(logs[-1].read_text(encoding="utf-8"))
            bb, fx = b["brief"], b["facts"]
            brief_html = (f"<h4>{ {'정상': '✅', '확인 필요': '🟡', '실패': '❌'}.get(fx.get('status'), '🟡') } {fx.get('date', '')} 배당 검증 일일 브리핑</h4>"
                          f"<b>{html.escape(bb.get('headline', ''))}</b><br>" + "<br>".join("• " + html.escape(x) for x in bb.get("points", [])) +
                          f"<br>👉 <b>할 일:</b> {html.escape(bb.get('action', ''))}")
    except Exception:
        brief_html = ""
    if not brief_html:
        brief_html = "<h4>🟡 배당 검증 일일 브리핑</h4><b>BENJI 배당 선언일 주말·휴일 포함 여부 확인 필요</b><br>• 업그레이드 후 주말 배당 지급<br>👉 <b>할 일:</b> 검토"
    card_discord = f"""<div class="g-kicker">매일 자동</div><h2>디스코드 일일 브리핑</h2><div class="g-discord">{brief_html}
<div class="g-f"><b>🐋 고래 흐름</b>{html.escape(whale_line)}</div><div class="g-f"><b>👉 검토하러 가기</b><span class="g-link">검토할 항목 열기</span></div>
<small>브리핑 에이전트 · 수치 · 표현 검증 통과 후 전송 · 개인 채널 + 공개 채널</small></div>"""
    card_end = ('<div class="g-kicker">결론 · 현업 활용 · 기대 효과</div><h2>투자설명서 개정 여부와 무관하게, 실제 지급 기록은 매일 검증</h2><div class="g-tiles four">'
                + tile("속도", "3일 → 3분", "수집~리포트 처리 시간 (수작업 추정 대비)", ["매일 10:00 자동 수행"], "t-blue")
                + tile("발견", f"{wk}회", "투자설명서와 다른 토·일 배당 자동 탐지", ["BENJI 업그레이드 이후"], "t-red")
                + tile("AI 검증", "98 / 98", "의미 오류 AI 문장 반려 권고", ["300건 측정 · 누락 0건"], "t-violet")
                + tile("전달", "매일", "디스코드 브리핑 · 개인 + 공개 채널", ["확인 필요 시 검토 화면 링크"], "t-green")
                + '</div><div class="g-endrow"><div class="g-use"><h3>현업 활용 방안</h3>'
                + "".join(f'<div class="g-u"><b>{a}</b><span>{b}</span></div>' for a, b in [
                    ("담당자", "검토 화면에서 근거 확인 → 결론 · 검토 의견 기록"),
                    ("팀", "공개 디스코드 채널로 일일 브리핑 공유"),
                    ("투자자", "배당 계산기 · 투자설명서 AI · 지갑 조회"),
                    ("감사 자료", "Excel 점검표 · 원문 링크 · 판정 규칙 제공")])
                + f'</div><div class="g-qr"><div><img src="{_img("qr_site.png", "image/png")}"><span>사이트 바로가기</span></div>'
                + f'<div><img src="{_img("qr_discord.png", "image/png")}"><span>일일 브리핑 구독</span></div></div></div>')

    nflow = sum(len(D[f]["flows"]) for f in C.FUNDS)
    ndiv = sum(len(D[f]["div"]) for f in C.FUNDS)
    stages = [   # (아이콘, 단계, 핵심 숫자, 도구)
        ("⛓", "수집", f"거래 {nflow:,}건", ["Blockscout", "Etherscan", "SEC EDGAR", "CoinGecko"]),
        ("🗂", "정제", f"배당 {ndiv:,}건", ["pandas", "미 동부 시간 기준 정렬", "거래 유형 분류"]),
        ("📐", "분석", "검사 4종", ["지급 요일·주기", "장부 대사", "잔고 비례 ±5%"]),
        ("🤖", "생성형 AI", "문서 41만 자", ["Ollama phi4 · gemma4", "BM25 검색", "LangGraph 에이전트"]),
        ("✅", "확인 · 전달", "매일 약 3분", ["코드 검증", "Streamlit · Plotly", "디스코드"]),
    ]
    nodes = "".join(
        f'<div class="g-node"><div class="g-ic">{ic}</div><div class="g-st">{i}. {nm}</div><div class="g-num">{num}</div>'
        + "".join(f'<span class="g-chip">{c}</span>' for c in chips) + "</div>"
        for i, (ic, nm, num, chips) in enumerate(stages, 1))
    card_flow = ('<div class="g-kicker">데이터 처리 · 분석 흐름 · 매일 10:00 자동 수행</div><h2>수집부터 전달까지 일괄 처리, 매일 약 3분</h2>'
                 f'<div class="g-pipe"><div class="g-line"><i></i></div>{nodes}</div>'
                 '<div class="g-band"><div class="b-code" style="grid-column:1/4">코드: 수집 · 정제 · 수치 계산 · 판정</div>'
                 '<div class="b-ai">로컬 AI: 문서 해석 · 요약</div><div class="b-man">코드 검증 → 담당자 결재</div></div>')


    # 관제실 에이전트: 프롬프트는 agent/stack_a.py · report_agent.py 그대로 요약, 예시는 효과 측정(eval/report_eval_20261117_1936) 실제 문장
    roles = [  # (에이전트, 코드가 하는 일, LLM 프롬프트 요지)
        ("총괄", "조사 과제 3건 순차 배정", None),
        ("문서 분석", "투자설명서 키워드 검색", "원문 문장만 근거로 1문장 요약"),
        ("조사", "분석 도구 3종 실행 (주말 집계 · 시작 시점 · 업그레이드)", "도구 결과 수치만 사용해 2문장 작성, 단정 표현 금지"),
        ("검증", "별도 경로 재계산 → 통과 · 기각 판정", "재계산 결과와 판정 사유 1문장 설명"),
        ("감사", "주장 내 수치의 도구 결과 존재 여부 점검", "점검 결과 1문장 기록"),
        ("보고", "수치별 원천 항목 · 의미 매핑 → 승인 · 반려 권고", "수치의 의미 일치 여부 엄격 판정 (JSON)"),
        ("결재", "담당자 승인 · 반려", None),
    ]
    rows = "".join(
        f'<tr><td class="a">{a}</td><td><span class="k k-code">코드</span>{c}</td>'
        + (f'<td><span class="k k-ai">LLM</span>{pr}</td>' if pr else '<td class="none">—</td>') + '</tr>'
        for a, c, pr in roles)
    card_agents = f"""<div class="g-kicker">AI 감사 관제실 · 실행 기록 요약 · gemma4 26B (로컬)</div><h2>에이전트별 프롬프트 및 입출력</h2>
<div class="g-ag"><div><table class="g-tbl"><tr><th>에이전트</th><th>코드 담당 업무</th><th>LLM 프롬프트 (요지)</th></tr>{rows}</table>
<div class="g-ev">원칙: 흐름 제어 · 도구 실행 · 판정은 코드, LLM은 지정된 문장 작성만 담당</div></div>
<div class="g-trace"><h3>실제 사례 · BENJI 주말 배당 조사</h3>
<div class="g-step"><b>조사 · 입력</b><span>도구 결과: 업그레이드 전 배당 <mark>125</mark>건 · 이후 <mark>528</mark>건 · 이후 주말 비율 <mark>27.5</mark>%</span></div>
<div class="g-step"><b>조사 · 출력</b><span class="bad">"업그레이드 이후 사용자 수가 <mark>125</mark>명에서 <mark>528</mark>명으로 <mark>27.5</mark>% 증가"</span></div>
<div class="g-step"><b>감사</b><span class="ok">수치 전부 도구 결과에 존재 → 통과</span><em>수치 존재 여부만 점검, 의미는 점검 범위 밖</em></div>
<div class="g-step"><b>보고</b><span class="bad">125 · 528: '사용자 수'로 기술 → 실제 '배당 지급 건수'<br>27.5: '증가율'로 기술 → 실제 '주말 지급 비율(%)'</span><em>→ 반려 권고</em></div>
<div class="g-step"><b>결재</b><span>담당자 반려 → 재조사</span></div>
<div class="g-note">동일 방식 300건 측정: 의미 오류 문장 98건 전수 반려 권고 · 정상 환매 문장 100건 전수 승인 권고</div></div></div>"""

    cimg = _img("console_dark.jpg", "image/jpeg")
    try:
        console = (DASH / ".console_url").read_text(encoding="utf-8").strip() or None
    except OSError:
        console = None      # streamlit.app: 관제실은 이 PC에서만 → 버튼 없음
    S = [
        dict(kind="card", page="", html=card_top, t="핵심 요약", l=["블록체인 기록과 투자설명서의 일일 자동 대조", "AI 산출물은 코드로 검증, 최종 판단은 담당자"]),
        dict(page="", target="market", zoom=1.0, t="분석 대상 선정 배경",
             l=[mtxt, "BENJI: 공모 등록 펀드로 공개 투자설명서와 대조 가능"]),
        dict(kind="card", page="", html=card_flow, t="데이터 처리 · 분석 흐름",
             l=["블록체인 기록 · SEC 공시 · 시장 자료 수집 → pandas 정제 → 코드 기반 분석", "생성형 AI: 문서 해석 · 요약 · 브리핑 작성, 산출물은 코드로 검증"]),
        dict(page="", target="health", t="일일 자동 점검",
             l=["배당 연속성 · 장부 대사 · 잔고 비례 · 문서 불일치 4개 항목 점검", f"미통과 {fails}개 항목만 '검토 필요'로 담당자에게 전달"]),
        dict(page="", target="callout..bcal", t="핵심 발견: 컨트랙트 변경, 투자설명서 미반영",
             l=[f"BENJI 업그레이드({up.date()}) 이후 토·일 지급 {wk}회 / {len(post)}회 · 투자설명서: '영업일마다 선언'",
                f"컨트랙트 {len(ups)}회 변경에도 투자설명서(2026-08 재공시) 문구 유지 → 일자별 기록으로만 확인 가능"]),
        dict(page="review", target="review1", t="검토 대상 항목의 담당자 판단",
             l=["투자설명서 원문 · 업그레이드 전후 기록 · AI 판정 근거를 한 화면에 제공", "담당자 결론(문제 없음 · 추가 확인 · 보고 필요) 및 검토 의견 기록"]),
        dict(page="lookup", target="fair", zoom=1.15, t=f"보유 잔고 대비 {mult:,.0f}배 배당 수령 지갑",
             l=[f"BUIDL 배당 {len(fr):,}건 중 {len(bad):,}건({len(bad) / len(fr) * 100:.0f}%) 잔고 비례 기준 이탈",
                "이더리움 외 보유분(타 체인 · 장부) 포함 배당으로 추정 → 담당자 확인 대상"]),
        dict(page="ask", target="answer", t="투자설명서 질의응답 (원문 41만 자 기반)",
             l=["예시: 운용 보수 총 0.22%, 면제 후 0.20% (근거 원문 병기)", "로컬 LLM: 원문 내 관련 문장 검색 후 해당 문장만으로 답변 작성"]),
        dict(kind="card", page="ask", html=card_prompt, t="프롬프트 설계와 코드 검증",
             l=["프롬프트: 검색된 문장만 근거로 사용, 숫자는 원문 그대로 인용", "코드 검증: 근거 번호 · 숫자 · 문체 점검, 미통과 시 사유 포함 재작성 요청 (최대 3회)"]),
        dict(kind="image", page="ask", img=cimg, box=[1.6, 24.5, 64.2, 49.0], t="AI 감사 관제실: 6개 에이전트 역할 분담",
             live=console and [console, "실제 관제실 열기 ↗"],
             l=["총괄 → 문서 분석 → 조사 → 검증 → 감사 → 보고 → 담당자 결재", "검증 · 감사 통과 건만 결재 단계로 상신"]),
        dict(kind="image", page="ask", img=cimg, box=[1.6, 75.0, 48.0, 25.0], t="AI 오류 방지 체계",
             live=console and [console, "실제 관제실 열기 ↗"],
             l=["의미 오류 조사 문장: 반려 · 재계산 일치: 승인 · 근거 없는 가설: 검증 단계 기각", "수치는 정확하나 의미가 다른 문장도 반려 권고 (300건 측정, 98건 전수 탐지)"]),
        dict(kind="card", page="ask", html=card_agents, t="에이전트별 프롬프트 및 입출력",
             l=["흐름 제어 · 도구 실행 · 판정은 코드, LLM(gemma4 로컬)은 지정된 문장 작성만 담당",
                "실제 사례: 수치는 정확하나 의미가 다른 문장 → 감사 통과, 보고 에이전트가 탐지"],
             live=console and [console, "실제 실행 기록 열기 ↗"]),
        dict(kind="card", page="ask", html=card_discord, t="일일 자동 브리핑", live=[DISCORD, "실제 디스코드 열기 ↗"],
             l=["수집 완료 후 AI가 결론 · 고래 동향 · 조치 사항 요약 → 디스코드 전송", "확인 필요 시 검토 화면 링크 제공"]),
        dict(kind="card", page="ask", html=card_end, t="결론 및 기대 효과",
             l=["처리 시간 약 3일 → 약 3분, 매일 자동 수행 · AI 산출물은 코드 검증, 최종 판단은 담당자", "QR 코드로 사이트 및 일일 브리핑 즉시 이용 가능"]),
    ]
    for i, s in enumerate(S, 1):
        s["n"] = i
    return S


# 본문은 부모 화면(사이트 본체)에서 실행: 컴포넌트 칸(iframe) 안에서는 화면 이동이 막혀 있음
CODE = r"""
(function () {
  const P = window, D = document, data = window.__gData;
  const G = P.__guide || (P.__guide = {});
  G.data = data;
  const BAR = 150, HEAD = 64;

  function css() {
    if (D.getElementById("g-style")) return;
    const s = D.createElement("style"); s.id = "g-style";
    s.textContent = `
      [class*="st-key-g-"] { height:0 !important; min-height:0 !important; margin-bottom:-1rem; overflow:hidden; border:0 !important; padding:0 !important; }
      #g-toggle { position:fixed; top:12px; right:150px; z-index:1000100; display:flex; gap:8px; align-items:center; cursor:pointer;
        font:600 13px "Malgun Gothic",sans-serif; color:#9ca3af; user-select:none; }
      #g-toggle .sw { width:38px; height:22px; border-radius:11px; background:#374151; position:relative; transition:background .25s; }
      #g-toggle .sw::after { content:""; position:absolute; top:3px; left:3px; width:16px; height:16px; border-radius:50%; background:#fff; transition:transform .25s; }
      #g-toggle.on { color:#f3f4f6; } #g-toggle.on .sw { background:#e0a100; } #g-toggle.on .sw::after { transform:translateX(16px); }
      #g-spot { position:fixed; z-index:1000050; border:3px solid #e0a100; border-radius:10px; pointer-events:none; display:none;
        box-shadow:0 0 0 200vmax rgba(0,0,0,.62); transition:left .45s cubic-bezier(.4,0,.2,1), top .45s cubic-bezier(.4,0,.2,1), width .45s cubic-bezier(.4,0,.2,1), height .45s cubic-bezier(.4,0,.2,1); }
      #g-dim { position:fixed; inset:0; z-index:1000040; background:rgba(0,0,0,.72); display:none; }
      #g-card { position:fixed; z-index:1000060; left:50%; top:calc(50% - ${BAR/2}px); transform:translate(-50%,-50%); width:min(1100px,92vw);
        max-height:calc(100vh - ${BAR + 40}px); overflow:auto; background:#11151c; border:1px solid rgba(255,255,255,.14); border-radius:14px;
        padding:30px 36px; color:#f3f4f6; font-family:"Malgun Gothic",sans-serif; display:none; box-shadow:0 20px 60px rgba(0,0,0,.6); }
      #g-card h2 { margin:4px 0 16px; font-size:30px; } #g-card h3 { margin:0 0 8px; font-size:17px; color:#e0a100; }
      #g-card ul { margin:0; padding-left:22px; font-size:20px; line-height:1.7; }
      #g-card .g-kicker { color:#9ca3af; font-size:14px; }
      #g-card .g-cols { display:grid; grid-template-columns:1fr 1fr; gap:18px; align-items:start; }
      #g-card .g-box { background:#161b22; border:1px solid rgba(255,255,255,.1); border-radius:10px; padding:16px 18px; }
      #g-card .g-box ul { font-size:17px; }
      #g-card .g-note { margin-top:16px; font-size:15px; color:#fcd34d; }
      #g-card .g-discord { background:#2b2d31; border-left:4px solid #e0a100; border-radius:8px; padding:16px 20px; font-size:16px; line-height:1.6; }
      #g-card .g-discord h4 { margin:0 0 8px; font-size:18px; } #g-card .g-f { margin-top:10px; } #g-card .g-f b { display:block; font-size:14px; }
      #g-card .g-link { color:#00a8fc; } #g-card small { display:block; margin-top:10px; color:#949ba4; }
      #g-card .g-qr { display:flex; gap:22px; justify-content:center; }
      #g-card .g-qr div { text-align:center; } #g-card .g-qr img { width:170px; height:170px; background:#fff; padding:8px; border-radius:8px; display:block; }
      #g-card .g-qr span { font-size:15px; display:block; margin-top:6px; }
      #g-card.img { padding:0; width:auto; max-width:94vw; overflow:hidden; background:#000; line-height:0; }
      #g-card.img .g-frame { position:relative; display:inline-block; }
      #g-card.img img.g-shot { display:block; max-width:94vw; max-height:calc(100vh - ${BAR + 90}px); width:auto; height:auto; }
      #g-card.img .g-ispot { position:absolute; border:3px solid #e0a100; border-radius:10px; box-shadow:0 0 0 200vmax rgba(0,0,0,.55); transition:all .45s cubic-bezier(.4,0,.2,1); }
      #g-bar { position:fixed; left:0; right:0; bottom:0; height:${BAR}px; z-index:1000080; background:rgba(14,17,23,.96); border-top:1px solid rgba(255,255,255,.12);
        display:none; grid-template-columns:1fr auto; gap:24px; padding:16px 40px 12px; color:#f3f4f6; font-family:"Malgun Gothic",sans-serif; }
      #g-bar .no { font-size:13px; color:#e0a100; } #g-bar .tt { font-size:24px; font-weight:700; margin:2px 0 6px; }
      #g-bar ul { margin:0; padding-left:20px; font-size:18px; line-height:1.5; }
      #g-bar .ctl { display:flex; gap:10px; align-items:center; padding-top:14px; }
      #g-bar button { font:inherit; font-size:16px; padding:9px 18px; border-radius:8px; border:1px solid rgba(255,255,255,.14); background:#1f2937; color:#f3f4f6; cursor:pointer; }
      #g-bar a.live { font-size:15px; padding:9px 14px; border-radius:8px; border:1px solid #e0a100; color:#fcd34d; text-decoration:none; margin-right:6px; }
      #g-bar a.live:hover { background:rgba(224,161,0,.15); }
      #g-card .g-flow { display:flex; align-items:stretch; gap:6px; }
      #g-card .g-flow .g-box { flex:1; padding:12px 12px; } #g-card .g-flow h3 { font-size:15px; }
      #g-card .g-flow ul { font-size:14px; padding-left:16px; line-height:1.55; }
      #g-card .g-arr { align-self:center; color:#e0a100; font-size:22px; }
      #g-card .g-tiles { display:grid; grid-template-columns:repeat(3,1fr); gap:16px; }
      #g-card .g-tile { background:#161b22; border:1px solid rgba(255,255,255,.1); border-top:4px solid #e0a100; border-radius:10px; padding:16px 18px; }
      #g-card .g-tile.t-red { border-top-color:#f87171; } #g-card .g-tile.t-blue { border-top-color:#60a5fa; } #g-card .g-tile.t-green { border-top-color:#34d399; }
      #g-card .g-tag { font-size:13px; font-weight:700; color:#9ca3af; }
      #g-card .g-big { font-size:40px; font-weight:800; line-height:1.15; margin:4px 0 2px; font-variant-numeric:tabular-nums; }
      #g-card .t-red .g-big { color:#fca5a5; } #g-card .t-blue .g-big { color:#93c5fd; } #g-card .t-green .g-big { color:#6ee7b7; }
      #g-card .g-small { font-size:14px; color:#9ca3af; margin-bottom:10px; }
      #g-card .g-tile ul { font-size:16px; padding-left:18px; line-height:1.6; }
      #g-card .g-pipe { position:relative; display:grid; grid-template-columns:repeat(5,1fr); gap:10px; margin-top:6px; }
      #g-card .g-line { position:absolute; left:10%; right:10%; top:31px; height:3px; background:rgba(224,161,0,.35); overflow:hidden; border-radius:2px; }
      #g-card .g-line i { position:absolute; top:0; left:-20%; width:20%; height:100%; background:linear-gradient(90deg,transparent,#e0a100,transparent); animation:gflow 2.4s linear infinite; }
      @keyframes gflow { to { left:100%; } }
      @media (prefers-reduced-motion: reduce) { #g-card .g-line i { animation:none; display:none; } }
      #g-card .g-node { position:relative; text-align:center; }
      #g-card .g-ic { width:62px; height:62px; margin:0 auto 8px; border-radius:50%; background:#1f2937; border:2px solid #e0a100; display:flex; align-items:center; justify-content:center; font-size:28px; }
      #g-card .g-st { font-size:17px; font-weight:700; }
      #g-card .g-num { font-size:21px; font-weight:800; color:#fcd34d; margin:2px 0 8px; font-variant-numeric:tabular-nums; }
      #g-card .g-chip { display:inline-block; font-size:12.5px; padding:3px 8px; margin:2px; border-radius:999px; background:#1f2937; border:1px solid rgba(255,255,255,.12); color:#d1d5db; }
      #g-card .g-band { display:grid; grid-template-columns:repeat(5,1fr); gap:10px; margin-top:16px; font-size:14px; font-weight:700; text-align:center; }
      #g-card .g-band div { padding:8px; border-radius:8px; }
      #g-card .b-code { background:rgba(96,165,250,.15); color:#93c5fd; } #g-card .b-ai { background:rgba(167,139,250,.18); color:#c4b5fd; }
      #g-card .b-man { background:rgba(52,211,153,.15); color:#6ee7b7; }
      #g-card .g-three { display:grid; grid-template-columns:1fr auto 1.15fr auto 1.35fr; gap:8px; align-items:stretch; }
      #g-card .g-three .g-box { padding:14px 14px; } #g-card .g-three ul { font-size:15px; padding-left:18px; line-height:1.6; }
      #g-card .g-ar { align-self:center; color:#e0a100; font-size:24px; }
      #g-card .g-ans { font-size:15px; line-height:1.65; background:#0d1117; border-radius:8px; padding:10px 12px; }
      #g-card mark { background:rgba(224,161,0,.3); color:#fde68a; padding:0 2px; border-radius:3px; }
      #g-card .g-ev { font-size:13px; color:#9ca3af; margin-top:8px; }
      #g-card .g-chk { display:grid; grid-template-columns:92px 1fr; gap:8px; font-size:14.5px; line-height:1.45; padding:7px 0; border-bottom:1px solid rgba(255,255,255,.07); }
      #g-card .g-chk b { color:#6ee7b7; } #g-card .g-chk:last-child { border-bottom:0; }
      #g-card .g-h3 { margin:16px 0 8px !important; font-size:15px !important; color:#9ca3af !important; }
      #g-card .g-tl { display:flex; flex-wrap:wrap; align-items:center; gap:8px; font-size:15px; }
      #g-card .g-tl span { padding:6px 12px; border-radius:8px; background:#1f2937; }
      #g-card .g-tl span.ar { background:none; padding:0; color:#e0a100; }
      #g-card .g-tl span.x { background:rgba(248,113,113,.16); color:#fca5a5; } #g-card .g-tl span.o { background:rgba(52,211,153,.16); color:#6ee7b7; }
      #g-card .g-tiles.four { grid-template-columns:repeat(4,1fr); }
      #g-card .g-tiles.four .g-big { font-size:34px; }
      #g-card .g-tile.t-violet { border-top-color:#a78bfa; } #g-card .t-violet .g-big { color:#c4b5fd; }
      #g-card .g-endrow { display:grid; grid-template-columns:1fr auto; gap:20px; margin-top:16px; align-items:center; }
      #g-card .g-use h3 { margin:0 0 8px; }
      #g-card .g-u { display:grid; grid-template-columns:84px 1fr; gap:10px; font-size:16px; padding:6px 0; border-bottom:1px solid rgba(255,255,255,.07); }
      #g-card .g-u b { color:#fcd34d; } #g-card .g-u:last-child { border-bottom:0; }
      #g-card .g-endrow .g-qr img { width:150px; height:150px; }
      #g-card .g-ag { display:grid; grid-template-columns:1.25fr 1fr; gap:18px; align-items:start; }
      #g-card .g-tbl { width:100%; border-collapse:collapse; font-size:14px; }
      #g-card .g-tbl th { text-align:left; font-size:12.5px; color:#9ca3af; font-weight:600; padding:4px 6px; border-bottom:1px solid rgba(255,255,255,.15); }
      #g-card .g-tbl td { padding:6px 6px; border-bottom:1px solid rgba(255,255,255,.07); vertical-align:top; line-height:1.4; }
      #g-card .g-tbl td.a { font-weight:700; white-space:nowrap; color:#f3f4f6; } #g-card .g-tbl td.none { color:#6b7280; }
      #g-card .k { display:inline-block; font-size:11px; font-weight:700; padding:1px 6px; border-radius:4px; margin-right:6px; vertical-align:1px; }
      #g-card .k-code { background:rgba(96,165,250,.18); color:#93c5fd; } #g-card .k-ai { background:rgba(167,139,250,.2); color:#c4b5fd; }
      #g-card .g-trace { background:#161b22; border:1px solid rgba(255,255,255,.1); border-radius:10px; padding:12px 14px; }
      #g-card .g-trace h3 { margin:0 0 8px; font-size:15px; }
      #g-card .g-step { display:grid; grid-template-columns:78px 1fr; gap:4px 8px; font-size:14px; line-height:1.45; padding:6px 0; border-bottom:1px dashed rgba(255,255,255,.1); }
      #g-card .g-step b { color:#9ca3af; font-size:12.5px; padding-top:2px; }
      #g-card .g-step em { grid-column:2; font-style:normal; font-size:12.5px; color:#9ca3af; }
      #g-card .g-step .bad { color:#fca5a5; } #g-card .g-step .ok { color:#6ee7b7; }
      #g-card .g-trace .g-note { margin-top:10px; font-size:13.5px; }
      #g-bar button:disabled { opacity:.45; cursor:default; }
      #g-bar button.pri { background:#e0a100; color:#111; border-color:#e0a100; font-weight:700; }
      #g-bar .meta { font-size:12px; color:#9ca3af; text-align:right; margin-top:8px; }
      #g-bar .clock { font-size:15px; color:#f3f4f6; font-variant-numeric:tabular-nums; text-align:right; }
      #g-prog { position:absolute; left:0; top:0; height:3px; background:#e0a100; transition:width .4s; }
      [data-testid="stMain"] { transition: zoom .3s; }`;
    D.head.appendChild(s);
  }
  function el(id, tag, parent) { let e = D.getElementById(id); if (!e) { e = D.createElement(tag || "div"); e.id = id; (parent || D.body).appendChild(e); } return e; }

  // 주소 = 앞부분(base) + 화면 이름. 이 PC는 base "/", streamlit.app은 "/~/+/"
  const PAGES = ["whale", "calc", "ask", "lookup", "review", "analysis", "console"];
  function split() {
    const p = P.location.pathname, i = p.lastIndexOf("/"), last = p.slice(i + 1);
    if (PAGES.includes(last)) return { base: p.slice(0, i + 1), page: last };
    return { base: last ? p + "/" : p, page: "" };
  }
  function pageOf() { return split().page; }
  function url(page, n) { return P.location.origin + split().base + page + (n ? "?guide=" + n : ""); }
  function main() { return D.querySelector('[data-testid="stMain"]'); }

  function build() {
    css();
    const tg = el("g-toggle"); tg.innerHTML = '<span>가이드 모드</span><div class="sw"></div>';
    tg.onclick = () => { if (data.active) { P.sessionStorage.removeItem("gStart"); P.location.href = url(pageOf(), 0); } else { P.sessionStorage.removeItem("gStart"); P.location.href = url("", 1); } };
    el("g-dim"); el("g-spot"); el("g-card");
    const bar = el("g-bar");
    if (!bar.dataset.ready) {
      bar.innerHTML = '<div id="g-prog"></div><div><div class="no"></div><div class="tt"></div><ul></ul></div>' +
        '<div><div class="clock"></div><div class="ctl"><a class="live" target="_blank" rel="noopener"></a><button class="prev">← 이전</button><button class="next pri">다음 →</button></div>' +
        '<div class="meta">← → · 스페이스 = 다음 · Esc = 끄기</div></div>';
      bar.querySelector(".prev").onclick = () => go(G.n - 1);
      bar.querySelector(".next").onclick = () => go(G.n + 1);
      bar.dataset.ready = "1";
    }
    if (!G.keys) {
      G.keys = true;
      D.addEventListener("keydown", e => {
        const d = G.data; if (!d || !d.active) return;
        const t = e.target; if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable)) return;
        if (e.key === "ArrowRight" || e.key === " " || e.key === "PageDown") { e.preventDefault(); go(G.n + 1); }
        else if (e.key === "ArrowLeft" || e.key === "PageUp") { e.preventDefault(); go(G.n - 1); }
        else if (e.key === "Escape") { P.location.href = url(pageOf(), 0); }
      }, true);
    }
    tg.classList.toggle("on", !!data.active);
  }

  function go(n) {
    const S = G.data.steps; if (n < 1 || n > S.length) return;
    const s = S[n - 1];
    if (s.page !== pageOf()) { P.location.href = url(s.page, n); return; }
    P.history.replaceState(null, "", url(s.page, n));
    render(n);
  }

  function findBox(name) {
    const [na, nb] = name.includes("..") ? name.split("..") : [name, name];
    const a = D.querySelector(".st-key-g-" + na + "-a"), b = D.querySelector(".st-key-g-" + nb + "-b");
    if (!a || !b) return null;
    const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
    const blk = D.querySelector('[data-testid="stMainBlockContainer"]') || main();
    const rc = blk.getBoundingClientRect();
    return { left: rc.left + 8, top: ra.top - 6, width: rc.width - 16, height: Math.max(40, rb.top - ra.top + 10) };
  }

  function place() {
    const s = G.data.steps[G.n - 1], spot = D.getElementById("g-spot");
    if (!s || s.kind) { spot.style.display = "none"; return; }
    const r = findBox(s.target);
    if (!r) { spot.style.display = "none"; return; }
    Object.assign(spot.style, { display: "block", left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px" });
  }

  function scrollTo(name, tries, fitted) {
    const m = main(); let r = findBox(name);
    if (!r) { if (tries > 0) setTimeout(() => scrollTo(name, tries - 1, fitted), 300); return; }
    const avail = P.innerHeight - BAR - HEAD - 20;
    if (!fitted && r.height > avail) {          // 화면보다 크면 한 화면에 들어오게 축소
      const z = Math.max(0.5, (parseFloat(m.style.zoom) || 1) * avail / r.height);
      m.style.zoom = z.toFixed(3);
      setTimeout(() => scrollTo(name, tries, true), 120);
      return;
    }
    const want = r.height < avail ? HEAD + (avail - r.height) / 2 : HEAD + 10;
    const z = parseFloat(m.style.zoom) || 1;     // 확대 상태에선 스크롤 단위가 화면 단위와 다름
    m.scrollBy({ top: (r.top - want) / z, behavior: "smooth" });
  }

  function render(n) {
    G.n = n;
    const S = G.data.steps, s = S[n - 1];
    if (!P.sessionStorage.getItem("gStart")) P.sessionStorage.setItem("gStart", String(Date.now()));
    const bar = D.getElementById("g-bar"); bar.style.display = "grid";
    bar.querySelector(".no").textContent = n + " / " + S.length;
    bar.querySelector(".tt").textContent = s.t;
    bar.querySelector("ul").innerHTML = s.l.map(x => "<li>" + x + "</li>").join("");
    D.getElementById("g-prog").style.width = (n / S.length * 100) + "%";
    bar.querySelector(".prev").disabled = n === 1;
    const lv = bar.querySelector(".live");
    if (s.live) { lv.href = s.live[0]; lv.textContent = s.live[1]; lv.style.display = "inline-block"; } else { lv.style.display = "none"; }
    bar.querySelector(".next").textContent = n === S.length ? "끝" : "다음 →";
    bar.querySelector(".next").disabled = n === S.length;
    const card = D.getElementById("g-card"), dim = D.getElementById("g-dim"), m = main();
    if (m) m.style.zoom = s.zoom || 1;
    if (s.kind === "card") {
      card.className = ""; card.innerHTML = s.html; card.style.display = "block"; dim.style.display = "block";
    } else if (s.kind === "image") {
      card.className = "img";
      if (!card.querySelector(".g-shot") || card.dataset.img !== s.img.slice(0, 64)) {
        card.innerHTML = '<div class="g-frame"><img class="g-shot"><div class="g-ispot"></div></div>';
        card.querySelector(".g-shot").src = s.img; card.dataset.img = s.img.slice(0, 64);
      }
      const b = s.box, sp = card.querySelector(".g-ispot");
      Object.assign(sp.style, { left: b[0] + "%", top: b[1] + "%", width: b[2] + "%", height: b[3] + "%" });
      card.style.display = "block"; dim.style.display = "block";
    } else {
      card.style.display = "none"; dim.style.display = "none";
      const my = (G.seq = (G.seq || 0) + 1);      // 차트가 늦게 그려지면 크기가 바뀌므로 두 번 맞춤
      setTimeout(() => { if (G.seq === my) scrollTo(s.target, 40); }, 500);
      setTimeout(() => { if (G.seq === my) scrollTo(s.target, 10); }, 1800);
    }
    place();
  }

  function dock() {
    const tg = D.getElementById("g-toggle"); if (!tg) return;
    let left = P.innerWidth - 60;
    D.querySelectorAll('[data-testid="stToolbarActions"] *, [data-testid="stAppDeployButton"], [data-testid="stMainMenu"]').forEach(e => {
      const r = e.getBoundingClientRect(); if (r.width > 0 && r.top < 60 && r.left > P.innerWidth / 2) left = Math.min(left, r.left);
    });
    tg.style.right = Math.round(P.innerWidth - left + 16) + "px";
  }
  function tick() {
    const st = +P.sessionStorage.getItem("gStart") || Date.now(), sec = Math.floor((Date.now() - st) / 1000);
    const c = D.querySelector("#g-bar .clock");
    if (c) { c.textContent = Math.floor(sec / 60) + ":" + String(sec % 60).padStart(2, "0") + " / 5:00"; c.style.color = sec > 300 ? "#f87171" : "#f3f4f6"; }
  }

  build(); dock(); P.setTimeout(dock, 1500);
  if (!data.active) {
    ["g-bar", "g-spot", "g-card", "g-dim"].forEach(id => { const e = D.getElementById(id); if (e) e.style.display = "none"; });
    const m = main(); if (m) m.style.zoom = 1;
    return;
  }
  const n = Math.min(Math.max(1, data.step), data.steps.length);
  if (n === 1) P.sessionStorage.removeItem("gStart");   // 1단계로 열면 경과 시간 새로 시작
  if (data.steps[n - 1].page !== pageOf()) { P.location.href = url(data.steps[n - 1].page, n); return; }
  render(n);
  if (!G.timer) { G.timer = P.setInterval(() => { tick(); if (G.data && G.data.active) place(); }, 250); }
})();
"""

LOADER = """<script>
window.parent.__gData = __DATA__;
const s = window.parent.document.createElement("script");
s.textContent = __CODE__;
window.parent.document.body.appendChild(s);
s.remove();
</script>"""


def mount():
    """app.py가 매 화면마다 부름. 가이드가 꺼져 있어도 토글은 보이게."""
    g = st.query_params.get("guide")
    active = g is not None and g != "0"
    try:
        n = int(g) if g else 1
    except ValueError:
        n = 1
    steps = build(C.data_signature()) if active else []
    payload = {"active": active, "step": n, "steps": steps}
    components.html(LOADER.replace("__CODE__", json.dumps(CODE)).replace("__DATA__", json.dumps(payload, ensure_ascii=False)), height=0)
