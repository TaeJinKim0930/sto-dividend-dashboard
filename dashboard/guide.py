# -*- coding: utf-8 -*-
"""가이드 모드: 발표자가 '다음'만 누르면 데이터 흐름 순서로 사이트를 안내 (13단계, 약 5분).

켜기: 오른쪽 위 '가이드 모드' 토글 또는 주소 끝 ?guide=1
넘기기: 자막 띠 버튼, 키보드 ←/→ (스페이스 = 다음), Esc = 끄기
구조: 파이썬이 단계 내용(숫자는 데이터에서 계산)을 만들고, 화면에 작은 스크립트를 심어
      자막 띠·스포트라이트·확대·키보드를 처리. 비출 구간은 각 화면의 gmark("이름-a"/"이름-b") 표시 사이.
설계: 발표_준비/가이드모드_설계.md
"""
import base64
import html
import json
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
    card_top = f"""<div class="g-kicker">시연 전 한 줄 정리</div><h2>결론 먼저</h2>{_ul([
        "블록체인 지급 기록으로 <b>투자설명서와 다른 배당 방식</b>을 매일 자동 탐지",
        "AI는 문서를 읽고 요약, <b>숫자와 판정은 코드</b>가 다시 확인",
        "어긋난 항목만 <b>담당자가 근거를 보고 결재</b>"])}"""
    card_prompt = f"""<div class="g-kicker">생성형 AI 사용 방식</div><h2>LLM에게 주는 규칙 · 코드가 하는 확인</h2>
<div class="g-cols"><div class="g-box"><h3>프롬프트 (투자설명서 질의응답 발췌)</h3>{_ul([
        "아래 [문장]만 근거로 한국어로 답한다",
        "문장에 없는 내용은 지어내지 않는다, 답이 없으면 '찾지 못함'",
        "숫자는 문장에 있는 그대로, 근거 문장 번호를 함께 제출",
        "개조식, 명사형 끝맺음 · 추측 표현 금지"])}</div>
<div class="g-box"><h3>코드 검사 (통과해야 화면에 표시)</h3>{_ul([
        "근거 번호가 실제로 준 문장인지",
        "답 속 숫자가 근거 문장에 있는지",
        "말투·단정 표현·투자 권유 표현",
        "걸리면 이유를 알려 다시 쓰게 함 (최대 3회)"])}</div></div>
<div class="g-note">실제 사례: 고래 브리핑에서 LLM이 직접 계산한 숫자($5.53M)를 검사가 3번 연속 차단 → 차액은 코드가 계산해 '사실'로 제공하도록 개선</div>"""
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
    card_discord = f"""<div class="g-kicker">매일 자동</div><h2>디스코드 브리핑</h2><div class="g-discord">{brief_html}
<div class="g-f"><b>🐋 고래 흐름</b>{html.escape(whale_line)}</div><div class="g-f"><b>👉 검토하러 가기</b><span class="g-link">검토할 항목 열기</span></div>
<small>브리핑 에이전트 · 숫자·표현 검사 통과 후 전송 · 개인 채널 + 공개 채널</small></div>"""
    card_end = f"""<div class="g-kicker">결론 · 현업 활용 · 효과</div><h2>문서는 그대로여도, 기록은 매일 확인</h2>
<div class="g-cols"><div class="g-box">{_ul([
        "수집부터 리포트까지: 약 3일(수작업 추정) → <b>약 3분, 매일 자동</b>",
        "뜻이 틀린 AI 조사 문장 <b>98건 모두 반려 권고</b> (300건 측정)",
        f"문서와 다른 배당 요일 자동 탐지 (BENJI 토·일 {wk}회)",
        "검토 화면에서 근거 확인 → 담당자 결론 기록 · Excel 점검표 제공"])}</div>
<div class="g-qr"><div><img src="{_img('qr_site.png', 'image/png')}"><span>사이트 (지금 써 보기)</span></div>
<div><img src="{_img('qr_discord.png', 'image/png')}"><span>매일 브리핑 받기</span></div></div></div>"""

    nflow = sum(len(D[f]["flows"]) for f in C.FUNDS)
    ndiv = sum(len(D[f]["div"]) for f in C.FUNDS)
    flow = [
        ("수집", ["Blockscout · Etherscan: 토큰 이체·잔고", "SEC EDGAR: 투자설명서 원문", "CoinGecko: 시장 규모"]),
        ("정제", ["pandas: 배당·매매·이전 분류", "미국 동부 날짜 기준 정리", f"거래 {nflow:,}건 · 배당 {ndiv:,}건"]),
        ("분석 (코드)", ["지급 요일·주기 · 장부 대사", "잔고 비례(±5%) 검사", "투자설명서 조항과 대조"]),
        ("생성형 AI (로컬)", ["Ollama phi4 · gemma4", "BM25 문장 검색 → 근거 답변", "LangGraph 에이전트 6개"]),
        ("확인 · 전달", ["코드가 숫자·근거·표현 검사", "Streamlit · Plotly 사이트", "디스코드 브리핑 → 담당자 결재"]),
    ]
    card_flow = ('<div class="g-kicker">데이터 처리 · 분석 흐름 (매일 10:00 자동, 약 3분)</div><h2>수집 → 정제 → 분석 → AI → 확인</h2><div class="g-flow">'
                 + '<span class="g-arr">→</span>'.join(f'<div class="g-box"><h3>{i}. {h}</h3>{_ul(x)}</div>' for i, (h, x) in enumerate(flow, 1))
                 + '</div><div class="g-note">숫자·판정은 코드, 문서 읽기·요약은 AI, 최종 판단은 사람</div>')

    cimg = _img("console_dark.jpg", "image/jpeg")
    try:
        console = (DASH / ".console_url").read_text(encoding="utf-8").strip() or None
    except OSError:
        console = None      # streamlit.app: 관제실은 이 PC에서만 → 버튼 없음
    S = [
        dict(kind="card", page="", html=card_top, t="결론 먼저", l=["블록체인 기록 × 투자설명서 매일 자동 대조", "AI 결과는 코드가 검증, 판단은 사람"]),
        dict(page="", target="market", zoom=1.0, t="왜 이 두 펀드인가",
             l=[mtxt, "BENJI: 공모 등록 펀드 → 공개 투자설명서와 대조 가능"]),
        dict(kind="card", page="", html=card_flow, t="데이터 처리 · 분석 흐름",
             l=["공개 블록체인 기록 · SEC 공시 · 시장 자료 수집 → pandas 정제 → 코드 분석", "생성형 AI는 문서 읽기 · 요약 · 브리핑, 결과는 코드가 검사"]),
        dict(page="", target="health", t="매일 자동 건강검진",
             l=["배당 연속성 · 장부 대사 · 잔고 비례 · 문서와 다른 점, 4개 항목", f"미통과 {fails}개 항목만 '검토 필요'로 담당자에게"]),
        dict(page="", target="callout..bcal", t="핵심 발견: 코드는 변경, 문서는 그대로",
             l=[f"BENJI 업그레이드({up.date()}) 뒤 토·일 지급 {wk}회 / {len(post)}회 · 문서는 '영업일마다 선언'",
                f"컨트랙트 {len(ups)}회 변경, 문서(2026-08 재공시)는 그대로 → 날짜별 기록으로만 보임"]),
        dict(page="review", target="review1", t="'검토 필요' → 사람이 판단",
             l=["투자설명서 원문 앞뒤 문맥 · 업그레이드 전후 기록 · AI 판정 규칙을 한 화면에", "담당자가 결론(문제 없음 · 추가 확인 · 보고 필요)과 메모 기록"]),
        dict(page="lookup", target="fair", zoom=1.15, t=f"잔고의 {mult:,.0f}배를 받는 지갑",
             l=[f"BUIDL 배당 {len(fr):,}건 중 {len(bad):,}건({len(bad) / len(fr) * 100:.0f}%)이 잔고 비례에서 벗어남",
                "이더리움 밖 보유분(다른 체인·장부)까지 배당받는 것으로 추정 → 담당자 확인 대상"]),
        dict(page="ask", target="answer", t="41만 자 문서, 질문 하나로",
             l=["예: 운용 보수 → 총 0.22%, 면제 후 0.20% (근거 원문 함께)", "로컬 LLM이 원문에서 문장 검색 → 그 문장만으로 답변"]),
        dict(kind="card", page="ask", html=card_prompt, t="LLM에게 주는 규칙, 코드가 하는 확인",
             l=["프롬프트: 근거 문장만 사용, 지어내기 금지", "코드: 근거·숫자·표현 검사 통과 시에만 화면에"]),
        dict(kind="image", page="ask", img=cimg, box=[1.6, 24.5, 64.2, 49.0], t="AI 감사 관제실: 에이전트 6개 분업",
             live=console and [console, "실제 관제실 열기 ↗"],
             l=["총괄 → 문서 분석 → 조사 → 검증 → 감사 → 보고 → 사람 결재", "검증·감사를 통과한 건만 결재란으로"]),
        dict(kind="image", page="ask", img=cimg, box=[1.6, 75.0, 48.0, 25.0], t="AI가 틀려도 막는 구조",
             live=console and [console, "실제 관제실 열기 ↗"],
             l=["뜻이 틀린 조사 문장 → 반려 · 재계산 일치 → 승인 · 근거 없는 가설 → 검증에서 기각", "숫자는 맞아도 뜻이 틀리면 반려 권고 (300건 중 98건 모두 적발)"]),
        dict(kind="card", page="ask", html=card_discord, t="매일 자동 브리핑", live=[DISCORD, "실제 디스코드 열기 ↗"],
             l=["수집 완료 후 AI가 결론 · 고래 흐름 · 할 일 요약 → 디스코드", "확인 필요 시 '검토하러 가기' 링크"]),
        dict(kind="card", page="ask", html=card_end, t="정리",
             l=["약 3일 → 약 3분, 매일 자동 · AI 결과는 코드가 검증, 판단은 사람", "QR로 사이트와 매일 브리핑 바로 사용 가능"]),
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
