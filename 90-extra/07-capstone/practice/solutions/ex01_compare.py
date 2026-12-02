"""실습 1: 비교 지표 계산 + 하이브리드 임계값 고르기
정답본. 먼저 ../ex01_compare.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/07-capstone/practice/solutions/ex01_compare.py)

할 일: 01·02 가 저장한 결과 파일로
  1) 정확도를 직접 계산하고 (sklearn 없이)
  2) "ML 확신도 < 임계값 이면 LLM 결과를 쓴다" 하이브리드 예측을 만들어
  3) 임계값별 LLM 호출 비율과 정확도를 표로 출력한다.
준비: python 90-extra/07-capstone/01_ml_baseline.py && python 90-extra/07-capstone/02_llm_classify.py
막히면: 90-extra/07-capstone/03_hybrid_report.py 의 '2. 하이브리드 시뮬레이션' 참고
정답: 90-extra/07-capstone/practice/solutions/ex01_compare.py
실행: python 90-extra/07-capstone/practice/ex01_compare.py
(LLM 을 다시 부르지 않는다. 01·02 가 저장한 out/ml_results.json, out/llm_results.json 만 읽는다)

예제와 같은 정의: 확신도(confidence) < 임계값 이면 LLM, 임계값 목록 0.0~0.95, LLM 결과가 있는 건만 비교.
  → PART="novel" 표가 03_hybrid_report.py 하이브리드 표의 '새 표현' 열, "test" 로 바꾸면 '테스트' 열과 같다.

기대 결과 (정답본 실행 값, 저장된 out/ 결과 기준)
  - [novel] ML 단독 40.0%, LLM 단독 93.3% (15건)
  - 임계값 0.5 → LLM 호출 40.0% / 정확도 60.0%, 0.7 → 80.0% / 86.7%, 0.8 → 93.3% / 93.3%
    (03_hybrid_report.py 하이브리드 표의 '새 표현' 열과 같음. 권고 임계값도 0.8)
"""

import sys
from pathlib import Path

CHAPTER = next(p for p in Path(__file__).resolve().parents if p.name == "07-capstone")
sys.path.insert(0, str(CHAPTER))  # 07 장 폴더 → common import

from common import LLM_RESULTS, ML_RESULTS, load_json  # noqa: E402

ml, llm = load_json(ML_RESULTS), load_json(LLM_RESULTS)
if ml is None or llm is None:
    print("결과 파일이 없습니다. 01_ml_baseline.py 와 02_llm_classify.py 를 먼저 실행하세요.")
    sys.exit(0)

PART = "novel"   # "test" 로 바꾸면 테스트 셋으로. 새 표현(novel)이 차이가 더 잘 보인다
llm_by_id = {str(r["ticket_id"]): r for r in llm[PART]}
items = [r for r in ml[PART] if str(r["ticket_id"]) in llm_by_id]
labels = [r["label"] for r in items]


def accuracy(y_true: list[str], y_pred: list[str]) -> float | None:
    # TODO 1: 맞힌 개수 / 전체 개수 (힌트: sum(a == b for a, b in zip(...)))
    return sum(a == b for a, b in zip(y_true, y_pred)) / len(y_true)


def hybrid_predict(threshold: float) -> tuple[list[str], float]:
    """ML 확신도(confidence)가 threshold 보다 낮으면 LLM 예측, 아니면 ML 예측. (예측 목록, LLM 호출 비율)"""
    preds, calls = [], 0
    for r in items:
        llm_pred = llm_by_id[str(r["ticket_id"])]["pred"]
        # TODO 2: 확신도가 낮으면 llm_pred 를 쓰고 calls 를 1 늘린다. 아니면 r["pred"] (ML 예측)
        if r["confidence"] < threshold:
            pred = llm_pred
            calls += 1
        else:
            pred = r["pred"]
        preds.append(pred)
    return preds, calls / len(items)


if accuracy(["a"], ["a"]) is None:
    print("TODO 1 을 채우세요 (accuracy).")
    sys.exit(0)
print(f"[{PART}] ML 단독 {accuracy(labels, [r['pred'] for r in items]):.1%}   "
      f"LLM 단독 {accuracy(labels, [llm_by_id[str(r['ticket_id'])]['pred'] for r in items]):.1%}   ({len(items)}건)")

if hybrid_predict(0.5)[0][0] is None:
    print("TODO 2 를 채우세요 (hybrid_predict).")
    sys.exit(0)
print(f"{'임계값':>6}  {'LLM 호출':>8}  {'정확도':>6}")
for t in [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]:
    preds, ratio = hybrid_predict(t)
    print(f"{t:>6.2f}  {ratio:>8.1%}  {accuracy(labels, preds):>6.1%}")

# TODO 3 (생각): 위 표에서 어떤 임계값을 고를까? 기준을 한 줄로 적어 보자.
#   예) "LLM 호출 30% 이하에서 정확도가 가장 높은 값" → 왜 30% 인가? (GPU 공유, 챗봇 지연 SLO)
#   정답 예) 0.8 — 새 표현 정확도가 최고(93.3%)인 임계값 중 LLM 호출이 가장 적다. 테스트 셋에선 LLM 호출 0.8% 뿐
#            (03_hybrid_report.py 의 권고 규칙과 같음). GPU 여유가 적으면 0.7 (새 표현 86.7%) 도 후보.
print("\n확인: 03_hybrid_report.py 의 하이브리드 표와 숫자가 같아야 한다.")
