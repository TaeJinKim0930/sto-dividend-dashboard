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
NOTE_MODEL = "gemma4:26b-a4b-it-qat"   # 차트 해설용 (phi4는 숫자 나열·펀드 이름 혼동이 잦았음)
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
    if qa.ends_da(text):
        errs.append("'~습니다' 말투 금지 → 개조식 명사형 끝맺음('~함', '~임')으로")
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


# ---------------- 차트마다 AI 해설 ----------------
CONTEXT = [   # 이 프로젝트가 데이터로 확인한 배경 사실만 (LLM이 '왜'를 말할 때 이 안에서만)
    "BUIDL은 2024-03 이더리움에서 시작한 블랙록의 토큰화 달러 MMF",
    "BUIDL은 2025-01-23부터 배당을 월 1회에서 영업일마다로 바꿈",
    "BENJI는 2025-05-23 컨트랙트 업그레이드 뒤 토·일에도 배당 지급",
    "BENJI 컨트랙트는 2025-05-23·2026-02-12에 업그레이드됐지만, 2026-08-01에 다시 공시한 투자설명서의 배당 문구는 'NAV 계산일(영업일)마다 선언' 그대로 → 문서만으로는 주말 지급을 알 수 없고 블록체인 기록을 봐야 보임",
    "BUIDL의 월 1회 → 영업일 매일 배당 변화는 컨트랙트 업그레이드 없이 운영 방식만 바뀐 것",
    "클래스 전환 = 같은 펀드의 다른 토큰 클래스와 교환하는 것 (돈이 펀드 밖으로 나간 것은 아님)",
    "체인 이동 = 같은 토큰을 다른 블록체인으로 옮기는 것 (이 사이트는 이더리움 부분만 봄)",
    "상환 = 토큰을 돌려주고 돈을 찾아간 것",
    "토큰 가격은 약 1달러로 유지되어 큰손 거래가 가격을 움직이지 않음",
]

NOTE_SYS = """너는 차트 해설 도우미다. 처음 보는 사람이 차트를 보고 '그래서 이게 무슨 뜻이지?'를 바로 알게 해 준다.
차트키마다 한국어 2문장 (bubble만 3문장까지):
  1문장: 이 차트에서 가장 눈에 띄는 변화나 패턴 하나. 숫자는 많아야 2개.
  2문장: 그게 무슨 뜻인지, 또는 왜 그런지. 이유는 [배경]에 있는 내용으로만, 배경으로 설명이 안 되면 '기록만으로는 원인을 알 수 없음'.
- 숫자를 나열하지 않는다. 숫자는 [사실]의 표기 그대로 쓰고 새로 계산하지 않는다.
- bubble은 연도별로 큰 거래의 성격이 어떻게 바뀌었는지(예: 어느 해에 청약이 많았고 어느 해에 상환·전환이 많았는지)를 말한다.
- 사고팔라는 말(매수·매도·추천·롱·숏), '위반' 같은 단정은 쓰지 않는다.
- 개조식 명사형 끝맺음 ('~함', '~임', '~없음', '~증가', '~감소'). '~습니다', '~다'로 끝내지 않는다. 두 문장은 ' · '로 잇는다.
JSON으로만: {"차트키": "해설", ...} (주어진 차트키를 모두)"""


def year_summary(mv):
    """연도별 큰 거래의 성격을 코드가 한 줄로 판단 (LLM은 이 판단을 풀어 말하기만)."""
    out = {}
    for y, g in mv.groupby(mv["date_et"].dt.year):
        inn = g[g["방향"] == "유입"]["amount"].sum()
        out_ = g[g["방향"] == "유출"]["amount"].sum()
        top = g.groupby("구분")["amount"].sum().sort_values(ascending=False)
        lean = "들어온 돈이 더 많음" if inn > out_ * 1.2 else ("나간 돈이 더 많음" if out_ > inn * 1.2 else "들어오고 나간 돈이 비슷함")
        out[str(y)] = {"큰_거래_건수": int(len(g)), "가장_많은_종류": top.index[0], "흐름": lean,
                       "들어온_돈": usd(inn), "나간_돈": usd(out_)}
    return out


