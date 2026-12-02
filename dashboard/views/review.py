# -*- coding: utf-8 -*-
"""담당자용: 검토할 항목. 사이트 곳곳의 '검토 필요'를 누르면 여기로 온다.
항목마다 문서 원문(앞뒤 문맥까지)·블록체인 기록·AI 판정을 한 화면에 놓고, 담당자가 결론과 메모를 남긴다."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
import datetime as dt

from common import *

D = data()
SIG = data_signature()
DOCTXT = ROOT / "검증" / "data" / "docs" / "benji_485bpos_2026-08-01.txt"
STORE = DASH / "reviews.json"          # 검토 기록 (이 PC에만 남김, 공개 저장소에는 안 올림)
DECISIONS = ["미검토", "문제 없음 (설명 가능)", "추가 확인 필요", "보고 필요 (문서와 실제가 다름)"]
DEC_COLOR = {"미검토": "gray", "문제 없음 (설명 가능)": "green", "추가 확인 필요": "orange", "보고 필요 (문서와 실제가 다름)": "red"}


def load_reviews():
    try:
        return json.loads(STORE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_review(key, decision, memo):
    r = load_reviews()
    r.setdefault(key, []).append({"at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "decision": decision, "memo": memo.strip()})
    try:
        STORE.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        return True
    except OSError:
        return False


@st.cache_data
def doc_text():
    try:
        return re.sub(r"\s+", " ", DOCTXT.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return ""


def context(quote, width=700):
    t, q = doc_text(), re.sub(r"\s+", " ", quote)
    i = t.find(q)
    if i < 0:
        return None
    a, b = max(0, i - width), min(len(t), i + len(q) + width)
    return ("… " if a else "") + md_safe(t[a:i]) + "**" + md_safe(q) + "**" + md_safe(t[i + len(q):b]) + (" …" if b < len(t) else "")


# ---------------- 검토할 항목 모으기 ----------------
items = []
for r in D["doc"]:
    if "검토" in r["verdict"]:
        items.append({"key": f"{r['fund']}:{r['item']}", "fund": r["fund"], "title": f"{r['fund']} · {r['item']}", "verdict": r["verdict"],
                      "why": r["chain"], "note": r.get("note"), "quote": r.get("doc_quote"), "source": r.get("doc_source"),
                      "verified": r.get("quote_verified"), "kind": "doc"})
for f in FUNDS:
    fr = fairness(f, SIG)
    bad = fr[~fr["fair"]]
    if len(bad) and len(bad) / len(fr) > 0.05:
        items.append({"key": f"{f}:잔고 비례", "fund": f, "title": f"{f} · 잔고와 다른 비율로 받은 배당", "verdict": "검토 필요",
                      "why": f"배당 {len(fr):,}건 중 {len(bad):,}건({len(bad) / len(fr) * 100:.1f}%)이 같은 날 다른 보유자와 ±5% 넘게 다른 비율로 지급됨. "
                             f"지갑 {bad['dst'].nunique()}개, 잔고로 설명 안 되는 금액 ${(bad['amount'] - bad['expected']).clip(lower=0).sum() / 1e6:,.2f}M",
                      "note": f"그중 {bad['recent_move'].mean() * 100:.0f}%는 직전 7일 안에 사고팔거나 옮긴 거래가 있었음 (보유 일수만큼 나눠 계산했을 가능성)",
                      "kind": "fair"})

auto = (D["ai"] or {}).get("table") or []
AI_MATCH = {"배당 선언 시점": "배당 선언일", "휴장일": "배당 선언일"}   # 사람 기준표 항목 → AI 판정 항목
reviews = load_reviews()
last = {k: v[-1] for k, v in reviews.items() if v}

# ---------------- 화면 ----------------
st.title("검토할 항목")
st.markdown("- 사이트 전체의 **검토 필요** 항목 모음\n"
            "- 항목별 **문서 원문(앞뒤 문맥) · 블록체인 기록 · AI 판정**을 한 화면에서 확인\n"
            "- 담당자가 결론·메모 기록, 위반 여부는 사람이 판단")
done = sum(1 for it in items if last.get(it["key"], {}).get("decision", "미검토") != "미검토")
a, b, c = st.columns(3)
a.metric("검토할 항목", f"{len(items)}개")
b.metric("검토 끝", f"{done}개")
c.metric("남은 항목", f"{len(items) - done}개")

for n, it in enumerate(items, 1):
    cur = last.get(it["key"], {}).get("decision", "미검토")
    gmark(f"review{n}-a")
    with st.container(border=True):
        h1, h2 = st.columns([3, 2])
        h1.markdown(f"#### {n}. {it['title']}")
        with h2:
            st.badge(it["verdict"], color="orange" if "미확보" not in it["verdict"] else "gray")
            st.badge(f"담당자: {cur}", color=DEC_COLOR.get(cur, "gray"))
        st.markdown(f"**왜 올라왔나** · {md_safe(it['why'])}")
        if it.get("note"):
            st.caption(it["note"])

        if it["kind"] == "doc":
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**문서에 적힌 것**")
                st.markdown(f"> {md_safe(it['quote'] or '')}")
                mark = "원문에 있는 문장 ✓ (코드가 확인)" if it["verified"] else ("공식 문서 아님" if it["verified"] is None else "원문 불일치 ✗")
                st.caption(f"{it['source']} · {mark}")
                ctx = context(it["quote"] or "") if it["fund"] == "BENJI" else None
                if ctx:
                    with st.expander("원문 앞뒤 문맥 보기 (투자설명서에서 이 문장 주변)"):
                        st.markdown(ctx)
            with c2:
                st.markdown("**블록체인 기록**")
                if it["fund"] == "BENJI":
                    j = D["BENJI"]["div"]
                    up = pd.Timestamp(D["upgrades"]["BENJI"][0])
                    pre, post = j[j["date_et"] < up], j[j["date_et"] > up]
                    wk = lambda x: int(x["weekday_et"].isin(["Saturday", "Sunday"]).sum())
                    m1, m2 = st.columns(2)
                    m1.metric("업그레이드 전 토·일 지급", f"{wk(pre)}회", f"전체 {len(pre)}회 중", delta_color="off")
                    m2.metric("업그레이드 후 토·일 지급", f"{wk(post)}회", f"전체 {len(post)}회 중", delta_color="off")
                    st.caption(f"컨트랙트 업그레이드: {', '.join(D['upgrades']['BENJI'])}")
                else:
                    bd = D[it["fund"]]["div"]
                    m1, m2 = st.columns(2)
                    m1.metric("월 1회 시기 지급", f"{int((bd['era'] == 'monthly').sum())}회")
                    m2.metric("영업일 매일 시기 지급", f"{int((bd['era'] == 'daily').sum())}회")
                st.page_link("views/home.py", label="배당 달력에서 날짜별로 보기", icon=":material/calendar_month:")
            hits = [r for r in auto if it["fund"] == "BENJI" and AI_MATCH.get(it["title"].split(" · ")[1], "~") in r["item"]]
            for r in hits:
                st.markdown(f"**AI 판정** · {r['item']} → **{r['verdict']}**")
                st.caption(f"판정 규칙(코드): {r['rule']}")
        else:
            st.page_link("views/analysis.py", label="'분석 자세히 → 이상 탐지'에서 지갑별로 보기", icon=":material/query_stats:")
            st.page_link("views/lookup.py", label="'지갑·거래 조회'에서 회차별로 보기", icon=":material/search:")

        with st.form(f"f_{n}", border=False):
            st.markdown("**담당자 검토**")
            d1, d2 = st.columns([1, 2])
            dec = d1.radio("결론", DECISIONS, index=DECISIONS.index(cur) if cur in DECISIONS else 0, key=f"d_{n}")
            memo = d2.text_area("메모 (근거·확인한 것·다음 할 일)", key=f"m_{n}", height=110,
                                placeholder="예: 운용사에 주말 배당 선언 근거 문의 필요 / 2026-08-01 문서 p.xx 확인")
            if st.form_submit_button("검토 기록 남기기", icon=":material/save:"):
                ok = save_review(it["key"], dec, memo)
                (st.success if ok else st.warning)("기록 완료" if ok else "이 환경에서는 저장 불가 (발표 PC에서 저장)")
                st.rerun()
        hist = reviews.get(it["key"]) or []
        if hist:
            with st.expander(f"검토 기록 {len(hist)}건"):
                for h in reversed(hist):
                    st.markdown(f"- **{h['at']}** · {h['decision']}" + (f" — {md_safe(h['memo'])}" if h["memo"] else ""))
    gmark(f"review{n}-b")

st.caption("검토 기록: 사이트 운영 PC에만 저장 (공개 저장소 제외) · 접근 권한: 프로젝트용으로 미설정")
