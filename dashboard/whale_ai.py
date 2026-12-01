# -*- coding: utf-8 -*-
"""AI 고래 브리핑: 최근 30일 큰손 흐름을 사실로 모으고(코드) → LLM이 요약 → 숫자·표현을 코드가 확인.

  python dashboard/whale_ai.py            # 두 펀드 브리핑을 새로 만들어 whale_brief.json에 저장
웹 화면(views/whale.py)은 저장된 브리핑을 먼저 보여 주고, 이 PC(LLM)가 켜져 있으면 새로 만들 수 있다.
"""
import datetime as dt, json, re, sys, time
from pathlib import Path

import pandas as pd

DASH = Path(__file__).resolve().parent
sys.path.insert(0, str(DASH))
import common as C   # noqa: E402
import qa            # noqa: E402  (Ollama 호출 재사용)

CACHE = DASH / "whale_brief.json"
BANNED = ["매수", "매도", "사세요", "파세요", "추천", "롱", "숏", "위반", "확실히", "반드시"]


def usd(x):
    return f"${x / 1e6:,.2f}M" if abs(x) >= 1e6 else f"${x:,.0f}"


def balances_at(fl, t):
    f = fl[fl["date_et"] <= t]
    i = f[f["dst"] != C.ZERO].groupby("dst")["amount"].sum()
    o = f[f["src"] != C.ZERO].groupby("src")["amount"].sum()
    b = i.sub(o, fill_value=0)
    return b[b > 1].sort_values(ascending=False)   # 1달러 미만 먼지 잔고는 보유자로 안 셈


def facts(f):
    D = C.data()
    fl = D[f]["flows"]
    end = fl["date_et"].max()
    start = end - pd.Timedelta(days=30)
    now, before = balances_at(fl, end), balances_at(fl, start)
    share = lambda b, n: round(b.iloc[:n].sum() / b.sum() * 100, 1) if len(b) else 0
    mv = C.whale_moves(f, C.data_signature())
    mv = mv[mv["date_et"] > start]
    ins, outs = mv[mv["방향"] == "유입"], mv[mv["방향"] == "유출"]
    big = mv.sort_values("amount", ascending=False).head(3)
    return {
        "fund": f, "period": f"{start.date()} ~ {end.date()} (최근 30일)",
        "fund_size_now": usd(now.sum()), "fund_size_30d_ago": usd(before.sum()),
        "fund_size_change_usd": usd(now.sum() - before.sum()),
        "fund_size_change_pct": f"{(now.sum() / before.sum() - 1) * 100:+.1f}%" if before.sum() else "n/a",
        "holders_now": int(len(now)), "whales_now(잔고 $1M 이상)": int((now >= C.WHALE).sum()),
        "top1_share_now": f"{share(now, 1)}%", "top1_share_30d_ago": f"{share(before, 1)}%",
        "top3_share_now": f"{share(now, 3)}%",
        "큰_유입_30일(청약·전환·체인 유입, 건당 $1M 이상)": {"거래_건수": int(len(ins)), "지갑_수": int(ins["누가"].nunique()), "합계": usd(ins["amount"].sum())},
        "큰_유출_30일(상환·전환·체인 이동, 건당 $1M 이상)": {"거래_건수": int(len(outs)), "지갑_수": int(outs["누가"].nunique()), "합계": usd(outs["amount"].sum())},
        "지갑끼리_큰_이전_30일_건수": int((mv["방향"] == "이동").sum()),
        "biggest_moves": [{"date": str(r.date_et.date()), "kind": r.구분, "amount": usd(r.amount), "wallet": r.누가}
                          for r in big.itertuples()],
        "note": "이 펀드는 토큰 가격이 약 1달러로 유지되어, 큰손 거래가 가격을 움직이지 않음. 펀드 규모·쏠림 변화만 의미가 있음",
    }


SYS = """너는 토큰화 펀드의 큰손(고래) 흐름을 설명하는 분석 도우미다. [사실] JSON만 보고 한국어로 짧게 요약한다.
- 숫자는 [사실]에 적힌 표기 그대로 쓴다 ($3.49M, 36.1% 등). 새로 계산하지 않는다.
- 사고팔라는 말(매수·매도·추천·롱·숏)을 하지 않는다. 흐름과 쏠림이 어떻게 변했는지만 말한다.
- '거래_건수'는 거래 횟수, '지갑_수'는 지갑 개수다. 사람 수(명)로 쓰지 않는다. 건수를 더하거나 빼지 않는다.
- headline에는 가장 큰 변화와 그 숫자를 넣는다 (예: '펀드 규모 30일간 -3.2%, 큰 유입 없음').
- 쉬운 말, 개조식 명사형 끝맺음.
JSON으로만: {"headline": "30자 안팎 한 줄 결론", "points": ["40~70자 3개"]}"""


def nums(s):
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+(?:\.\d+)?", s.replace(",", ""))}


def check(raw, fx):
    try:
        b = json.loads(raw)
        assert isinstance(b.get("headline"), str) and isinstance(b.get("points"), list)
    except Exception:
        return None, ["headline(글자)·points(목록) JSON이어야 함"]
    b["points"] = [str(p) for p in b["points"] if str(p).strip()][:3]
    text = " ".join([b["headline"], *b["points"]])
    allowed = nums(json.dumps(fx, ensure_ascii=False))
    extra = sorted(n for n in nums(text) if n not in allowed and not (n.isdigit() and int(n) <= 10))
    errs = []
    if extra:
        errs.append(f"[사실]에 없는 숫자: {', '.join(extra)}")
    bad = [w for w in BANNED if w in text]
    if bad:
        errs.append(f"쓰면 안 되는 말: {', '.join(bad)}")
    if not b["points"]:
        errs.append("points가 비어 있음")
    return b, errs


def make(f, tries=3):
    fx = facts(f)
    t0, steps, extra, b, errs = time.time(), [], [], None, ["시작 전"]
    user = "[사실]\n" + json.dumps(fx, ensure_ascii=False, indent=1)
    for i in range(1, tries + 1):
        raw = qa.chat(SYS, user, extra)
        b, errs = check(raw, fx)
        steps.append(f"{i}차 작성 → " + ("숫자·표현 확인 통과" if not errs else "걸림: " + " / ".join(errs)))
        if not errs:
            break
        extra = [{"role": "assistant", "content": raw}, {"role": "user", "content": "확인에 걸렸다. 고쳐서 JSON으로만:\n- " + "\n- ".join(errs)}]
    return {"fund": f, "data_date": fx["period"].split(" ~ ")[1][:10], "made": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "ok": not errs, "brief": b, "facts": fx, "steps": steps, "seconds": round(time.time() - t0, 1), "model": qa.MODEL}


def load():
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save(r):
    c = load()
    c[r["fund"]] = r
    CACHE.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    for f in C.FUNDS:
        r = make(f)
        save(r)
        print(f, r["ok"], r["seconds"], r["steps"], "\n ", r["brief"])
