# -*- coding: utf-8 -*-
"""대시보드 공통: 데이터 읽기·상수 (모든 화면이 import).

토큰화 펀드 배당 검증 대시보드 (Streamlit).

실행: python -m streamlit run dashboard/app.py
데이터: 검증/data/clean/ (07_preprocess.py, 08_analyze.py, 10_doc_vs_chain.py 산출물)
      AI 점검 리포트 탭: llm/harness.py 산출물 (llm_terms_benji.json, doc_vs_chain_auto_benji.json, reports/benji_report.md, llm/runs/)
"""
import io
import json
import os
import re
import urllib.request
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DASH = Path(__file__).resolve().parent
ROOT = DASH.parent
CLEAN = ROOT / "검증" / "data" / "clean"
RAW = ROOT / "검증" / "data"
ZERO = "0x0000000000000000000000000000000000000000"
DUST = 1e-6
COLOR = {"BUIDL": "#8B1A1A", "BENJI": "#2F5D8A"}
CLASS_KO = {"subscription": "신규 청약", "dividend": "배당", "swap_in": "클래스 전환 유입",
            "bridge_in": "체인 유입", "redemption": "상환", "swap_out": "클래스 전환 유출",
            "bridge_out": "체인 이동", "transfer": "지갑 간 이전"}
FIELD_KO = {"dividend_declaration_timing": "배당 선언 시점", "nav_calculation_days": "NAV 계산일",
            "dividend_payment_form": "배당 지급 형태", "reinvestment_frequency": "재투자 주기",
            "fund_closed_days": "휴장일", "share_price_target": "목표 기준가", "expense_ratio": "보수율",
            "official_record": "공식 소유 기록"}
DAY_KO = {"Monday": "월", "Tuesday": "화", "Wednesday": "수", "Thursday": "목",
          "Friday": "금", "Saturday": "토", "Sunday": "일"}



def balances(fl):
    inflow = fl[fl["dst"] != ZERO].groupby("dst")["amount"].sum()
    outflow = fl[fl["src"] != ZERO].groupby("src")["amount"].sum()
    bal = inflow.sub(outflow, fill_value=0)
    return bal[bal > DUST].sort_values(ascending=False)


def data_signature():
    """데이터 파일이 바뀌면(재수집·GitHub 반영) 캐시를 새로 만들도록 파일 크기·수정 시각을 키로 쓴다."""
    files = sorted(CLEAN.glob("*.*")) + [RAW / "benji_upgrades.csv", ROOT / "reports" / "benji_report.md"]
    return tuple((f.name, f.stat().st_size, int(f.stat().st_mtime)) for f in files if f.exists())


@st.cache_data
def load(sig):
    data = {}
    for f in ("buidl", "benji"):
        name = f.upper()
        fl = pd.read_csv(CLEAN / f"{f}_flows.csv", parse_dates=["date_et"])
        dv = pd.read_csv(CLEAN / f"{f}_dividends.csv", parse_dates=["date_et"])
        mo = pd.read_csv(CLEAN / f"{f}_monthly.csv")
        wa = pd.read_csv(CLEAN / f"{f}_wallets.csv")
        data[name] = {"flows": fl, "div": dv, "monthly": mo, "wallets": wa, "bal": balances(fl)}
    data["upgrades"] = {
        "BUIDL": [],  # ProxyTargetSet 1회는 배포 시점(2024-03-01) 최초 설정
        "BENJI": sorted({str(d)[:10] for d in pd.read_csv(RAW / "benji_upgrades.csv")["ts_utc"]
                         if str(d) > "2024-11-01"}),
    }
    data["doc"] = json.loads((CLEAN / "doc_vs_chain.json").read_text(encoding="utf-8"))
    data["ai"] = load_ai()
    return data


def md_safe(s):
    """Streamlit 마크다운은 $...$를 수식으로 바꾼다 ("$1.00 ... $1.00" → 수식). 달러 기호를 글자로 남긴다."""
    return s.replace("$", "\\$")


def load_ai():
    """로컬 LLM 하네스 결과. 없으면 None (GPU 컴퓨터에서 llm/harness.py를 돌리면 생긴다)."""
    try:
        terms = json.loads((CLEAN / "llm_terms_benji.json").read_text(encoding="utf-8"))
        table = json.loads((CLEAN / "doc_vs_chain_auto_benji.json").read_text(encoding="utf-8"))
        rep = (ROOT / "reports" / "benji_report.md").read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    comp = {}   # 모델별 가장 최근 v2 이상 실제 실행 (재채점 결과가 있으면 그것)
    for d in sorted((ROOT / "llm" / "runs").glob("*_BENJI_extract")):
        f = d / "result_rescored.json" if (d / "result_rescored.json").exists() else d / "result.json"
        if not f.exists():
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        if r.get("dry_run") or not str(r.get("harness", "")).startswith("v2"):
            continue
        t = r["terms"]
        comp[r["model"]] = {"모델": r["model"], "추출 5회(초)": r["seconds"], "근거 검사 통과": r["verified_rate"],
                            "값이 나온 항목": f"{sum(v['value'] is not None for v in t.values())}/{len(t)}",
                            "평균 일치율": round(sum(v["agreement"] for v in t.values()) / len(t), 3),
                            "실행 폴더": d.name}
    return {"terms": terms, "table": table, "report": rep, "comp": list(comp.values())}


