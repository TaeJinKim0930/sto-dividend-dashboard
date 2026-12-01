# -*- coding: utf-8 -*-
"""지갑·거래 조회: 주소나 거래 번호를 넣으면 받은 배당·거래 종류를 쉬운 말로."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
import plotly.graph_objects as go

from common import *

D = data()
GRID = "rgba(128,128,128,0.25)"
SCAN = "https://etherscan.io"
def money(x):
    """칸에 다 보이게: 백만 달러 이상은 $1.17M 식으로."""
    return f"${x / 1e6:,.2f}M" if abs(x) >= 1e6 else f"${x:,.2f}"


EXPLAIN = {"subscription": "펀드에 새로 돈을 넣어 토큰을 받음", "dividend": "배당으로 새 토큰을 받음",
           "redemption": "토큰을 돌려주고 돈을 찾아감", "swap_in": "다른 클래스 토큰에서 바꿔 들어옴",
           "swap_out": "다른 클래스 토큰으로 바꿔 나감", "bridge_in": "다른 블록체인에서 넘어옴",
           "bridge_out": "다른 블록체인으로 넘어감", "transfer": "지갑끼리 토큰을 주고받음"}

st.title("지갑·거래 조회")
st.markdown("두 펀드(BUIDL, BENJI)의 블록체인 기록에서 **지갑 주소**나 **거래 번호**를 찾아 쉬운 말로 보여 줍니다. "
            "블록체인 기록은 누구나 볼 수 있는 공개 정보입니다.")


@st.cache_data
def examples(sig):
    D = data()
    out = {}
    for f in FUNDS:
        w = D[f]["wallets"].sort_values("dividends", ascending=False)
        w = w[~w["special"]]
        out[f"{f}: 배당을 가장 많이 받은 지갑"] = w["wallet"].iloc[0]
        fl = D[f]["flows"]
        out[f"{f}: 가장 최근 배당 거래"] = fl[fl["class"] == "dividend"].sort_values("ts_utc")["tx_hash"].iloc[-1]
    fr = fairness("BUIDL", sig)
    bad = fr[~fr["fair"]].groupby("dst").size().sort_values(ascending=False)
    if len(bad):
        out["BUIDL: 잔고와 어긋나게 배당 받은 지갑"] = bad.index[0]
    fl = D["BUIDL"]["flows"]
    out["BUIDL: 가장 최근 상환 거래"] = fl[fl["class"] == "redemption"].sort_values("ts_utc")["tx_hash"].iloc[-1]
    return out


EX = examples(data_signature())
c1, c2 = st.columns([2, 1])
pick = c2.selectbox("예시로 해 보기", ["직접 입력"] + list(EX))
typed = c1.text_input("지갑 주소(0x… 42자) 또는 거래 번호(0x… 66자)", value="" if pick == "직접 입력" else EX[pick],
                      placeholder="0x로 시작하는 주소를 붙여넣으세요")
q = typed.strip().lower()
if not q:
    st.caption("예시를 고르거나 주소를 붙여넣으세요. 이더스캔(etherscan.io)에서 본 주소도 됩니다.")
    st.stop()
if not q.startswith("0x") or len(q) not in (42, 66):
    st.warning("주소는 0x로 시작하는 42자, 거래 번호는 66자입니다. 앞뒤 공백 없이 붙여넣었는지 확인해 주세요.")
    st.stop()

if len(q) == 66:  # ---------------- 거래 ----------------
    hits = [(f, D[f]["flows"][D[f]["flows"]["tx_hash"].str.lower() == q]) for f in FUNDS]
    hits = [(f, h) for f, h in hits if len(h)]
    if not hits:
        st.info("두 펀드의 기록에 없는 거래입니다. 다른 토큰의 거래이거나 아직 수집 전(매일 10시 갱신)일 수 있습니다.")
        st.link_button("이더스캔에서 보기", f"{SCAN}/tx/{q}")
        st.stop()
    for f, h in hits:
        kinds = h["class"].value_counts()
        main = kinds.index[0]
        with st.container(border=True):
            st.markdown(f"#### {f} · {CLASS_KO[main]} 거래")
            st.markdown(f"**{EXPLAIN[main]}**" + (f" (이 거래 안에 {len(h)}건, 지갑 {h['dst'].nunique()}곳)" if len(h) > 1 else ""))
            a, b, c = st.columns(3)
            a.metric("금액 합계", money(h['amount'].sum()))
            b.metric("시각 (한국)", str(h["ts_kst"].iloc[0])[:16])
            c.metric("요일 (미국 동부)", DAY_KO[pd.Timestamp(h["date_et"].iloc[0]).day_name()])
            v = h[["class", "src", "dst", "amount"]].copy()
            v["class"] = v["class"].map(CLASS_KO)
            st.dataframe(v.rename(columns={"class": "구분", "src": "보낸 곳", "dst": "받은 곳", "amount": "금액($)"}),
                         hide_index=True, width="stretch", height=min(35 * (len(v) + 1) + 4, 300))
            st.caption("보낸 곳이 0x000…000이면 새로 발행된 토큰, 받은 곳이 0x000…000이면 없어진(소각된) 토큰입니다.")
            st.link_button("이더스캔에서 원본 보기", f"{SCAN}/tx/{q}")
    st.stop()

# ---------------- 지갑 ----------------
found = False
for f in FUNDS:
    fl = D[f]["flows"]
    mine = fl[(fl["src"].str.lower() == q) | (fl["dst"].str.lower() == q)].sort_values("ts_utc").copy()
    if mine.empty:
        continue
    found = True
    mine["변화"] = mine["amount"].where(mine["dst"].str.lower() == q, -mine["amount"])
    mine["잔고"] = mine["변화"].cumsum()
    div = mine[(mine["class"] == "dividend") & (mine["dst"].str.lower() == q)]
    with st.container(border=True):
        st.markdown(f"#### {f} 지갑")
        a, b, c, d = st.columns(4)
        a.metric("지금 잔고", money(max(mine['잔고'].iloc[-1], 0)))
        b.metric("받은 배당", money(div['amount'].sum()))
        c.metric("배당 받은 횟수", f"{len(div):,}회")
        d.metric("첫 거래", str(mine["date_et"].iloc[0].date()))
        st.markdown(f"**잔고가 어떻게 변했나** · 배당은 {len(div):,}번, 그 밖의 거래는 {len(mine) - len(div):,}번")
        fig = go.Figure(go.Scatter(x=mine["date_et"], y=mine["잔고"], mode="lines", line_shape="hv",
                                   line=dict(color=COLOR[f], width=2), hovertemplate="%{x|%Y-%m-%d}<br>$%{y:,.2f}<extra></extra>"))
        fig.update_layout(height=260, margin=dict(t=10, b=10, l=10, r=10), yaxis=dict(title="잔고($)", gridcolor=GRID, tickformat=",.0f"))
        chart_tag("계단형 선 차트 Step line")
        st.plotly_chart(fig, width="stretch")
        # ---- 내 배당은 제대로 계산됐나 ----
        fr = fairness(f, data_signature())
        fr = fr[fr["dst"].str.lower() == q]
        if len(fr):
            n_ok, n = int(fr["fair"].sum()), len(fr)
            st.markdown("**내 배당은 제대로 계산됐나**")
            st.caption("배당마다 '이 지갑의 직전 잔고 × 그날 다른 보유자들이 받은 비율'로 받아야 할 금액을 계산해 실제 받은 금액과 비교합니다 (±5% 안이면 비례).")
            if n_ok == n:
                st.success(f"배당 {n:,}번 모두 같은 날 다른 보유자와 같은 비율로 받았습니다.")
            else:
                bad = fr[~fr["fair"]]
                rm = int(bad["recent_move"].sum())
                (st.success if n_ok / n >= 0.95 else st.warning)(
                    f"배당 {n:,}번 중 **{n_ok:,}번**은 다른 보유자와 같은 비율, **{n - n_ok:,}번**은 달랐습니다. "
                    + (f"달랐던 {n - n_ok:,}번 중 {rm:,}번은 직전 7일 안에 이 지갑에 사고팔거나 옮긴 거래가 있었습니다 (보유 일수만큼 나눠 계산했을 가능성)." if rm else ""))
                more = bad[bad["dev"] > 0]
                if len(more) and more["dev"].median() > 1:
                    st.caption(f"받은 금액이 잔고로 계산한 금액의 중간값 {more['dev'].median() + 1:,.0f}배입니다. 이 지갑의 이더리움 잔고 밖의 보유분(다른 체인·장부)까지 배당을 받는 것으로 보입니다. 잘못이라는 뜻은 아니며 담당자 확인 대상입니다.")
                show = bad.sort_values("date_et", ascending=False).head(15)
                st.dataframe(pd.DataFrame({
                    "날짜": show["date_et"].dt.date, "직전 잔고($)": show["bal_before"].round(2),
                    "받아야 할 금액($)": show["expected"].round(4), "받은 금액($)": show["amount"].round(4),
                    "차이": [f"{d + 1:,.0f}배" if d >= 1 else f"{d * 100:+.1f}%" for d in show["dev"]],
                    "직전 7일 거래": show["recent_move"].map({True: "있음", False: "없음"})}),
                    hide_index=True, width="stretch")
                st.caption("비례에서 벗어난 배당 중 최근 15건")
        kinds = mine["class"].map(CLASS_KO).value_counts()
        st.caption("거래 종류: " + " · ".join(f"{k} {v:,}건" for k, v in kinds.items()))
        recent = mine.tail(20).iloc[::-1]
        st.dataframe(pd.DataFrame({
            "날짜": recent["date_et"].dt.date, "구분": recent["class"].map(CLASS_KO),
            "뜻": recent["class"].map(EXPLAIN), "금액($)": recent["변화"].round(2),
            "원본": SCAN + "/tx/" + recent["tx_hash"]}),
            hide_index=True, width="stretch",
            column_config={"원본": st.column_config.LinkColumn("원본", display_text="이더스캔")})
        st.caption("최근 20건. 금액이 +면 들어온 것, −면 나간 것입니다.")
if not found:
    st.info("두 펀드의 기록에 없는 지갑입니다. 이 펀드 토큰을 가진 적이 없는 주소일 수 있습니다.")
    st.link_button("이더스캔에서 보기", f"{SCAN}/address/{q}")
