"""
실습 2: 필드별 정확도 계산하기 (VLM 없이도 돌아간다)
정답본. 먼저 ../ex02_eval.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/06-multimodal/practice/solutions/ex02_eval.py)

할 일: TODO 1~2 를 채워 "필드별 정확도" 와 "4필드 모두 정답 비율" 을 계산한다.
       예측값은 03_pipeline_eval.py 를 돌렸다면 out/eval.json 에서, 없으면 아래 가짜 예측으로.
막히면: 90-extra/06-multimodal/03_pipeline_eval.py 의 [Layer2 필드별 정확도] 부분 참고
정답: 90-extra/06-multimodal/practice/solutions/ex02_eval.py
실행: python 90-extra/06-multimodal/practice/ex02_eval.py

예제와 같은 정의: 분모 = VLM 을 부른 장 수 (JSON 형식 오류로 fields 가 비어 있는 장도 포함, 그 장은 4필드 모두 오답),
  item_name 은 띄어쓰기 무시 비교. → out/eval.json 이 있으면 03 의 [Layer2 필드별 정확도] 와 같은 숫자가 나온다.

기대 결과 (정답본 실행 값)
  - out/eval.json(gemma3:4b, 1024px, VLM 호출 12장) 기준: order_id 100.0%, order_date 100.0%,
    total_amount 91.7%, item_name 66.7%, 모두 정답 66.7% (필드 평균 89.6%)  ← 03 실행 결과(eval.json summary)와 같음
  - eval.json 이 없으면 가짜 3건: order_id 66.7%, order_date 100.0%, total_amount 33.3%, item_name 100.0%, 모두 정답 33.3%
"""

from __future__ import annotations

import json
from pathlib import Path

CHAPTER = next(p for p in Path(__file__).resolve().parents if p.name == "06-multimodal")
OUT = CHAPTER / "out"
FIELDS = ["order_id", "order_date", "total_amount", "item_name"]

# 03 을 안 돌렸을 때 쓰는 가짜 (정답, 예측) 쌍. 금액에서 자주 틀린다고 가정
FAKE = [
    ({"order_id": "ORD-111111", "order_date": "2026-11-03", "total_amount": 39800, "item_name": "텀블러"},
     {"order_id": "ORD-111111", "order_date": "2026-11-03", "total_amount": 39800, "item_name": "텀블러"}),
    ({"order_id": "ORD-222222", "order_date": "2026-11-05", "total_amount": 12000, "item_name": "백팩"},
     {"order_id": "ORD-222222", "order_date": "2026-11-05", "total_amount": 15000, "item_name": "백팩"}),
    ({"order_id": "ORD-333333", "order_date": "2026-11-09", "total_amount": 54700, "item_name": "무선 마우스"},
     {"order_id": "ORD-333338", "order_date": "2026-11-09", "total_amount": 0, "item_name": "무선마우스"}),
]


def load_pairs() -> list[tuple[dict, dict]]:
    path = OUT / "eval.json"
    if not path.exists():
        print("(out/eval.json 이 없어 가짜 예측 3건으로 계산합니다)\n")
        return FAKE
    pairs = []
    for r in json.loads(path.read_text(encoding="utf-8"))["rows"]:
        if r["draft"]["vlm_called"]:
            pairs.append((r["answer"], r["draft"]["fields"] or {}))
    print(f"(out/eval.json 의 VLM 호출 {len(pairs)}건으로 계산합니다)\n")
    return pairs


def same(field: str, got, want) -> bool:
    if field == "item_name":  # 띄어쓰기 차이는 정답으로 (비교 규칙도 평가 설계의 일부)
        return got is not None and str(got).replace(" ", "") == str(want).replace(" ", "")
    return got == want


def main() -> None:
    pairs = load_pairs()

    # TODO 1: 필드별 정확도 dict 만들기. {필드: 맞힌 수 / 전체 수}
    #   힌트: sum(same(f, pred.get(f), truth[f]) for truth, pred in pairs) / len(pairs)
    field_acc: dict[str, float] | None = {
        f: sum(same(f, pred.get(f), truth[f]) for truth, pred in pairs) / len(pairs) for f in FIELDS
    }

    # TODO 2: 4개 필드가 "모두" 맞은 장의 비율
    all_ok: float | None = sum(
        all(same(f, pred.get(f), truth[f]) for f in FIELDS) for truth, pred in pairs
    ) / len(pairs)

    if field_acc is None or all_ok is None:
        print("TODO 1, 2 를 채우세요: 필드별 정확도와 4필드 모두 정답 비율")
        return
    for f, acc in field_acc.items():
        print(f"{f:<14}{acc:6.1%}  {'█' * int(acc * 20)}")
    print(f"{'모두 정답':<14}{all_ok:6.1%}")
    print(f"\n필드 평균 {sum(field_acc.values()) / len(field_acc):.1%} vs 모두 정답 {all_ok:.1%}")
    print("→ 필드 평균이 높아도 '한 장이 통째로 맞은 비율' 은 훨씬 낮을 수 있다. 업무에 필요한 건 보통 후자.")


if __name__ == "__main__":
    main()
