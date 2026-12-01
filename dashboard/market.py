# -*- coding: utf-8 -*-
"""토큰화 국채·MMF 시장 지도용 데이터 (CoinGecko 공개 API, 키 없음).

화면이 열릴 때 3시간에 한 번 받아 오고, 받은 결과는 market_snapshot.json에 남긴다(인터넷이 안 되면 이것을 씀).
market_history.json에는 날짜별 규모를 쌓아 7일 변화를 계산한다.
    python dashboard/market.py      # 한 번 받아서 저장 (매일 푸시 때 실행)
"""
import datetime as dt, json, urllib.request
from pathlib import Path

DASH = Path(__file__).resolve().parent
SNAP = DASH / "market_snapshot.json"
HIST = DASH / "market_history.json"
URL = "https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&per_page=50&ids="

# (CoinGecko id, 화면 이름, 운용사, 종류)
TOKENS = [
    ("blackrock-usd-institutional-digital-liquidity-fund", "BUIDL", "BlackRock", "미 국채 MMF"),
    ("franklin-templeton-benji", "BENJI", "Franklin Templeton", "미 국채 MMF"),
    ("ondo-us-dollar-yield", "USDY", "Ondo", "미 국채 담보 수익 토큰"),
    ("hashnote-usyc", "USYC", "Circle(Hashnote)", "미 국채 펀드"),
    ("superstate-short-duration-us-government-securities-fund-ustb", "USTB", "Superstate·Invesco", "미 단기 국채 펀드"),
    ("ousg", "OUSG", "Ondo", "미 단기 국채 펀드"),
    ("eutbl", "EUTBL", "Spiko", "유로 국채 MMF"),
    ("spiko-us-t-bills-money-market-fund", "USTBL", "Spiko", "미 국채 MMF"),
    ("theo-short-duration-us-treasury-fund", "thBILL", "Theo", "미 단기 국채 펀드"),
    ("vaneck-treasury-fund", "VBILL", "VanEck", "미 국채 펀드"),
    ("midas-mtbill", "mTBILL", "Midas", "미 국채 토큰"),
    ("sygnum-fiusd-liquidity-fund", "FIUSD", "Sygnum", "달러 MMF"),
    ("fidelity-usd-digital-liquidity-fund-acc", "FILQ", "Fidelity", "달러 MMF"),
    ("fidelity-digital-interest-token", "FDIT", "Fidelity", "미 국채 펀드"),
    ("janus-henderson-anemoy-treasury-fund", "JTRSY", "Janus Henderson", "미 국채 펀드"),
    ("ubs_umint_eth", "uMINT", "UBS", "달러 MMF"),
    ("spiko-uk-t-bills-money-market-fund", "UKTBL", "Spiko", "영국 국채 MMF"),
]
OURS = {"BUIDL", "BENJI"}
TRADITIONAL = {"BlackRock", "Franklin Templeton", "VanEck", "Fidelity", "Janus Henderson", "UBS"}   # 전통 자산운용사


def fetch():
    req = urllib.request.Request(URL + ",".join(t[0] for t in TOKENS), headers={"User-Agent": "sto-dashboard/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        raw = json.loads(r.read())
    meta = {t[0]: t[1:] for t in TOKENS}
    rows = []
    for x in raw:
        if x["id"] not in meta:
            continue
        name, issuer, kind = meta[x["id"]]
        rows.append({"id": x["id"], "name": name, "issuer": issuer, "kind": kind, "mcap": x.get("market_cap") or 0,
                     "chg24h": x.get("market_cap_change_percentage_24h"), "updated": x.get("last_updated")})
    snap = {"fetched": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "rows": rows}
    try:
        SNAP.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
        hist = json.loads(HIST.read_text(encoding="utf-8")) if HIST.exists() else {}
        hist[dt.date.today().isoformat()] = {r["name"]: r["mcap"] for r in rows if r["mcap"]}
        HIST.write_text(json.dumps(dict(sorted(hist.items())[-60:]), ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass   # 읽기 전용 배포 환경이면 저장만 건너뜀
    return snap


def load(live=True):
    """(snapshot, 출처 설명). 받아 오기에 실패하면 저장된 것을 쓴다."""
    if live:
        try:
            return fetch(), "실시간"
        except Exception:
            pass
    try:
        return json.loads(SNAP.read_text(encoding="utf-8")), "저장본"
    except Exception:
        return {"fetched": None, "rows": []}, "없음"


def change7d():
    """market_history.json에 7일 이상 쌓였으면 이름별 7일 규모 변화(%)."""
    try:
        hist = json.loads(HIST.read_text(encoding="utf-8"))
    except Exception:
        return {}
    days = sorted(hist)
    if len(days) < 2:
        return {}
    last = dt.date.fromisoformat(days[-1])
    base = [d for d in days if dt.date.fromisoformat(d) <= last - dt.timedelta(days=7)]
    if not base:
        return {}
    a, b = hist[base[-1]], hist[days[-1]]
    return {k: (b[k] / a[k] - 1) * 100 for k in b if a.get(k)}


if __name__ == "__main__":
    s = fetch()
    for r in sorted(s["rows"], key=lambda r: -r["mcap"]):
        print(f"{r['name']:8} ${r['mcap'] / 1e6:,.0f}M  24h {r['chg24h']}")
