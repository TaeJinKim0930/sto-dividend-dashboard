# -*- coding: utf-8 -*-
"""담당자용: 검증 과정을 자세히 보는 화면 (예전 대시보드 탭들)."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
import plotly.express as px
import plotly.graph_objects as go
import re

from common import *

D = data()
SIG = data_signature()
st.title("분석 자세히")
st.caption("검증 과정과 근거를 확인하는 담당자용 화면입니다. 쉬운 요약은 '홈'에 있습니다.")

tabs = st.tabs(["배당 지급률", "자금 흐름", "문서 대 온체인", "AI 점검 리포트", "이상 탐지", "원천 데이터"])
# 12-01 정리: 맨 위 지표(홈·고래 레이더와 중복)와 '지급 요일' 탭(홈 배당 달력과 같은 내용, 기간이 다른 횟수 비교라 오해 소지)을 뺌

# ---------------- 1. 배당 지급률 ----------------
with tabs[0]:
    guide("배당을 얼마나 주고 있나?", "두 선의 높이는 1년으로 환산한 지급률(월별 중앙값)입니다. 점선(운영 방식이 바뀐 날) 앞뒤를 보세요.")
    st.markdown("배당 1회 금액을 **직전 지급일과의 경과일로 나눠** 하루치로 맞춘 뒤 1년으로 환산하고, **달마다 중앙값**으로 묶었습니다. "
                "월요일에 주말 사흘 치를 몰아 주는 효과와 하루하루의 튐이 사라집니다.")
    fig = go.Figure()
    for f in FUNDS:
        r = D[f]["div"].dropna(subset=["annual_pct"]).copy()
        r["월"] = r["date_et"].dt.to_period("M").dt.to_timestamp()
        m = r.groupby("월")["annual_pct"].median()
        fig.add_trace(go.Scatter(x=m.index, y=m.values, mode="lines+markers", name=f, line=dict(color=COLOR[f], width=3),
                                 marker=dict(size=6), hovertemplate="%{x|%Y-%m}<br>연 %{y:.2f}%<extra>" + f + "</extra>"))
    events = [("2025-01-23", "BUIDL 월 1회 → 매일", COLOR["BUIDL"])] + [(u, "BENJI 업그레이드", COLOR["BENJI"]) for u in D["upgrades"]["BENJI"]]
    for i, (x, label, c) in enumerate(events):
        fig.add_vline(x=x, line_dash="dot", line_color=c)
        fig.add_annotation(x=x, y=1 - 0.08 * i, yref="paper", text=label, showarrow=False, xanchor="left", font=dict(size=11, color=c))
    fig.update_layout(yaxis=dict(title="1년 환산 지급률 (%)", rangemode="tozero"))
    chart_tag("선 차트 Line chart (월별 중앙값)")
    st.plotly_chart(style(fig, 400), width="stretch")
    st.caption("BENJI는 업그레이드 전에는 금요일에 주말분을 미리 주는 방식이라 회차별 값이 크게 오르내립니다. 달 단위로 묶으면 두 펀드를 비교할 수 있습니다.")

# ---------------- 2. 자금 흐름 ----------------
with tabs[1]:
    guide("펀드에 돈이 들어오나, 나가나?", "0보다 위 막대는 유입, 아래 막대는 유출입니다. '상환'만 실제로 돈이 빠져나간 것입니다.")
    f = st.radio("펀드", FUNDS, horizontal=True, key="flow_fund")
    mo = D[f]["monthly"].copy()
    mo["month"] = pd.to_datetime(mo["month"])
    longs = []
    for k, sign in [("subscription", 1), ("swap_in", 1), ("bridge_in", 1),
                    ("redemption", -1), ("swap_out", -1), ("bridge_out", -1)]:
        if k in mo:
            longs.append(pd.DataFrame({"월": mo["month"], "구분": CLASS_KO[k], "금액(백만 달러)": sign * mo[k] / 1e6}))
    lf = pd.concat(longs)
    fig = px.bar(lf, x="월", y="금액(백만 달러)", color="구분", barmode="relative",
                 color_discrete_map={"신규 청약": "#2F5D8A", "클래스 전환 유입": "#E8C35A", "체인 유입": "#C9C9C9",
                                     "상환": "#8B1A1A", "클래스 전환 유출": "#D4A017", "체인 이동": "#9A9A9A"})
    fig.add_trace(go.Scatter(x=mo["month"], y=mo["supply_end"] / 1e6, name="월말 잔고 (오른쪽 축)", yaxis="y2",
                             line=dict(color="#E0A100", width=3), mode="lines+markers", marker=dict(size=5)))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", title="월말 잔고(백만 달러)", showgrid=False),
                      legend=dict(orientation="h", y=-0.2))
    chart_tag("누적 막대 + 선 콤보 Stacked bar + line")
    st.plotly_chart(style(fig, 450), width="stretch")
    tot = D[f]["flows"].groupby("class")["amount"].sum()
    burns = tot.reindex(["redemption", "swap_out", "bridge_out"]).fillna(0)
    if burns.sum() > 0:
        st.info(f"{f} 소각 {burns.sum() / 1e6:,.0f}백만 달러 중 실제 상환은 {burns['redemption'] / burns.sum() * 100:.1f}%입니다. "
                "나머지는 다른 클래스로의 전환과 다른 체인으로의 이동이라, 사유 로그로 분리하지 않으면 상환액이 부풀려집니다.")

# ---------------- 4. 문서 대 온체인 ----------------
with tabs[2]:
    guide("문서에 적힌 조건과 실제 지급이 어디서 다른가?", "왼쪽 문서와 오른쪽 기록을 비교하고, 🟠 '검토 필요' 항목부터 보세요.")
    st.markdown("투자설명서 원문 문장과 온체인 관측을 나란히 놓았습니다. 인용문은 **원문에 실제로 있는지 코드로 검사한 문장만** 넣습니다. "
                "판정은 위반 여부가 아니라 **사람이 검토할 지점**을 표시합니다.")
    badge = {"일치": "🟢", "일치 (해석 필요)": "🟡", "검토 필요": "🟠", "검토 필요 (공식 문서 미확보)": "⚪"}
    for r in D["doc"]:
        with st.container(border=True):
            h1, h2 = st.columns([3, 1])
            h1.markdown(f"**{r['fund']} · {r['item']}**")
            h2.markdown(f"{badge.get(r['verdict'], '⚪')} **{r['verdict']}**")
            c1, c2 = st.columns(2)
            v = r.get("quote_verified")
            mark = "원문 인용 검증됨 ✓" if v else ("검증 대상 아님(비공식 자료)" if v is None else "원문 불일치 ✗")
            c1.markdown(f"**문서**\n\n> {r['doc_quote']}\n\n<small>{r['doc_source']} · {mark}</small>",
                        unsafe_allow_html=True)
            c2.markdown(f"**온체인 관측**\n\n{r['chain']}")
            if r.get("note"):
                st.caption(r["note"])
            if "검토" in r["verdict"]:
                review_link()
    st.caption("위 대조표는 사람이 원문을 확인해 만든 기준표입니다. 생성형 AI가 같은 대조를 자동으로 한 결과는 'AI 점검 리포트' 탭에 있습니다.")

# ---------------- 5. AI 점검 리포트 ----------------
STATUS_KO = {"verified": "원문 확인", "not_stated": "문서에 없음", "rejected_no_evidence": "근거 없음(버림)",
             "rejected_unknown_id": "없는 문장 번호(버림)", "rejected_value_not_in_evidence": "근거에 값 없음(버림)"}
with tabs[3]:
    guide("AI는 문서를 어떻게 읽고 판정했나?", "① 뽑은 조건과 근거 문장 → ② 규칙이 내린 판정 → ③ AI가 쓴 리포트 순서입니다.")
    ai = D["ai"]
    if ai is None:
        st.info("아직 AI 결과가 없습니다. GPU 컴퓨터에서 `python llm/harness.py all --fund BENJI --runs 5`를 실행하세요.")
    else:
        t = ai["terms"]
        st.markdown(f"로컬 LLM(**{t['model']}**)이 BENJI 투자설명서 41만 자에서 조건이 적힌 문장을 **번호로 가리키고**, "
                    "판정은 **파이썬 규칙**이 내립니다. LLM 출력은 근거 검사·다수결·숫자 검사를 통과해야 채택합니다.")
        # AI 결과가 지금 데이터로 만든 것인지: 리포트의 BENJI 배당 기록 끝 날짜와 지금 데이터의 BENJI 마지막 배당일을 비교
        # (거래 기준일과 비교하면 배당이 하루 늦게 찍히는 날마다 오래된 결과로 잘못 표시된다 — 2026-11-16 수정)
        period = re.search(r"배당 기록 기간: \S+ ~ (\S+)", ai["report"])
        benji_last_div = D["BENJI"]["div"]["date_et"].max().date()
        if period and str(period.group(1)) != str(benji_last_div):
            st.caption(f"AI 점검은 BENJI 배당 기록 {period.group(1)}까지로 실행한 결과입니다 "
                       f"(지금 데이터의 마지막 배당일은 {benji_last_div}). 다음 GPU 실행 때 최신 데이터로 갱신됩니다.")
        vals = [v for v in t["terms"].values()]
        a, b, c, d = st.columns(4)
        a.metric("모델", t["model"])
        b.metric(f"추출 {t['runs']}회 소요", f"{t['seconds']}초")
        c.metric("근거 검사 통과", t["verified_rate"])
        d.metric("평균 일치율", f"{sum(v['agreement'] for v in vals) / len(vals):.3f}")

        st.markdown("##### ① 투자설명서에서 뽑은 조건")
        rows = [{"항목": FIELD_KO.get(k, k), "값": v["value"] if v["value"] is not None else "(추출 안 됨)",
                 "근거 문장": ", ".join(f"S{i}" for i in v["evidence_ids"]) or "-", "일치율": v["agreement"],
                 "검사 결과": ", ".join(f"{STATUS_KO.get(s, s)} {n}회" for s, n in v["statuses"].items())} for k, v in t["terms"].items()]
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        with st.expander("근거 문장 원문 보기"):
            for k, v in t["terms"].items():
                if v["value"] is not None:
                    st.markdown(f"**{FIELD_KO.get(k, k)}** — " + " ".join(f"`S{i}`" for i in v["evidence_ids"]))
                    for sent in v.get("evidence_sents", []):
                        st.markdown(f"> {md_safe(sent)}")

        st.markdown("##### ② 규칙 기반 자동 판정")
        badge = {"일치": "🟢", "검토 필요": "🟠", "확인 불가": "⚪"}
        for r in ai["table"]:
            with st.container(border=True):
                h1, h2 = st.columns([3, 1])
                h1.markdown(f"**{r['item']}**")
                h2.markdown(f"{badge.get(r['verdict'], '⚫')} **{r['verdict']}**")
                st.markdown(f"온체인: {r['chain']}  \n규칙: {r['rule']}")
                if "검토" in r["verdict"]:
                    review_link()
                if r.get("doc_facts"):
                    ko = {"declaration_tied_to_nav": "배당은 NAV 계산일에 선언", "nav_only_on_open_days": "NAV는 개장일에만 계산",
                          "closed_on_weekends": "주말 휴장"}
                    st.caption("문서에서 찾은 사실: " + " · ".join(f"{ko[k]} {'✓' if v else '✗'}" for k, v in r["doc_facts"].items()))

        st.markdown("##### ③ AI 점검 리포트")
        rep = ai["report"]
        if "단정·당위 표현: ['" in rep.splitlines()[0]:
            st.warning("LLM 문장에 단정·당위 표현이 있어 하네스가 표시했습니다 (리포트 머리글 참고). 판정 자체는 규칙이 내린 것이라 바뀌지 않습니다.")
        body = []
        for line in rep.splitlines():
            if line.startswith("<!--") or line.startswith("# "):
                continue
            body.append("#### " + line[3:] if line.startswith("## ") else "##### " + line[4:] if line.startswith("### ") else line)
        with st.container(border=True):
            st.markdown(md_safe("\n".join(body)))
        st.download_button("리포트 내려받기 (Markdown)", rep.encode("utf-8"), "benji_report.md", "text/markdown")

        if ai["comp"]:
            st.markdown("##### ④ 모델 비교 (같은 하네스·같은 문서, 5회 반복)")
            st.dataframe(pd.DataFrame(ai["comp"]), width="stretch", hide_index=True)
            st.caption("RTX 5070 Ti (VRAM 16GB) 실측. 32B는 VRAM을 넘어 일부가 CPU에서 돌아 느립니다.")

# ---------------- 6. 이상 탐지 ----------------
with tabs[4]:
    guide("받은 지갑의 잔고로 설명되지 않는 배당이 있나?", "펀드를 고르고, 비례에서 벗어난 배당이 몰린 지갑부터 보세요. 원인은 아직 확인되지 않았습니다.")
    review_link()
    f = st.radio("펀드", FUNDS, horizontal=True, key="anom_fund")
    fr = fairness(f, SIG)
    bad = fr[~fr["fair"]]
    a, b, c, d = st.columns(4)
    a.metric("비례에서 벗어난 배당", f"{len(bad):,}건", f"전체 {len(fr):,}건의 {len(bad) / len(fr) * 100:.1f}%", delta_color="off")
    b.metric("잔고로 설명 안 되는 금액", f"${(bad['amount'] - bad['expected']).clip(lower=0).sum() / 1e6:,.2f}M",
             help="받은 금액 − (직전 잔고 × 그날 비율), 더 받은 쪽만 합계")
    c.metric("해당 지갑", f"{bad['dst'].nunique()}개")
    d.metric("직전 7일 거래가 있던 건", f"{bad['recent_move'].mean() * 100:.0f}%" if len(bad) else "-",
             help="사고팔거나 옮긴 직후라 보유 일수만큼 나눠 계산했을 가능성")
    st.markdown("기준: 배당마다 **받은 지갑의 직전 잔고 × 그날 다른 보유자들이 받은 비율**과 실제 받은 금액을 비교해 **±5% 밖**이면 벗어난 것으로 봅니다. "
                "홈 '건강검진'과 '지갑·거래 조회'도 같은 기준입니다.")
    if len(bad):
        g = (bad.assign(초과=(bad["amount"] - bad["expected"]).clip(lower=0))
             .groupby("dst").agg(건수=("amount", "size"), 받은_금액=("amount", "sum"), 잔고로_계산한_금액=("expected", "sum"), 초과=("초과", "sum"),
                                 배수=("dev", lambda s: s.median() + 1), 직전거래=("recent_move", "mean"))
             .sort_values("초과", ascending=False).head(10))
        g.index = [short(x) for x in g.index]
        fig = go.Figure(go.Bar(x=g["초과"][::-1] / 1e6, y=g.index[::-1], orientation="h", marker_color="#C0392B",
                               text=[f"${v / 1e6:,.2f}M · {n}건" for v, n in zip(g["초과"][::-1], g["건수"][::-1])], textposition="outside",
                               hovertemplate="%{y}<br>잔고로 설명 안 되는 금액 $%{x:,.2f}M<extra></extra>"))
        fig.update_traces(cliponaxis=False)
        fig.update_layout(xaxis=dict(title="잔고로 설명 안 되는 금액 (백만 달러)", range=[0, g["초과"].max() / 1e6 * 1.35]), yaxis=dict(title=None))
        chart_tag("가로 막대 Horizontal bar chart")
        st.plotly_chart(style(fig, 380), width="stretch")
        st.dataframe(pd.DataFrame({"지갑": g.index, "벗어난 배당": g["건수"].values, "받은 금액($)": g["받은_금액"].round(0).values,
                                   "잔고로 계산한 금액($)": g["잔고로_계산한_금액"].round(0).values,
                                   "받은 ÷ 계산 (중앙값)": [f"{x:,.1f}배" for x in g["배수"]],
                                   "직전 7일 거래": [f"{x * 100:.0f}%" for x in g["직전거래"]]}), hide_index=True, width="stretch")
        st.caption("지갑 주소는 '써 보기 → 지갑·거래 조회'에 넣으면 회차별로 볼 수 있습니다. 몇 백 배씩 많이 받는 지갑은 이더리움 잔고 밖의 보유분(다른 체인·장부)까지 배당받는 것으로 보입니다.")
    old = int(D[f]["flows"].query("`class` == 'dividend'")["basis_mismatch"].sum())
    st.caption(f"참고: 전처리 단계의 더 느슨한 기준('지급률 × 직전 지급 이후 최고 잔고 × 3' 초과)으로는 {old:,}건입니다.")

# ---------------- 7. 원천 데이터 ----------------
with tabs[5]:
    guide("숫자를 직접 확인하고 싶다면?", "펀드, 구분, 기간을 고르면 해당 거래만 나옵니다. CSV와 Excel로 받을 수 있습니다.")
    f = st.radio("펀드", FUNDS, horizontal=True, key="raw_fund")
    fl = D[f]["flows"]
    classes = st.multiselect("구분", list(CLASS_KO.values()), default=["배당", "신규 청약", "상환"])
    rev = {v: k for k, v in CLASS_KO.items()}
    dmin, dmax = fl["date_et"].min().date(), fl["date_et"].max().date()
    rng = st.slider("기간 (미국 동부 기준)", min_value=dmin, max_value=dmax, value=(dmin, dmax))
    sel = fl[fl["class"].isin([rev[c] for c in classes])
             & (fl["date_et"].dt.date >= rng[0]) & (fl["date_et"].dt.date <= rng[1])].copy()
    sel["구분"] = sel["class"].map(CLASS_KO)
    view = sel[["ts_kst", "date_et", "구분", "fn", "src", "dst", "amount", "tx_hash"]]
    st.write(f"{len(view):,}건")
    st.dataframe(view, width="stretch", height=380)
    xbytes = excel_bytes(f, tuple(classes), rng[0], rng[1], SIG)
    d1, d2 = st.columns(2)
    d1.download_button("CSV 내려받기", view.to_csv(index=False).encode("utf-8-sig"), f"{f}_flows.csv", "text/csv")
    d2.download_button("Excel 내려받기 (거래 + 월별)", xbytes, f"{f}_flows.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

