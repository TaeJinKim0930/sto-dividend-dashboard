<!-- 생성: 2026-12-25 08:04 | harness v2.2 | dry_run=False | 모델: phi4:14b | 입력에 없는 숫자: 없음 | 단정·당위 표현: 없음 | 작성 2회 (피드백 재시도: 1회차 표현 ['선언되어야 하', '않아야 합', '않아야 한']) -->
# BENJI 배당 점검 리포트

> 판정은 파이썬 규칙이 내렸다. 요약과 '검토가 필요한 이유'만 로컬 LLM(phi4:14b)이 썼다.
> LLM 문장 검사 — 입력에 없는 숫자: 없음 / 단정·당위 표현: 없음 / 작성 2회 (피드백 재시도: 1회차 표현 ['선언되어야 하', '않아야 합', '않아야 한'])

## 요약

BENJI의 배당 선언일에 관한 점검 결과, 검토 필요 항목이 하나 있습니다. 문서는 배당이 NYSE와 FRBNY가 열린 날에 선언되며, 주말에는 선언되지 않는다고 명시하고 있습니다. 그러나 온체인 데이터에서는 주말 지급이 27.4%로 관측되었습니다. 이는 업그레이드 전 0.0%에서 업그레이드 후 27.4%로 증가한 것입니다.

## 검토가 필요한 항목

### 배당 선언일 (주말·휴일 포함 여부)

- **문서 원문:** "The Fund intends to declare income dividends from its net investment income each day when it makes its final net asset value (NAV) calculation. / Distributions The Fund intends to declare income dividends from its net investment income each day when it makes its final net asset value calculation and reinvests them daily. / The Fund is open for business and calculates its NAV every day on which both the New York Stock Exchange (NYSE) and the Federal Reserve Bank of New York (FRBNY) are open for business. / Both the NYSE and FRBNY are also closed on weekends and may be closed because of an emergency or other unanticipated event."
- **온체인 관측:** 업그레이드(2025-05-23) 전 주말 지급 0.0% (125회) -> 후 27.4% (565회)
- **판정 규칙:** 문서: 배당은 NAV 계산일에 선언 + NAV는 NYSE·FRBNY가 여는 날에만 계산 + 주말 휴장 → 주말 선언 없음이 기대됨. 온체인 주말 지급 > 0 → 검토 필요
- **검토가 필요한 이유:** 문서는 배당이 NYSE와 FRBNY가 열린 날에 선언되며, 주말에는 선언되지 않는다고 명시하고 있습니다. 그러나 온체인 데이터에서는 업그레이드 전 0.0%에서 업그레이드 후 27.4%로 주말 지급이 관측되었습니다. 이는 문서의 기대와 차이가 있으므로 사람의 검토가 필요합니다.

## 문서와 일치하는 항목

- **배당 지급 형태:** 문서 "Your income dividends and capital gain distributions will be automatically reinvested in additional shares at NAV on the payable date, which has the effect of compounding of dividends. Your income dividends and capital gain distributions will be automatically reinvested in additional shares at net asset value on the payable date, which has the effect of compounding of dividends." / 온체인 배당 691회 모두 신규 토큰 발행(mint)

## 온체인으로 확인할 수 없는 항목

- **보수:** 문서 "The investment manager has agreed to waive fees and/or reimburse operating expenses (excluding certain non-routine expenses or costs, such as those relating to litigation, indemnification, reorganizations and liquidations) for the Fund so that the ratio of total annual fund operating expenses will not exceed 0.20% until July 31, 2027." — 온체인 데이터로 확인할 수 없는 항목
- **목표 주가:** 문서 "The Fund also tries to maintain a stable $1.00 share price. The Fund uses the amortized cost method of valuation to seek to maintain a stable $1.00 share price and does not currently intend to impose liquidity fees on Fund redemptions." — 온체인 데이터로 확인할 수 없는 항목

## 데이터의 한계

- 블록체인: Ethereum만. 다른 체인에 발행된 물량과 장부 밖 보유분은 포함하지 않는다
- 배당 기록 기간: 2024-11-20 ~ 2026-12-23 (배당 691회)
- 문서: SEC EDGAR 485BPOS, 2026-08-01
- '검토 필요'는 위반 판단이 아니라 사람이 확인할 지점이라는 뜻이다
