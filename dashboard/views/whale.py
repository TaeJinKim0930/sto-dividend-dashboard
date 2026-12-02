# -*- coding: utf-8 -*-
"""AI 고래 레이더: 누가 펀드를 쥐고 있고, 큰돈이 언제 들어오고 나갔나 (사용자용 간판 화면)."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
import plotly.express as px
import plotly.graph_objects as go

from common import *
import qa
import whale_ai

D = data()
SIG = data_signature()
SCAN = "https://etherscan.io"

st.title("AI 고래 레이더")
st.markdown("- 블록체인에 남은 **큰손(고래) 거래** 매일 추적\n"
            "- 펀드 보유 구조, 큰돈의 유입·유출 시점, **최근 30일 흐름 AI 요약**")
f = st.segmented_control("펀드", FUNDS, default="BUIDL", key="whale_fund") or "BUIDL"
if f == "BENJI":
    st.caption("BENJI: 이더리움 보유 지갑이 소수 (대부분 다른 블록체인에 발행) → 큰손 흐름은 BUIDL 쪽이 뚜렷함")

mv = whale_moves(f, SIG)
bal = D[f]["bal"]
end = D[f]["flows"]["date_et"].max()
recent = mv[mv["date_et"] > end - pd.Timedelta(days=30)]
k1, k2, k3, k4 = st.columns(4)
k1.metric("큰손 지갑 (잔고 $1M 이상)", f"{int((bal >= WHALE).sum())}개", help=f"보유 지갑 {len(bal)}개 중")
k2.metric("상위 3개 지갑 비중", f"{bal.iloc[:3].sum() / bal.sum() * 100:.1f}%", help="펀드(이더리움 부분)를 지갑 3개가 얼마나 쥐고 있나")
k3.metric("최근 30일 큰 유입", f"${recent.loc[recent['방향'] == '유입', 'amount'].sum() / 1e6:,.1f}M",
          f"{(recent['방향'] == '유입').sum()}건", delta_color="off")
k4.metric("최근 30일 큰 유출", f"${recent.loc[recent['방향'] == '유출', 'amount'].sum() / 1e6:,.1f}M",
          f"{(recent['방향'] == '유출').sum()}건", delta_color="off")


# ---------------- 차트마다 AI 해설 (매일 갱신, whale_ai.py) ----------------
NOTES = (whale_ai.load().get(f) or {}).get("charts") or {}


def note(key):
    n = NOTES.get(key)
    if n and n.get("text"):
        st.info(f"**AI 해설** · {md_safe(n['text'])}", icon=":material/smart_toy:")


# ---------------- AI 고래 브리핑 ----------------
cache = whale_ai.load().get(f)
with st.container(border=True):
    st.markdown("##### :material/smart_toy: AI 고래 브리핑 · 최근 30일")
    live = qa.ollama_up()
    data_day = str(end.date())
    if (cache is None or cache.get("data_date") != data_day) and live:
        if st.button("최신 데이터로 AI 브리핑 만들기", icon=":material/auto_awesome:"):
            with st.status("AI가 고래 흐름을 요약하는 중…", expanded=True) as box:
                st.write("① 최근 30일 큰 거래·쏠림 변화를 코드가 계산")
                st.write("② LLM이 그 사실만 보고 요약 → ③ 숫자·표현을 코드가 확인")
                cache = whale_ai.make(f)
                whale_ai.save(cache)
                box.update(label=f"완료 ({cache['seconds']}초)", state="complete", expanded=False)
    if cache and cache.get("brief"):
        b = cache["brief"]
        st.markdown(f"#### {md_safe(b['headline'])}")
        for p in b["points"]:
            st.markdown(f"- {md_safe(p)}")
        st.badge("숫자·표현 확인 통과" if cache["ok"] else "확인 미통과: 아래 사실 직접 확인 필요",
                 icon=":material/check:" if cache["ok"] else None, color="green" if cache["ok"] else "orange")
        st.caption(f"{cache['model']} · {cache['made']} 작성 (데이터 {cache['data_date']}까지) · " + " → ".join(cache["steps"]) +
                   " · 사실에 없는 숫자는 코드가 차단 후 재작성")
        with st.expander("AI가 본 사실 (코드가 계산)"):
            st.json(cache["facts"])
    else:
        st.info("브리핑 없음 · 발표 PC(LLM) 가동 시 생성 가능")
    st.caption("흐름 관찰용, 투자 권유 아님 · 토큰 가격 약 1달러 유지 → 큰손 거래가 가격에 영향 없음 · "
               "대신 펀드 규모와 쏠림(몇 개 지갑 이탈 시 축소 폭) 확인 용도")

# ---------------- 누가 쥐고 있나: 트리맵 ----------------
st.subheader("펀드 보유 구조")
note("treemap")
fl_ = D[f]["flows"]
prev = whale_ai.balances_at(fl_, end - pd.Timedelta(days=30))
tm = bal.rename("잔고").reset_index()
tm.columns = ["지갑", "잔고"]
tm = tm[tm["잔고"] >= 1]
tm["30일 전"] = tm["지갑"].map(prev).fillna(0)
tm["변화"] = [((v / p - 1) * 100) if p > 1 else 100.0 for v, p in zip(tm["잔고"], tm["30일 전"])]
TOPN = 12
top_ = tm.head(TOPN).copy()
rest = tm.iloc[TOPN:]
if len(rest):
    top_ = pd.concat([top_, pd.DataFrame([{"지갑": f"기타 {len(rest)}개", "잔고": rest["잔고"].sum(), "30일 전": rest["30일 전"].sum(),
                                           "변화": (rest["잔고"].sum() / rest["30일 전"].sum() - 1) * 100 if rest["30일 전"].sum() > 1 else 0}])])
top_["이름"] = [x if x.startswith("기타") else short(x) for x in top_["지갑"]]
top_["비중"] = top_["잔고"] / tm["잔고"].sum() * 100
top_["색"] = top_["변화"].clip(-20, 20)
fig = go.Figure(go.Treemap(
    labels=top_["이름"], parents=[""] * len(top_), values=top_["잔고"],
    customdata=list(zip(top_["비중"], top_["변화"], top_["잔고"])),
    texttemplate="<b>%{label}</b><br>%{customdata[0]:.1f}%<br>$%{customdata[2]:,.3s} · 30일 %{customdata[1]:+.1f}%",
    hovertemplate="<b>%{label}</b><br>잔고 $%{value:,.0f}<br>펀드의 %{customdata[0]:.1f}%<br>30일 변화 %{customdata[1]:+.1f}%<extra></extra>",
    marker=dict(colors=top_["색"], colorscale=[[0, "#C0392B"], [0.5, "#3A3F47"], [1, "#2E9E5B"]], cmid=0, cmin=-20, cmax=20,
                line=dict(width=2, color="rgba(0,0,0,0.6)"), cornerradius=6, showscale=False),
    textfont=dict(size=15, color="white"), tiling=dict(pad=2), sort=True))
chart_tag("트리맵 Treemap (보유 지도)")
st.plotly_chart(style(fig, 440), width="stretch")
st.caption(f"상자 크기: 현재 잔고 · 색: 30일 전 대비 증가 초록, 감소 빨강 · 상위 {TOPN}개 지갑 개별 표시, 나머지는 '기타' · "
           f"최대 지갑 비중 {top_['비중'].iloc[0]:.1f}%")

# ---------------- 큰손 순위 변화: 애니메이션 ----------------
st.subheader("큰손 순위 변화")
note("race")
mh = monthly_holders(f, SIG)
mh["이름"] = mh["지갑"].map(short)
top = mh.sort_values(["월", "잔고"], ascending=[True, False]).groupby("월").head(10).copy()
top["월표시"] = top["월"].dt.strftime("%Y-%m")
top["잔고($M)"] = top["잔고"] / 1e6
fig = px.bar(top, x="잔고($M)", y="이름", orientation="h", animation_frame="월표시", color="이름",
             range_x=[0, top["잔고($M)"].max() * 1.1], text="잔고($M)")
fig.update_traces(texttemplate="%{text:,.1f}M", textposition="outside", showlegend=False)
fig.update_yaxes(categoryorder="total ascending", title=None)
fig.update_layout(showlegend=False)
if fig.layout.updatemenus:
    fig.layout.updatemenus[0].buttons[0].args[1]["frame"]["duration"] = 500
chart_tag("애니메이션 막대 순위 Bar chart race")
st.plotly_chart(style(fig, 460), width="stretch")
st.caption("▶ 재생: 월말 기준 잔고 상위 10개 지갑 순위 변화")

# ---------------- 돈은 어디서 와서 어디로: 생키 ----------------
st.subheader("자금 흐름: 유입 → 펀드 → 유출")
note("sankey")
tot = D[f]["flows"].groupby("class")["amount"].sum()
srcs = [c for c in ("subscription", "swap_in", "bridge_in", "dividend") if tot.get(c, 0) > 0]
dsts = [c for c in ("redemption", "swap_out", "bridge_out") if tot.get(c, 0) > 0]
remain = sum(tot.get(c, 0) for c in srcs) - sum(tot.get(c, 0) for c in dsts)
labels = [CLASS_KO[c] for c in srcs] + [f"{f} 펀드"] + [CLASS_KO[c] for c in dsts] + ["지금 남은 잔고"]
mid = len(srcs)
src = list(range(mid)) + [mid] * (len(dsts) + 1)
dst = [mid] * mid + list(range(mid + 1, mid + 2 + len(dsts)))
val = [tot[c] for c in srcs] + [tot[c] for c in dsts] + [max(remain, 0)]
colors = [PALETTE.get(l, "#888") for l in labels]
colors[mid] = "#1F4E79"
colors[-1] = "#5D6D7E"
fig = go.Figure(go.Sankey(node=dict(label=[f"{l}  ${v / 1e6:,.0f}M" if i != mid else l for i, (l, v) in enumerate(zip(labels, [*val[:mid], sum(val[:mid]), *val[mid:]]))],
                                     color=colors, pad=18, thickness=18),
                          link=dict(source=src, target=dst, value=val, color="rgba(128,128,128,0.25)",
                                    hovertemplate="%{source.label} → %{target.label}<br>$%{value:,.0f}<extra></extra>")))
chart_tag("생키 다이어그램 Sankey diagram")
st.plotly_chart(style(fig, 380), width="stretch")
st.caption("왼쪽: 유입(청약·전환·배당) · 오른쪽: 유출(상환·전환·체인 이동) · 펀드 설정 이후 누적 합계")

# ---------------- 큰 거래 지도: 버블 ----------------
st.subheader("큰 거래 지도")
note("bubble")
show = mv[mv["방향"] != "이동"] if st.toggle("지갑 간 이전 제외", value=True) else mv
fig = px.scatter(show, x="date_et", y="amount", size="amount", color="구분", color_discrete_map=PALETTE,
                 hover_data={"누가": True, "amount": ":$,.0f", "date_et": "|%Y-%m-%d", "구분": True}, log_y=True, size_max=38)
fig.update_traces(marker=dict(line=dict(width=0.5, color="rgba(255,255,255,0.6)"), opacity=0.8))
import math
lo, hi = show["amount"].min(), show["amount"].max()
x0, x1 = show["date_et"].min() - pd.Timedelta(days=20), show["date_et"].max() + pd.Timedelta(days=20)
fig.update_layout(xaxis=dict(title=None, range=[x0, x1], tickformat="%Y-%m", dtick="M3",
                             rangeselector=dict(buttons=[dict(count=6, label="6개월", step="month", stepmode="backward"),
                                                         dict(count=1, label="1년", step="year", stepmode="backward"),
                                                         dict(label="전체", step="all")], y=1.12, x=1, xanchor="right",
                                                bgcolor="rgba(128,128,128,0.15)", activecolor="rgba(128,128,128,0.4)")),
                  yaxis=dict(title="한 번에 움직인 금액 ($)", range=[math.log10(lo * 0.6), math.log10(hi * 2.2)],
                             tickvals=[1e6, 3e6, 1e7, 3e7, 1e8, 3e8], ticktext=["$1M", "$3M", "$10M", "$30M", "$100M", "$300M"]),
                  legend=dict(y=1.2))
fig.update_traces(cliponaxis=True)
chart_tag("버블 차트 Bubble chart (로그 축)")
st.plotly_chart(style(fig, 460), width="stretch")
st.caption(f"원 하나: 건당 ${WHALE / 1e6:.0f}M 이상 거래 · 크기·높이: 금액 · 오른쪽 위 버튼: 기간 선택 · "
           f"데이터 {end.date()}까지")

last10 = mv.sort_values("ts_utc", ascending=False).head(10)
st.dataframe(pd.DataFrame({"날짜": last10["date_et"].dt.date, "구분": last10["구분"], "방향": last10["방향"],
                           "금액": last10["amount"].map(lambda x: f"${x / 1e6:,.2f}M"), "지갑": last10["누가"],
                           "원본": SCAN + "/tx/" + last10["tx_hash"]}),
             hide_index=True, width="stretch", column_config={"원본": st.column_config.LinkColumn("원본", display_text="이더스캔")})
st.caption("최근 큰 거래 10건 · 지갑별 배당·잔고 변화는 '지갑·거래 조회'에서 확인")