FUNDS = ["BUIDL", "BENJI"]


def data():
    """화면을 열 때마다 파일이 바뀌었는지 보고(매일 재수집), 바뀌었으면 새로 읽는다."""
    return load(data_signature())


def guide(question, look):
    """화면 맨 위에: 이 화면이 답하는 질문과 볼 곳."""
    st.info(f"**{question}**  \n확인 포인트: {look}")


@st.cache_data
def excel_bytes(f, classes, start, end, sig):
    D = data()
    """필터 조합별로 한 번만 만든다 (매 화면 갱신마다 13,000건 Excel을 다시 쓰지 않도록)"""
    fl = D[f]["flows"]
    rev = {v: k for k, v in CLASS_KO.items()}
    sel = fl[fl["class"].isin([rev[c] for c in classes])
             & (fl["date_et"].dt.date >= start) & (fl["date_et"].dt.date <= end)].copy()
    sel["구분"] = sel["class"].map(CLASS_KO)
    view = sel[["ts_kst", "date_et", "구분", "fn", "src", "dst", "amount", "tx_hash"]]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        view.assign(date_et=view["date_et"].dt.date).to_excel(w, index=False, sheet_name=f"{f}_거래")
        D[f]["monthly"].to_excel(w, index=False, sheet_name=f"{f}_월별")
    return buf.getvalue()



FAIR_TOL = 0.05   # 같은 회차 다른 보유자(중앙값)와 ±5% 안이면 '잔고에 비례해 받음'


@st.cache_data
def fairness(f, sig):
    """배당 한 건마다: 받은 지갑의 직전 잔고 × 그 회차 비율(보유자 중앙값)과 실제 받은 금액 비교.
    dev = 실제 ÷ 기대 − 1. 직전 7일 안에 그 지갑의 다른 거래(청약·상환·이전)가 있었는지도 표시."""
    D = data()
    fl, dv = D[f]["flows"], D[f]["div"]
    d = fl[fl["class"] == "dividend"].merge(dv[["tx_hash", "med_ratio"]], on="tx_hash", how="left")
    d = d[(d["bal_before"] > DUST) & d["med_ratio"].notna()].copy()
    d["expected"] = d["bal_before"] * d["med_ratio"]
    d["dev"] = d["amount"] / d["expected"] - 1
    d["fair"] = d["dev"].abs() <= FAIR_TOL
    other = fl[fl["class"] != "dividend"]
    moves = pd.concat([other[["dst", "date_et"]].rename(columns={"dst": "w"}), other[["src", "date_et"]].rename(columns={"src": "w"})])
    moves = moves[moves["w"] != ZERO]
    last_move = {}
    for w, g in moves.groupby("w"):
        last_move[w] = g["date_et"].sort_values().values
    import numpy as np
    def recent(r):
        arr = last_move.get(r["dst"])
        if arr is None:
            return False
        t = np.datetime64(r["date_et"])
        i = np.searchsorted(arr, t, side="right")
        return i > 0 and (t - arr[i - 1]) <= np.timedelta64(7, "D")
    d["recent_move"] = d.apply(recent, axis=1)
    return d


def health(f, sig):
    """펀드 건강검진: 화면에 바로 쓸 수 있게 항목별 (상태, 제목, 설명)."""
    D = data()
    dv = D[f]["div"].sort_values("date_et")
    last = dv["date_et"].max()
    r30 = dv[dv["date_et"] > last - pd.Timedelta(days=30)]
    gaps = r30["date_et"].diff().dt.days.dropna()
    longest = int(gaps.max()) if len(gaps) else 0
    fr = fairness(f, sig)
    fair_pct = fr["fair"].mean() * 100
    recon = {}
    p = CLEAN / "checks.txt"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            m = re.match(rf"\[{f.lower()}\] (발행|소각) 합계 대사: .* 차이 ([\d.]+)", line)
            if m:
                recon[m.group(1)] = float(m.group(2))
    doc = [r for r in D["doc"] if r["fund"] == f and "검토" in r["verdict"]]
    rows = []
    rows.append(("ok" if longest <= 4 else "warn", f"배당이 끊기지 않음 (최근 30일 {len(r30)}회)",
                 f"마지막 지급 {last.date()}, 지급 사이 가장 긴 공백 {longest}일" + (" (주말·공휴일 포함)" if longest > 1 else "")))
    if recon:
        z = all(v == 0 for v in recon.values())
        rows.append(("ok" if z else "warn", "장부가 맞음" if z else "장부 차이 있음",
                     "블록체인의 발행·소각 합계와 우리가 분류한 합계의 차이 " + ", ".join(f"{k} {v:,.2f}" for k, v in recon.items())))
    rows.append(("ok" if fair_pct >= 95 else "warn", f"잔고에 비례해 받은 배당 {fair_pct:.0f}%",
                 f"배당 {len(fr):,}건 중 같은 날 다른 보유자와 ±5% 안의 비율로 받은 건" +
                 ("" if fair_pct >= 95 else ". 나머지는 '지갑·거래 조회'에서 지갑별로 확인")))
    nodoc = doc and all("미확보" in r["verdict"] for r in doc)
    rows.append(("warn" if doc else "ok",
                 (f"확인 필요 {len(doc)}개" if nodoc else f"문서와 다른 점 {len(doc)}개") if doc else "문서와 다른 점 없음",
                 ", ".join(r["item"] for r in doc) if doc else "확인한 항목이 문서와 일치"))
    return rows


