# -*- coding: utf-8 -*-
"""담당자용: AI 감사 관제실 (GPU PC의 관제실 서버를 끼워 보여 줌)."""
import sys as _sys, pathlib as _pl
_sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1]))   # dashboard/ (common.py, qa.py)
from common import *

st.title("AI 감사 관제실")
# ---------------- 8. AI 감사 관제실 ----------------
# 에이전트 관제실은 GPU PC에서 도는 별도 서버(agent/console_api.py, 포트 8700)라서 화면을 통째로 끼운다.
# 주소 후보: 환경변수 AUDIT_CONSOLE_URL → 외부 접속 스크립트가 적어 둔 dashboard/.console_url(터널 주소) → 이 PC.
# 화면은 보는 사람 브라우저가 직접 여므로, 다른 기기에서 볼 때는 터널 주소가 잡혀 있어야 한다.
def console_address():
    note = DASH / ".console_url"
    cands = [os.environ.get("AUDIT_CONSOLE_URL"), note.read_text(encoding="utf-8-sig").strip() if note.exists() else None,
             "http://localhost:8700"]
    for url in [c.rstrip("/") for c in cands if c]:
        try:
            with urllib.request.urlopen(url + "/agent/health", timeout=3) as r:
                if r.status == 200:
                    return url, True
        except Exception:
            pass
    return "http://localhost:8700", False


if True:
    guide("AI 에이전트 조사·결재 과정", "'조사 시작' → 에이전트 이동 순서 → 결재란")
    console_url, console_up = console_address()
    st.markdown("- 에이전트 6개(총괄·문서 분석·조사·검증·감사·보고)와 담당자의 BENJI 배당 기록 조사\n"
                "- **조사 시작** → 에이전트 작업 흐름을 지도에 표시 → 검증·감사 통과 건만 보고서와 함께 결재란으로\n"
                "- LLM: 이 PC의 GPU(Ollama)에서 실행")
    if console_up:
        st.caption(f"관제실 화면: {console_url} · [새 창으로 크게 보기]({console_url})")
        st.iframe(console_url, height=960)
    else:
        st.info(f"관제실 서버({console_url}) 연결 안 됨 · GPU PC에서 Langfuse(docker)와 관제실 서버 실행 후 재접속 필요 · "
                "다른 기기·클라우드 배포본은 GPU PC의 외부 접속 스크립트(share.ps1) 실행 시에만 표시")
