# -*- coding: utf-8 -*-
"""홈: 처음 온 사람이 3초 안에 알 수 있게. 차트 하나에 메시지 하나, 제목이 곧 결론."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
import re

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



import whale_ai
HOME_NOTES = (whale_ai.load().get("_home") or {}).get("charts") or {}


def note(key):
    n = HOME_NOTES.get(key)
    if n and n.get("text"):
        st.info(f"**AI 해설** · {md_safe(n['text'])}", icon=":material/smart_toy:")


st.title("토큰화 펀드 배당, 약속대로 들어오고 있을까?")
st.markdown("블랙록 **BUIDL**과 프랭클린템플턴 **BENJI**는 펀드 지분을 블록체인 토큰으로 발행하고, 배당도 토큰으로 지급합니다. "
            "이 사이트는 **투자설명서에 적힌 배당 조건**과 **블록체인에 남은 실제 지급 기록**을 매일 자동으로 비교합니다.")
st.caption(f"데이터 기준일 {last} (미국 동부) · 매일 자동 갱신 · 출처: 블록체인 기록(Blockscout, Etherscan), 미국 SEC 공시")

# ---------------- 시장 지도: 토큰화 국채·MMF 중 어디쯤인가 ----------------
import market


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def market_rows():
    snap, src = market.load(live=True)
    return snap, src, market.change7d()


snap, msrc, c7 = market_rows()
mk = pd.DataFrame(snap["rows"])
if len(mk):
    mk = mk[mk["mcap"] > 0].sort_values("mcap", ascending=False).reset_index(drop=True)
    use7 = len(c7) >= 3
    mk["변화"] = [c7.get(n) if use7 else c for n, c in zip(mk["name"], mk["chg24h"])]
    mk["변화"] = mk["변화"].fillna(0.0)
    rank = {n: i + 1 for i, n in enumerate(mk["name"])}
    total = mk["mcap"].sum()
    b_rank, b_cap = rank.get("BUIDL"), mk.loc[mk["name"] == "BUIDL", "mcap"].sum()
    st.subheader("토큰화 국채·MMF 시장 지도")
    trad = mk[mk["issuer"].isin(market.TRADITIONAL)]
    top_trad = len(trad) and trad.iloc[0]["name"] == "BUIDL"
    head = (f"BUIDL은 이 시장에서 {b_rank}위 (${b_cap / 1e9:,.2f}B, 전체의 {b_cap / total * 100:.0f}%)"
            + (", 전통 자산운용사 펀드 중에서는 가장 큽니다" if top_trad else "") if b_rank else "토큰화 국채·MMF 시장")
    st.markdown(f"#### {head}")
    note("market")
    lab = [("★ " if n in market.OURS else "") + n for n in mk["name"]]
    fig = go.Figure(go.Treemap(
        labels=lab, parents=[""] * len(mk), values=mk["mcap"],
        customdata=list(zip(mk["issuer"], mk["kind"], mk["변화"], [f"${v / 1e9:,.2f}B" if v >= 1e9 else f"${v / 1e6:,.0f}M" for v in mk["mcap"]])),
        texttemplate="<b>%{label}</b><br>%{customdata[0]}<br>%{customdata[3]}<br>%{customdata[2]:+.2f}%",
        hovertemplate="<b>%{label}</b> · %{customdata[0]}<br>%{customdata[1]}<br>규모 $%{value:,.0f}<br>"
                      + ("7일" if use7 else "24시간") + " 규모 변화 %{customdata[2]:+.2f}%<extra></extra>",
        marker=dict(colors=mk["변화"].clip(-2, 2), colorscale=[[0, "#C0392B"], [0.5, "#3A3F47"], [1, "#2E9E5B"]], cmid=0, cmin=-2, cmax=2,
                    line=dict(width=[5 if n in market.OURS else 1.5 for n in mk["name"]],
                              color=["#E0A100" if n in market.OURS else "rgba(0,0,0,0.6)" for n in mk["name"]]),
                    cornerradius=6, showscale=False),
        textfont=dict(size=15, color="white"), tiling=dict(pad=2), sort=True))
    chart_tag("트리맵 Treemap (시장 지도)")
    st.plotly_chart(style(fig, 420), width="stretch")
    when = (snap.get("fetched") or "")[:16].replace("T", " ")
    st.caption(f"상자 크기 = 발행 규모(시가총액), 색 = {'7일' if use7 else '24시간'} 규모 변화 (늘면 초록, 줄면 빨강), 노란 테두리 ★ = 이 사이트가 검증하는 펀드. "
               f"출처: CoinGecko 공개 API ({msrc}, {when} UTC). 규모는 모든 블록체인 합계라, 이 사이트가 검증하는 이더리움 부분(BUIDL ${D['BUIDL']['bal'].sum() / 1e6:,.0f}M)보다 큽니다. "
               "BENJI는 CoinGecko에 규모 자료가 없어 빠져 있습니다.")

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
        if n_ok < len(rows):
            review_link(f"{len(rows) - n_ok}개 항목 검토하러 가기")

with st.container(border=True):
    b1, b2 = st.columns([3, 1], vertical_alignment="center")
    b1.markdown("**이 검진 결과를 매일 디스코드로 받아 보세요.** 매일 수집이 끝나면 AI가 결론 한 줄, 달라진 점, 확인할 것을 요약해 공개 채널에 올립니다.")
    b2.link_button("매일 브리핑 받기", "https://discord.gg/qKUCyV6CJ", icon=":material/notifications:", width="stretch")

st.subheader("직접 해 보기")
with st.container(border=True):
    w1, w2 = st.columns([3, 1], vertical_alignment="center")
    w1.page_link("views/whale.py", label="**AI 고래 레이더**", icon=":material/radar:")
    w1.markdown("누가 펀드를 쥐고 있고 큰돈이 언제 들어오고 나갔는지, 큰손 순위 애니메이션·돈의 흐름도·큰 거래 지도로 보고 "
                "**AI가 최근 30일 흐름을 요약**합니다 (숫자는 코드가 다시 확인).")
    w2.page_link("views/whale.py", label="레이더 열기", icon=":material/arrow_forward:")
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
    note("growth")
    st.markdown(f"#### 최근 1년, 1,000만 원을 넣어 뒀다면 배당으로 BUIDL은 약 {gb / 1e4:,.0f}만 원, BENJI는 약 {gj / 1e4:,.0f}만 원이 늘었습니다")
    fig = go.Figure()
    for f, x, v in (("BUIDL", xb, vb), ("BENJI", xj, vj)):
        rgb = tuple(int(COLOR[f][i:i + 2], 16) for i in (1, 3, 5))
        fig.add_trace(go.Scatter(x=x, y=v / 1e4, mode="lines", name=f, line=dict(color=COLOR[f], width=3),
                                 fill="tozeroy", fillcolor=f"rgba({rgb[0]},{rgb[1]},{rgb[2]},0.12)",
                                 hovertemplate="%{x|%Y-%m-%d}<br>%{y:,.1f}만 원<extra>" + f + "</extra>"))
        fig.add_annotation(x=x.iloc[-1], y=v.iloc[-1] / 1e4, text=f"{f} {v.iloc[-1] / 1e4:,.0f}만 원", showarrow=False,
                           xanchor="right", yshift=14 if v.iloc[-1] >= max(vb.iloc[-1], vj.iloc[-1]) else -16,
                           font=dict(color=COLOR[f], size=13))
    fig.update_layout(height=320, margin=dict(t=10, b=10, l=10, r=10), showlegend=False,
                      yaxis=dict(title="잔액 (만 원)", gridcolor=GRID, tickformat=",.0f",
                                 range=[1000 - 2, max(vb.max(), vj.max()) / 1e4 * 1.004]), xaxis=dict(gridcolor=GRID))
    style(fig)
    chart_tag("영역 선 차트 Area line")
    st.plotly_chart(fig, width="stretch")
    st.caption("배당이 새 토큰으로 들어와 다시 배당을 받는 구조(복리)를 실제 지급 기록 그대로 계산. 세금·환율 제외, 과거 기록이며 미래 수익을 보장하지 않음.")

# ②·③ 배당 달력: 칸 하나 = 하루. 배당이 들어온 날만 색칠 (GitHub 잔디처럼)
DAYS = list(DAY_KO.values())


def calendar(f, start, color, marks):
    dv = D[f]["div"]
    paid = dv[dv["date_et"] >= start].groupby(dv["date_et"].dt.normalize()).size()
    days = pd.date_range(pd.Timestamp(start).normalize(), dv["date_et"].max().normalize(), freq="D")
    week0 = days[0] - pd.Timedelta(days=days[0].weekday())
    weeks = ((days - week0).days // 7)
    z = [[None] * (weeks.max() + 1) for _ in range(7)]
    txt = [[""] * (weeks.max() + 1) for _ in range(7)]
    for d, wk in zip(days, weeks):
        n = int(paid.get(d, 0))
        z[d.weekday()][wk] = 1 if n else 0
        txt[d.weekday()][wk] = f"{d.date()} ({DAYS[d.weekday()]})<br>" + ("배당 지급" if n else "지급 없음")
    xs = [week0 + pd.Timedelta(weeks=i) for i in range(weeks.max() + 1)]
    fig = go.Figure(go.Heatmap(z=z, x=xs, y=DAYS, text=txt, hoverinfo="text", xgap=2, ygap=2, showscale=False,
                               colorscale=[[0, "rgba(128,128,128,0.18)"], [1, color]], zmin=0, zmax=1))
    fig.add_hrect(y0=4.5, y1=6.5, line_width=1.5, line_color="#E0A100", fillcolor="rgba(0,0,0,0)")
    for x, label in marks:
        fig.add_vline(x=pd.Timestamp(x) - pd.Timedelta(days=pd.Timestamp(x).weekday()), line_dash="dot", line_color="#E0A100")
        fig.add_annotation(x=pd.Timestamp(x), y=-0.9, text=label, showarrow=False, font=dict(color="#E0A100", size=12), xanchor="left")
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(showgrid=False, dtick="M2", tickformat="%Y-%m")
    return style(fig, 260)


j = D["BENJI"]["div"]
up = pd.Timestamp(D["upgrades"]["BENJI"][0]) if D["upgrades"]["BENJI"] else j["date_et"].max()
post = j[j["date_et"] > up]
wk_after = int(post["weekday_et"].isin(["Saturday", "Sunday"]).sum())
with st.container(border=True):
    st.markdown(f"#### BENJI는 {up.date()}부터 토·일에도 배당을 줍니다. 투자설명서에는 '영업일마다'라고 적혀 있습니다")
    st.badge("검토 필요: 위반인지는 담당자가 판단", color="orange")
    review_link()
    _doc = next((r for r in D["doc"] if r["fund"] == "BENJI" and r["item"] == "배당 선언 시점"), None)
    _ddate = re.search(r"\d{4}-\d{2}-\d{2}", _doc["doc_source"]).group(0) if _doc else None
    _ups = " · ".join(D["upgrades"]["BENJI"])
    st.markdown(f"> :material/sync_problem: **코드는 바뀌었는데 문서 문구는 그대로입니다.** BENJI 컨트랙트는 {_ups}에 업그레이드됐지만, "
                + (f"그 뒤 {_ddate}에 다시 공시한 투자설명서에도 " if _ddate else "투자설명서에는 여전히 ")
                + "배당은 'NAV를 계산하는 날(영업일)마다 선언'이라고 적혀 있습니다. 문서만 읽어서는 주말 지급을 알 수 없고, "
                  "**블록체인 기록을 날짜별로 펼쳐 놓은 이 달력에서만 보입니다.**")
    note("benji_cal")
    chart_tag("캘린더 히트맵 Calendar heatmap")
    st.plotly_chart(calendar("BENJI", j["date_et"].min(), COLOR["BENJI"], [(u, f"컨트랙트 업그레이드 {u[5:]}") for u in D["upgrades"]["BENJI"]] or [(up, "컨트랙트 업그레이드")]), width="stretch")
    st.caption(f"칸 하나 = 하루, 색칠된 칸 = 배당이 들어온 날, 노란 테두리 = 토·일(문서상 휴장일). 업그레이드 뒤 배당 {len(post)}회 중 {wk_after}회가 토·일. "
               "투자설명서 원문: 'declare income dividends ... each day when it makes its final NAV calculation' (NAV는 영업일에만 계산).")

with st.container(border=True):
    st.markdown("#### BUIDL은 2025년 1월부터 배당을 한 달에 한 번이 아니라 영업일마다 줍니다")
    note("buidl_cal")
    b0 = D["BUIDL"]["div"]["date_et"].min()
    chart_tag("캘린더 히트맵 Calendar heatmap")
    st.plotly_chart(calendar("BUIDL", b0, COLOR["BUIDL"], [("2025-01-23", "월 1회 → 매일")]), width="stretch")
    st.caption("2025년 1월 전에는 한 달에 한 칸, 그 뒤로는 평일 칸이 촘촘히 채워집니다. 토·일분은 월요일에 몰아서 지급합니다. "
               "이 변화는 컨트랙트 업그레이드 없이 운영 방식만 바뀐 것이라, 블록체인 기록을 날짜별로 펼쳐 봐야 보입니다.")

with st.expander("이 사이트는 어떻게 만들어졌나요?"):
    st.markdown("- 매일 블록체인에서 두 펀드의 토큰 기록을 모으고, 배당·청약·상환을 코드로 구분합니다.\n"
                "- 생성형 AI(이 PC의 로컬 LLM)가 투자설명서에서 배당 조건을 찾고, 근거 문장이 원문에 있는지 코드가 확인합니다.\n"
                "- 문서와 기록이 다른 곳은 '검토 필요'로 표시해 담당자에게 올립니다. 위반 판단은 사람이 합니다.\n"
                "- 검증 과정이 궁금하면 위 메뉴의 **담당자용 → 분석 자세히**를 보세요.")