def whale_chart_facts(f):
    D = C.data()
    sig = C.data_signature()
    fl = D[f]["flows"]
    end = fl["date_et"].max()
    now, before = balances_at(fl, end), balances_at(fl, end - pd.Timedelta(days=30))
    share = lambda n: f"{now.iloc[:n].sum() / now.sum() * 100:.1f}%"
    up = int(sum(1 for w, v in now.items() if v > before.get(w, 0) * 1.01))
    down = int(sum(1 for w, v in before.items() if now.get(w, 0) < v * 0.99))
    mh = C.monthly_holders(f, sig)
    lead = mh.sort_values(["월", "잔고"], ascending=[True, False]).groupby("월").head(1)
    mv = C.whale_moves(f, sig)
    tot = fl.groupby("class")["amount"].sum()
    ins = sum(tot.get(c, 0) for c in ("subscription", "swap_in", "bridge_in"))
    big = mv.loc[mv["amount"].idxmax()] if len(mv) else None
    return {
        "treemap": {"보유_지갑": int(len(now)), "최대_지갑_비중": share(1), "상위3_비중": share(3),
                    "쏠림_판단": "지갑 몇 개가 대부분을 쥔 상태" if now.iloc[:3].sum() / now.sum() > 0.5 else "고르게 나뉜 편",
                    "지난_30일_잔고가_늘어난_지갑_수": up, "지난_30일_잔고가_줄어든_지갑_수": down},
        "race": {"기간": f"{mh['월'].min():%Y-%m} ~ {mh['월'].max():%Y-%m}",
                 "1위가_바뀐_횟수": int((lead["지갑"] != lead["지갑"].shift()).sum() - 1),
                 "1위를_해본_지갑_수": int(lead["지갑"].nunique()), "지금_1위": C.short(lead["지갑"].iloc[-1]),
                 "지금_1위_잔고": usd(lead["잔고"].iloc[-1]), "역대_가장_큰_월말_지갑_잔고": usd(mh["잔고"].max())},
        "sankey": {"청약": usd(tot.get("subscription", 0)), "클래스_전환_유입": usd(tot.get("swap_in", 0)), "배당": usd(tot.get("dividend", 0)),
                   "상환": usd(tot.get("redemption", 0)), "클래스_전환_유출": usd(tot.get("swap_out", 0)), "체인_이동": usd(tot.get("bridge_out", 0)),
                   "지금_잔고": usd(now.sum()),
                   "들어온_돈_중_상환된_비율": f"{tot.get('redemption', 0) / ins * 100:.0f}%" if ins else "n/a"},
        "bubble": {"데이터_끝": str(end.date()), "연도별_큰_거래(건당 $1M 이상)": year_summary(mv[mv["방향"] != "이동"]),
                   "참고": "마지막 해는 1년이 다 차지 않았음",
                   "가장_큰_거래": f"{big['date_et'].date()} {big['구분']} {usd(big['amount'])}" if big is not None else "없음"},
    }


def home_chart_facts():
    D = C.data()
    out = {"growth": {}}
    for f in C.FUNDS:
        dv = D[f]["div"].sort_values("date_et")
        s = dv[dv["date_et"] > dv["date_et"].max() - pd.Timedelta(days=365)]
        out["growth"][f] = {"1천만원_1년_배당": f"{(1e7 * (1 + s['med_ratio']).prod() - 1e7) / 1e4:,.0f}만 원",
                            "최근_연_지급률": f"{dv['annual_pct'].tail(30).median():.2f}%"}
    j = D["BENJI"]["div"]
    up = pd.Timestamp(D["upgrades"]["BENJI"][0])
    pre, post = j[j["date_et"] < up], j[j["date_et"] > up]
    wk = lambda x: int(x["weekday_et"].isin(["Saturday", "Sunday"]).sum())
    out["benji_cal"] = {"업그레이드": str(up.date()), "업그레이드_전_지급": len(pre), "업그레이드_전_토일": wk(pre),
                        "업그레이드_후_지급": len(post), "업그레이드_후_토일": wk(post), "문서": "투자설명서에 배당은 NAV 계산일(영업일)마다 선언, 펀드는 주말·공휴일 휴장이라고 명시됨 (주말 배당은 문서와 다름)",
                        "컨트랙트_업그레이드": D["upgrades"]["BENJI"], "투자설명서_공시일": "2026-08-01 (업그레이드 뒤에도 문구 그대로)"}
    b = D["BUIDL"]["div"]
    out["buidl_cal"] = {"월배당기_지급": int((b["era"] == "monthly").sum()), "매일배당기_지급": int((b["era"] == "daily").sum()),
                        "전환일": "2025-01-23", "토일_지급": wk(b), "월요일_배당": "평일의 약 3배 (주말분 포함)"}
    try:
        import market
        snap = json.loads(market.SNAP.read_text(encoding="utf-8"))
        rows = sorted([r for r in snap["rows"] if r["mcap"]], key=lambda r: -r["mcap"])
        tot = sum(r["mcap"] for r in rows)
        out["market"] = {"상위5": [f"{r['name']}({r['issuer']}) {usd(r['mcap'])}" for r in rows[:5]],
                         "BUIDL_순위": next((i + 1 for i, r in enumerate(rows) if r["name"] == "BUIDL"), None),
                         "BUIDL_비중": f"{next((r['mcap'] for r in rows if r['name'] == 'BUIDL'), 0) / tot * 100:.0f}%",
                         "펀드_수": len(rows), "전체_규모": usd(tot), "지도에_있는_전통_자산운용사": sorted({r["issuer"] for r in rows if r["issuer"] in market.TRADITIONAL})}
    except Exception:
        pass
    return out