# ---------------- 고래 레이더 공통 ----------------
WHALE = 1_000_000                     # 한 번에 100만 달러 이상 움직이면 '고래 거래'
INFLOW = ("subscription", "swap_in", "bridge_in")
OUTFLOW = ("redemption", "swap_out", "bridge_out")
PALETTE = {"신규 청약": "#2E9E5B", "클래스 전환 유입": "#7BC8A4", "체인 유입": "#A8D5BA",
           "상환": "#C0392B", "클래스 전환 유출": "#E59866", "체인 이동": "#F5B7B1", "지갑 간 이전": "#8E9AAF", "배당": "#E0A100"}


def short(w):
    return f"{w[:6]}…{w[-4:]}" if isinstance(w, str) and len(w) > 12 else str(w)


def style(fig, height=None):
    """모든 차트 공통 모양: 투명 배경, 옅은 격자, 깔끔한 여백."""
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(size=13), margin=dict(t=10, b=10, l=10, r=10),
                      hoverlabel=dict(font_size=13), legend=dict(orientation="h", y=1.08, x=0))
    fig.update_xaxes(gridcolor="rgba(128,128,128,0.18)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.18)", zeroline=False)
    if height:
        fig.update_layout(height=height)
    return fig


@st.cache_data
def whale_moves(f, sig, min_amt=WHALE):
    D = data()
    fl = D[f]["flows"]
    m = fl[(fl["class"] != "dividend") & (fl["amount"] >= min_amt)].copy()
    m["구분"] = m["class"].map(CLASS_KO)
    m["방향"] = m["class"].map(lambda c: "유입" if c in INFLOW else ("유출" if c in OUTFLOW else "이동"))
    m["누가"] = [short(d if c in INFLOW else s) for c, s, d in zip(m["class"], m["src"], m["dst"])]
    return m.sort_values("ts_utc")


@st.cache_data
def monthly_holders(f, sig):
    """지갑별 월말 잔고 (긴 표: 월, 지갑, 잔고)."""
    D = data()
    fl = D[f]["flows"]
    a = pd.concat([fl[["date_et", "dst", "amount"]].rename(columns={"dst": "w"}),
                   fl[["date_et", "src", "amount"]].rename(columns={"src": "w"}).assign(amount=lambda x: -x["amount"])])
    a = a[a["w"] != ZERO]
    a["월"] = a["date_et"].dt.to_period("M").dt.to_timestamp()
    piv = a.pivot_table(index="월", columns="w", values="amount", aggfunc="sum").fillna(0).cumsum()
    piv = piv.reindex(pd.date_range(piv.index.min(), piv.index.max(), freq="MS")).ffill()
    out = piv.stack().rename("잔고").reset_index().rename(columns={"level_0": "월", "level_1": "지갑", "w": "지갑"})
    out.columns = ["월", "지갑", "잔고"]
    return out[out["잔고"] > 1]


def chart_tag(kind, lib="Plotly"):
    """차트 위에 '무슨 차트로 그렸는지' 표시 (관제실 박스의 '출처: 오픈소스' 표기와 같은 방식)."""
    st.badge(f"{kind} · {lib}", icon=":material/insert_chart:", color="gray")


def review_link(label="검토하기 (문서 원문·기록·AI 판정 확인 후 결론 기록)"):
    """'검토 필요'가 뜨는 곳마다: 담당자용 '검토할 항목' 화면으로."""
    st.page_link("views/review.py", label=label, icon=":material/fact_check:")


def gmark(name):
    """가이드 모드 스포트라이트 위치 표시 (화면에는 안 보임). 'x-a'와 'x-b' 사이 구간을 비춘다."""
    st.container(key=f"g-{name}", height=1, border=False)


def guide_on():
    return "guide" in st.query_params
