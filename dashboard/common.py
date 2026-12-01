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
    st.info(f"**{question}**  \n볼 곳: {look}")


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