def make_notes(fx, tries=3, fund=None):
    head = f"[대상 펀드] {fund} (다른 펀드 이름을 쓰지 말 것)\n\n" if fund else ""
    user = head + "[배경]\n- " + "\n- ".join(CONTEXT) + "\n\n[사실]\n" + json.dumps(fx, ensure_ascii=False, indent=1)
    allowed = nums(json.dumps(fx, ensure_ascii=False) + " ".join(CONTEXT))
    allowed |= {n.split(".")[0] for n in allowed if "." in n and set(n.split(".")[1]) <= {"0"}}   # 100.0% = 100%
    extra, steps, b, errs = [], [], None, ["시작 전"]
    for i in range(1, tries + 1):
        raw = qa.chat(NOTE_SYS, user, extra, model=NOTE_MODEL)
        errs = []
        try:
            b = json.loads(raw)
            assert isinstance(b, dict)
        except Exception:
            b, errs = None, ["JSON 형식이 아님"]
        if b is not None:
            miss = [k for k in fx if not isinstance(b.get(k), str)]
            if miss:
                errs.append(f"빠진 차트키: {miss}")
            text = " ".join(str(v) for v in b.values())
            bad_n = sorted(n for n in nums(text) if n not in allowed and not (n.isdigit() and int(n) <= 10))
            if bad_n:
                errs.append(f"[사실]에 없는 숫자: {', '.join(bad_n)}")
            bad_w = [w for w in BANNED if w in text]
            if bad_w:
                errs.append(f"쓰면 안 되는 말: {', '.join(bad_w)}")
            if qa.ends_da(text):
                errs.append("'~습니다' 말투 금지 → 개조식 명사형 끝맺음('~함', '~임')으로")
            if fund:
                other = [x for x in C.FUNDS if x != fund and x in text]
                if other:
                    errs.append(f"대상은 {fund}인데 다른 펀드 이름({', '.join(other)})을 씀")
            for k in fx:
                v = str(b.get(k, ""))
                lim = 6 if k in ("bubble", "growth") else 5
                if len(re.findall(r"\d[\d,.]*", re.sub(r"\d{4}-\d{2}-\d{2}", "D", v))) > lim:   # 날짜는 숫자 하나로
                    errs.append(f"{k}: 숫자를 너무 많이 나열함 (최대 {lim}개, 핵심만)")
                if len(v) > (320 if k == "bubble" else 220):
                    errs.append(f"{k}: 너무 김")
        steps.append(f"{i}차 → " + ("통과" if not errs else " / ".join(errs)))
        if not errs:
            break
        extra = [{"role": "assistant", "content": raw},
                 {"role": "user", "content": "확인에 걸렸다. 고쳐서 JSON으로만:\n- " + "\n- ".join(errs)}]
    if errs or not b:
        return {}, steps
    return {k: {"text": str(b[k]).strip()} for k in fx}, steps


def refresh_all():
    c = load()
    for f in C.FUNDS:
        r = make(f)
        notes, steps = make_notes(whale_chart_facts(f), fund=f)
        r["charts"] = notes or (c.get(f) or {}).get("charts") or {}   # 이번에 못 만들면 어제 해설 유지
        r["chart_steps"] = steps
        c[f] = r
        print(f, r["ok"], r["steps"], "| 해설", steps)
    notes, steps = make_notes(home_chart_facts())
    c["_home"] = {"charts": notes or (c.get("_home") or {}).get("charts") or {}, "chart_steps": steps, "made": dt.datetime.now().strftime("%Y-%m-%d %H:%M")}
    print("home 해설", steps)
    CACHE.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    try:
        import market
        market.fetch()          # 시장 지도 저장본도 같이 갱신
    except Exception as e:
        print("시장 데이터 받기 실패:", type(e).__name__)
    refresh_all()
