# -*- coding: utf-8 -*-
"""홈: 처음 온 사람이 3초 안에 알 수 있게. 차트 하나에 메시지 하나, 제목이 곧 결론."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
import plotly.graph_objects as go

from common import *

D = data()
last = max(D[f]["flows"]["date_et"].max() for f in FUNDS).date()
GRID = "rgba(128,128,128,0.25)"


def growth(f, days=365, amount=10_000_000):
    """최근 days일 동안 amount를 넣어 두고 배당을 토큰으로 계속 받았다면 (배당은 새 토큰으로 지급 → 복리)."""
    dv = D[f]["div"]
    s = dv[dv["date_et"] > dv["date_et"].max() - pd.Timedelta(days=days)].sort_values("date_et")
    val = amount * (1 + s["med_ratio"]).cumprod()
    return s["date_et"], val


st.title("토큰화 펀드 배당, 약속대로 들어오고 있을까?")
st.markdown("블랙록 **BUIDL**과 프랭클린템플턴 **BENJI**는 펀드 지분을 블록체인 토큰으로 발행하고, 배당도 토큰으로 지급합니다. "
            "이 사이트는 **투자설명서에 적힌 배당 조건**과 **블록체인에 남은 실제 지급 기록**을 매일 자동으로 비교합니다.")
st.caption(f"데이터 기준일 {last} (미국 동부) · 매일 자동 갱신 · 출처: 블록체인 기록(Blockscout, Etherscan), 미국 SEC 공시")

st.subheader("오늘의 펀드 건강검진")
st.caption("블록체인 기록으로 매일 자동 점검합니다. 이더리움에 있는 부분만 봅니다 (BENJI는 다른 블록체인에도 발행됨).")
SIG = data_signature()
hc = st.columns(len(FUNDS))
for col, f in zip(hc, FUNDS):
    rows = health(f, SIG)
    n_ok = sum(s == "ok" for s, _, _ in rows)
    with col.container(border=True, height="stretch"):
        h1, h2 = st.columns([2, 1])
        h1.markdown(f"**{f}**")
        h2.badge(f"{n_ok}/{len(rows)} 통과", color="green" if n_ok == len(rows) else "orange")
        for s, title, desc in rows:
            st.markdown(f"{':material/check_circle:' if s == 'ok' else ':material/error:'} **{title}**  \n"
                        f"<span style='font-size:0.85em;opacity:0.75'>{desc}</span>", unsafe_allow_html=True)

with st.container(border=True):
    b1, b2 = st.columns([3, 1], vertical_alignment="center")
    b1.markdown("**이 검진 결과를 매일 디스코드로 받아 보세요.** 매일 수집이 끝나면 AI가 결론 한 줄, 달라진 점, 확인할 것을 요약해 공개 채널에 올립니다.")
    b2.link_button("매일 브리핑 받기", "https://discord.gg/qKUCyV6CJ", icon=":material/notifications:", width="stretch")

st.subheader("직접 해 보기")
c1, c2, c3 = st.columns(3)
with c1.container(border=True, height="stretch"):
    st.page_link("views/calc.py", label="**배당 계산기**", icon=":material/calculate:")
    st.markdown("금액과 기간을 넣으면, 실제 지급 기록대로라면 배당이 얼마 쌓였을지 계산합니다.")
with c2.container(border=True, height="stretch"):
    st.page_link("views/ask.py", label="**투자설명서 AI에게 묻기**", icon=":material/forum:")
    st.markdown("41만 자 투자설명서를 읽지 않아도, 궁금한 것을 물으면 원문 근거와 함께 답합니다.")
with c3.container(border=True, height="stretch"):
    st.page_link("views/lookup.py", label="**지갑·거래 조회**", icon=":material/search:")
    st.markdown("지갑 주소나 거래 번호를 넣으면 받은 배당과 거래 종류를 알려 줍니다.")

st.subheader("한눈에 보는 결과")

# ① 얼마나 주나: 1,000만 원이 1년간 어떻게 불었나
(xb, vb), (xj, vj) = growth("BUIDL"), growth("BENJI")
gb, gj = vb.iloc[-1] - 1e7, vj.iloc[-1] - 1e7
with st.container(border=True):
    st.markdown(f"#### 최근 1년, 1,000만 원을 넣어 뒀다면 배당으로 BUIDL은 약 {gb / 1e4:,.0f}만 원, BENJI는 약 {gj / 1e4:,.0f}만 원이 늘었습니다")
    fig = go.Figure()
    for f, x, v in (("BUIDL", xb, vb), ("BENJI", xj, vj)):
        fig.add_trace(go.Scatter(x=x, y=v / 1e4, mode="lines", name=f, line=dict(color=COLOR[f], width=3),
                                 hovertemplate="%{x|%Y-%m-%d}<br>%{y:,.1f}만 원<extra>" + f + "</extra>"))
        fig.add_annotation(x=x.iloc[-1], y=v.iloc[-1] / 1e4, text=f"{f} {v.iloc[-1] / 1e4:,.0f}만 원", showarrow=False,
                           xanchor="right", yshift=14 if v.iloc[-1] >= max(vb.iloc[-1], vj.iloc[-1]) else -16,
                           font=dict(color=COLOR[f], size=13))
    fig.update_layout(height=320, margin=dict(t=10, b=10, l=10, r=10), showlegend=False,
                      yaxis=dict(title="잔액 (만 원)", gridcolor=GRID, tickformat=",.0f"), xaxis=dict(gridcolor=GRID))
    st.plotly_chart(fig, width="stretch")
    st.caption("배당이 새 토큰으로 들어와 다시 배당을 받는 구조(복리)를 실제 지급 기록 그대로 계산. 세금·환율 제외, 과거 기록이며 미래 수익을 보장하지 않음.")

# ② 문서와 다른 점: BENJI 주말 지급
j = D["BENJI"]["div"]
up = pd.Timestamp(D["upgrades"]["BENJI"][0]) if D["upgrades"]["BENJI"] else j["date_et"].max()
seg = {"업그레이드 전": j[j["date_et"] < up], "업그레이드 후": j[j["date_et"] > up]}
wk_after = int(seg["업그레이드 후"]["weekday_et"].isin(["Saturday", "Sunday"]).sum())
with st.container(border=True):
    st.markdown(f"#### BENJI는 {up.date()}부터 토·일에도 배당을 줍니다. 투자설명서에는 '영업일마다'라고 적혀 있습니다")
    st.badge("검토 필요: 위반인지는 담당자가 판단", color="orange")
    days = list(DAY_KO.values())
    fig = go.Figure()
    for lab, color in (("업그레이드 전", "#9DB4CC"), ("업그레이드 후", COLOR["BENJI"])):
        cnt = seg[lab]["weekday_et"].map(DAY_KO).value_counts().reindex(days, fill_value=0)
        fig.add_trace(go.Bar(x=days, y=cnt.values, name=f"{lab} ({len(seg[lab])}회)", marker_color=color,
                             text=cnt.values, textposition="outside"))
    fig.add_vrect(x0=4.5, x1=6.5, fillcolor="#E0A100", opacity=0.15, line_width=0,
                  annotation_text="문서상 휴장일", annotation_position="bottom", annotation_yshift=-28,
                  annotation_font=dict(color="#E0A100", size=12))
    fig.update_layout(height=340, barmode="group", margin=dict(t=30, b=40, l=10, r=10),
                      legend=dict(orientation="h", y=1.12), yaxis=dict(title="지급 횟수", gridcolor=GRID))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"업그레이드 후 배당 {len(seg['업그레이드 후'])}회 중 {wk_after}회가 토·일. 투자설명서 원문: "
               "'declare income dividends ... each day when it makes its final NAV calculation' (NAV는 영업일에만 계산).")

# ③ 운영 방식 변화: BUIDL 월 1회 → 매일
b = D["BUIDL"]["div"].copy()
b["월"] = b["date_et"].dt.to_period("M").dt.to_timestamp()
mcount = b.groupby("월").size()
with st.container(border=True):
    st.markdown("#### BUIDL은 2025년 1월부터 배당을 한 달에 한 번이 아니라 영업일마다 줍니다")
    fig = go.Figure(go.Bar(x=mcount.index, y=mcount.values, marker_color=[COLOR["BUIDL"] if v > 3 else "#C9A0A0" for v in mcount.values],
                           hovertemplate="%{x|%Y-%m}<br>%{y}회<extra></extra>"))
    fig.update_layout(height=280, margin=dict(t=10, b=10, l=10, r=10), yaxis=dict(title="그달 배당 횟수", gridcolor=GRID))
    st.plotly_chart(fig, width="stretch")
    st.caption("배당 총액이 같아도 지급 주기가 바뀌면 투자자가 받는 시점이 달라집니다. BUIDL은 공식 투자설명서를 구하지 못해 '검토 필요 (문서 미확보)'로 둡니다.")

with st.expander("이 사이트는 어떻게 만들어졌나요?"):
    st.markdown("- 매일 블록체인에서 두 펀드의 토큰 기록을 모으고, 배당·청약·상환을 코드로 구분합니다.\n"
                "- 생성형 AI(이 PC의 로컬 LLM)가 투자설명서에서 배당 조건을 찾고, 근거 문장이 원문에 있는지 코드가 확인합니다.\n"
                "- 문서와 기록이 다른 곳은 '검토 필요'로 표시해 담당자에게 올립니다. 위반 판단은 사람이 합니다.\n"
                "- 검증 과정이 궁금하면 위 메뉴의 **담당자용 → 분석 자세히**를 보세요.")
