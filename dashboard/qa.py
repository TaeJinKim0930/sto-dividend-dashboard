# -*- coding: utf-8 -*-
"""투자설명서 묻고 답하기 에이전트 (BENJI 투자설명서, 로컬 LLM).

  1. 검색어 (LLM)    한국어 질문 → 투자설명서에 나올 영어 검색어
  2. 찾기 (코드)     투자설명서 원문 문장 중 검색어와 가장 맞는 문장 8개 (BM25)
  3. 답 (LLM)        그 문장만 보고 한국어로 답하고, 근거 문장 번호를 댐
  4. 확인 (코드)     근거 번호가 실제로 준 문장인지, 답 속 숫자가 근거 문장에 있는지 → 걸리면 이유를 알려 다시 (최대 3번)
LLM은 이 PC의 Ollama. 꺼져 있으면 미리 만들어 둔 예시 답(ask_examples.json)만 보여 준다.

    python dashboard/qa.py "배당은 언제 지급되나요?"     # 한 번 물어보기
    python dashboard/qa.py --examples                    # 예시 답 다시 만들기
"""
import json, math, re, sys, time, urllib.request
from collections import Counter
from functools import lru_cache
from pathlib import Path

DASH = Path(__file__).resolve().parent
DOC = DASH.parent / "검증" / "data" / "docs" / "benji_485bpos_2026-08-01.txt"
DOC_NAME = "Franklin Templeton BENJI 투자설명서 (SEC 485BPOS, 2026-08-01)"
EXAMPLES = DASH / "ask_examples.json"
OLLAMA = "http://localhost:11434"
MODEL = "phi4:14b"
TOP = 8
TRIES = 3
EXAMPLE_QS = ["배당은 언제 선언되고 언제 지급되나요?", "주말이나 공휴일에도 펀드가 운영되나요?",
              "운용 보수(비용)는 얼마인가요?", "배당은 현금으로 받나요, 재투자되나요?", "토큰 1개 가격은 얼마로 유지되나요?"]
STOP = set("the a an of and or to in on for by with is are be as at that this from it its any may will which".split())


def ollama_up():
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


@lru_cache(maxsize=1)
def corpus():
    text = re.sub(r"\s+", " ", DOC.read_text(encoding="utf-8", errors="replace"))
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text)]
    sents = list(dict.fromkeys(s for s in sents if 40 <= len(s) <= 700))   # 같은 문장 반복 제거
    toks = [words(s) for s in sents]
    df = Counter(w for t in toks for w in set(t))
    avg = sum(map(len, toks)) / len(toks)
    return sents, toks, df, avg


def words(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 1]


def search(keywords, k=TOP):
    sents, toks, df, avg = corpus()
    n = len(sents)
    q = [w for kw in keywords for w in words(kw)]
    scores = []
    for i, t in enumerate(toks):
        tf = Counter(t)
        sc = sum(math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5)) * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(t) / avg))
                 for w in set(q) if w in tf)
        if sc > 0:
            scores.append((sc, i))
    return [(i, sents[i]) for _, i in sorted(scores, reverse=True)[:k]]


def chat(system, user, extra=(), model=None):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}, *extra]
    req_body = {"model": model or MODEL, "messages": msgs, "stream": False, "format": "json", "options": {"temperature": 0.1}}
    if model and model.startswith("gemma4"):
        req_body["think"] = False      # gemma4는 생각 단계에서 답을 다 써 버려 본문이 비는 경우가 있음
    body = json.dumps(req_body).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["message"]["content"]


KW_SYS = """You turn a Korean question about a US money market fund prospectus into English search keywords.
Give ONLY words that would literally appear in the prospectus sentences that answer THIS question. Do not add general fund words.
Examples:
- 주말에도 운영하나요? -> {"keywords": ["weekends", "holidays", "closed", "NYSE", "business day", "open for business"]}
- 보수는 얼마인가요? -> {"keywords": ["management fees", "annual fund operating expenses", "expense", "waive", "reimburse"]}
- 배당은 언제 주나요? -> {"keywords": ["declare", "income dividends", "each day", "paid", "payable date", "monthly"]}
Answer JSON only: {"keywords": [...]} with 4 to 8 keywords."""

