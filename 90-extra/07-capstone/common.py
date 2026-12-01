"""
07 장 공통 설정 (Spring 으로 치면 @Configuration + 테스트 Fixture)

세 방법(ML, LLM, 하이브리드)을 공정하게 비교하려면 **같은 정답지**를 써야 한다.
- load_split(): 문의 600건 → 학습 480 / 테스트 120 (카테고리 비율 유지, seed 고정 → 언제 돌려도 같은 120건)
- NEW_PHRASES : 템플릿에 없는 '새 표현' 15건. 학습 데이터와 말투가 다른 실제 문의를 흉내 낸다.

직접 실행하지 않는다. 01~03 예제와 practice/ 가 import 해서 쓴다.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

CHAPTER = Path(__file__).resolve().parent
OUT = CHAPTER / "out"
ML_RESULTS = OUT / "ml_results.json"
LLM_RESULTS = OUT / "llm_results.json"
sys.path.insert(0, str(CHAPTER.parent))  # 90-extra/ → sample_data import

from sample_data import CATEGORIES, make_tickets  # noqa: E402,F401

SEED = 42
TEST_SIZE = 120

# 템플릿 문장과 단어를 일부러 다르게 쓴 문의 (정답 = 고객이 원하는 최종 행동)
NEW_PHRASES = [
    ("마음이 바뀌어서 결제한 돈 돌려받고 싶어요", "환불"),
    ("같은 상품이 두 번 결제됐어요 하나는 없던 걸로 해주세요", "환불"),
    ("구독 해지하고 남은 기간 금액 돌려주세요", "환불"),
    ("택배 기사님이 연락도 없고 물건이 안 와요", "배송"),
    ("주문한 거 지금 어디쯤 오고 있나요", "배송"),
    ("받는 사람 주소를 회사로 바꾸고 싶어요", "배송"),
    ("입어 보니 작아서 한 치수 큰 걸로 다시 받고 싶어요", "교환"),
    ("검정 말고 흰색으로 바꿔서 보내주실 수 있나요", "교환"),
    ("포장 뜯었더니 금이 가 있어요 새 제품으로 보내주세요", "교환"),
    ("가입할 때 쓴 이메일 주소를 바꾸고 싶어요", "계정"),
    ("인증 문자가 안 와서 접속을 못 해요", "계정"),
    ("다른 사람이 내 아이디로 접속한 것 같아요", "계정"),
    ("포인트 유효기간이 언제까지예요", "기타"),
    ("회사 이름으로 세금계산서 받을 수 있나요", "기타"),
    ("선물 포장 서비스 되나요", "기타"),
]


def load_split() -> tuple[pd.DataFrame, pd.DataFrame]:
    """학습 480 / 테스트 120. stratify = 카테고리 비율을 학습·테스트에 똑같이 나눈다."""
    from sklearn.model_selection import train_test_split

    df = make_tickets(n=600)
    train, test = train_test_split(df, test_size=TEST_SIZE, stratify=df["category"], random_state=SEED)
    return train.reset_index(drop=True), test.reset_index(drop=True)


def novel_frame() -> pd.DataFrame:
    return pd.DataFrame(
        [(f"N{i + 1:02d}", t, c, 0) for i, (t, c) in enumerate(NEW_PHRASES)],
        columns=["ticket_id", "text", "category", "ambiguous"],
    )


def save_json(path: Path, data: dict) -> None:
    OUT.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_json(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def scores(y_true: list[str], y_pred: list[str]) -> dict:
    """정확도, 매크로 F1(카테고리마다 F1 을 내고 단순 평균 → 작은 카테고리도 똑같이 중요), 카테고리별 재현율."""
    from sklearn.metrics import accuracy_score, f1_score, recall_score

    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "macro_f1": f1_score(y_true, y_pred, labels=CATEGORIES, average="macro", zero_division=0),
        "recall_by_class": dict(zip(CATEGORIES, recall_score(y_true, y_pred, labels=CATEGORIES, average=None,
                                                             zero_division=0).round(3).tolist())),
    }
