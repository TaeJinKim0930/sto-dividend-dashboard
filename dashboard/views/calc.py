# -*- coding: utf-8 -*-
"""배당 계산기: 금액·기간을 넣으면 실제 블록체인 지급 기록대로 배당이 얼마 쌓였을지."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
import datetime as dt

import plotly.graph_objects as go

from common import *

D = data()
GRID = "rgba(128,128,128,0.25)"

st.title("배당 계산기")
st.markdown("이 펀드에 돈을 넣어 뒀다면 배당이 얼마나 쌓였을까요? **블록체인에 남은 실제 지급 기록**으로 계산합니다.")

c1, c2 = st.columns([1, 2])
with c1:
    f = st.radio("펀드", FUNDS, horizontal=True,
                 captions=["블랙록 · 달러 현금성 펀드", "프랭클린템플턴 · 미국 국채 머니마켓펀드"])
    amount = st.number_input("넣은 금액 (원)", min_value=10_000, max_value=10_000_000_000, value=10_000_000, step=1_000_000,
                             format="%d")
    dv = D[f]["div"].sort_values("date_et")
    lo, hi = dv["date_et"].min().date(), dv["date_et"].max().date()
    start = st.date_input("넣은 날", value=max(lo, hi - dt.timedelta(days=365)), min_value=lo, max_value=hi)
    end = st.date_input("뺀 날", value=hi, min_value=lo, max_value=hi)
    bank = st.number_input("비교할 예금 금리 (연 %, 직접 입력)", min_value=0.0, max_value=20.0, value=3.0, step=0.1)

if end <= start:
    st.warning("'뺀 날'이 '넣은 날'보다 뒤여야 합니다.")
    st.stop()

s = dv[(dv["date_et"].dt.date > start) & (dv["date_et"].dt.date <= end)]
days = (end - start).days
val = amount * (1 + s["med_ratio"]).cumprod()
final = float(val.iloc[-1]) if len(val) else float(amount)
gain = final - amount
annual = ((final / amount) ** (365 / days) - 1) * 100 if days else 0
bank_gain = amount * bank / 100 * days / 365
wk = int(s["weekday_et"].isin(["Saturday", "Sunday"]).sum())

with c2:
    a, b, c = st.columns(3)
    a.metric("받은 배당", f"{gain:,.0f}원")
    b.metric("연 수익률로 환산", f"{annual:.2f}%")
    c.metric(f"예금 {bank:.1f}%였다면", f"{bank_gain:,.0f}원", f"{gain - bank_gain:+,.0f}원 (펀드 − 예금)", delta_color="off")
    st.markdown(f"**{start} ~ {end} ({days}일)** 동안 배당이 **{len(s)}번** 들어왔고, 그중 **{wk}번은 토·일**이었습니다.")
    fig = go.Figure()
    xs = [pd.Timestamp(start)] + list(s["date_et"])
    fig.add_trace(go.Scatter(x=xs, y=[amount] + list(val), mode="lines", line_shape="hv", name=f"{f} (배당 재투자)",
                             line=dict(color=COLOR[f], width=3), hovertemplate="%{x|%Y-%m-%d}<br>%{y:,.0f}원<extra></extra>"))
    fig.add_trace(go.Scatter(x=[pd.Timestamp(start), pd.Timestamp(end)], y=[amount, amount + bank_gain], mode="lines",
                             name=f"예금 {bank:.1f}% (단리)", line=dict(color="#888", width=2, dash="dash")))
    fig.update_layout(height=330, margin=dict(t=10, b=10, l=10, r=10), legend=dict(orientation="h", y=1.1),
                      yaxis=dict(title="잔액 (원)", tickformat=",.0f", gridcolor=GRID), xaxis=dict(gridcolor=GRID))
    chart_tag("계단형 선 차트 Step line + 비교선")
    st.plotly_chart(fig, width="stretch")

with st.expander("어떻게 계산했나요?"):
    st.markdown(f"- 배당이 지급될 때마다 '그 회차 배당 ÷ 받은 지갑 잔고' 비율(지갑들의 중앙값)을 블록체인 기록에서 구해, 넣은 금액에 차례로 곱했습니다.\n"
                "- 배당은 현금이 아니라 **새 토큰**으로 들어오므로, 받은 배당이 다시 배당을 받습니다(복리).\n"
                "- 토큰 1개는 약 1달러로 유지되는 펀드라 원화로 넣었다고 가정해도 비율은 같습니다. **환율 변동·세금·수수료는 빼고** 계산했습니다.\n"
                "- 과거 기록을 그대로 계산한 것이며 **미래 수익을 보장하지 않습니다.** 예금 금리는 비교용으로 직접 넣는 값입니다.")
    st.dataframe(s[["date_et", "weekday_et", "med_ratio", "annual_pct"]].rename(columns={
        "date_et": "지급일", "weekday_et": "요일", "med_ratio": "회차 배당 비율", "annual_pct": "연 환산(%)"})
        .assign(요일=lambda x: x["요일"].map(DAY_KO), 지급일=lambda x: x["지급일"].dt.date)
        .sort_values("지급일", ascending=False), hide_index=True, width="stretch", height=240)