ANS_SYS = """너는 펀드 투자설명서 안내 도우미다. 아래 [문장]만 근거로 한국어로 답한다.
- 문장에 없는 내용은 지어내지 않는다. 답이 없으면 found를 false로 하고 "투자설명서의 해당 부분에서 찾지 못함"이라고 쓴다.
- 개조식 2~4줄. 각 줄은 "- "로 시작하고 명사형으로 끝낸다 ('~함', '~임', '~없음'). '~습니다', '~다'로 끝내지 않는다. 숫자는 문장에 있는 그대로 쓴다. 금융 용어는 우리말로 (business day=영업일, net asset value=순자산가치(NAV), shares=펀드 지분).
- 추측하지 않는다 ('시사한다', '~일 수 있다' 금지). 문장에 적힌 것만 말한다.
- 근거로 쓴 문장 번호를 evidence에 넣는다. 답 본문에는 문장 번호를 쓰지 않는다. 질문과 관계없는 내용은 넣지 않는다.
JSON으로만 답한다: {"answer": "...", "evidence": [번호, ...], "found": true}"""


def nums(s):
    return {n.lstrip("0") or "0" for n in re.findall(r"\d+(?:\.\d+)?", s.replace(",", ""))}


def ends_da(s):
    """줄(또는 ' · '로 이은 문장) 끝이 '~다'면 True → 개조식이 아님."""
    return any(re.search(r"다\.?\s*$", ln.strip()) for ln in re.split(r"\n| · ", s) if ln.strip())


def verify(raw, cand):
    try:
        b = json.loads(raw)
    except Exception:
        return None, ["JSON 형식이 아님"]
    if not isinstance(b, dict) or not isinstance(b.get("answer"), str):
        return None, ["answer(글자)·evidence(번호 목록)·found(참/거짓)가 있어야 함"]
    ev = b.get("evidence") or []
    try:
        ev = [int(x) for x in ev]
    except Exception:
        return None, ["evidence는 문장 번호(숫자) 목록이어야 함"]
    errs = []
    bad = [x for x in ev if x not in cand]
    if bad:
        errs.append(f"준 적 없는 문장 번호: {bad}")
    found = bool(b.get("found", True))
    if found and not ev:
        errs.append("답했으면 근거 문장 번호가 있어야 함")
    src = " ".join(cand[x] for x in ev if x in cand)
    extra = sorted(n for n in nums(b["answer"]) if n not in nums(src) and not (n.isdigit() and int(n) <= 10))
    if found and extra:
        errs.append(f"근거 문장에 없는 숫자: {', '.join(extra)}")
    if "찾지 못" in b["answer"]:
        found = False
    if ends_da(b["answer"]):
        errs.append("'~습니다' 말투 금지 → \"- \"로 시작하는 개조식 명사형 줄로")
    b["evidence"], b["found"] = [x for x in ev if x in cand], found
    return b, errs


def ask(question, log=lambda s: None):
    t0, steps = time.time(), []
    kw = json.loads(chat(KW_SYS, question)).get("keywords", [])
    kw = [str(k) for k in kw][:8]
    steps.append(f"검색어: {', '.join(kw)}")
    log(steps[-1])
    hits = search(kw)
    cand = {n + 1: s for n, (_, s) in enumerate(hits)}
    steps.append(f"투자설명서에서 관련 문장 {len(cand)}개 찾음")
    log(steps[-1])
    user = f"[질문] {question}\n\n[문장]\n" + "\n".join(f"{k}. {v}" for k, v in cand.items())
    extra, b = [], None
    for i in range(1, TRIES + 1):
        raw = chat(ANS_SYS, user, extra)
        b, errs = verify(raw, cand)
        steps.append(f"{i}차 답 → " + ("근거 확인 통과" if not errs else "걸림: " + " / ".join(errs)))
        log(steps[-1])
        if not errs:
            break
        extra = [{"role": "assistant", "content": raw}, {"role": "user", "content": "확인에 걸렸다. 고쳐서 JSON으로만 다시:\n- " + "\n- ".join(errs)}]
    ok = b is not None and not errs
    return {"question": question, "answer": b["answer"] if b else "", "found": bool(b and b["found"]), "ok": ok,
            "evidence": [cand[x] for x in (b["evidence"] if b else [])], "candidates": list(cand.values()),
            "steps": steps, "tries": i, "seconds": round(time.time() - t0, 1), "model": MODEL}


def load_examples():
    try:
        return json.loads(EXAMPLES.read_text(encoding="utf-8"))
    except Exception:
        return {}


if __name__ == "__main__":
    if sys.argv[1:] == ["--examples"]:
        out = {}
        for q in EXAMPLE_QS:
            r = ask(q, print)
            print(q, "→", r["answer"], r["ok"], r["seconds"], "\n")
            out[q] = r
        EXAMPLES.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        print(json.dumps(ask(" ".join(sys.argv[1:]) or EXAMPLE_QS[0], print), ensure_ascii=False, indent=1))
