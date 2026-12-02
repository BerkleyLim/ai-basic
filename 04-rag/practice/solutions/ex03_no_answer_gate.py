"""[정답] 실습 3: "관련 문서 없음" 기준값을 데이터로 정하기

배경: 03_rag_answer.py 는 의미 검색 1등의 유사도가 MIN_SIMILARITY(0.55) 보다 낮으면 LLM 을 안 부른다.
      이 값은 감이 아니라 **관련 질문 / 무관한 질문의 점수 분포**를 보고 정해야 한다.
정답본: 질문 예시와 기준값 계산 (정답은 하나가 아니다)
할 일: TODO 를 채우고 실행 → 두 그룹의 점수를 보고 기준값을 직접 골라 본다.
먼저: python 04-rag/02_ingest.py
정답본: solutions/ex03_no_answer_gate.py
실행: python 04-rag/practice/solutions/ex03_no_answer_gate.py
"""

import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common import DATABASE_URL  # noqa: E402
from retriever import vector_search  # noqa: E402

# TODO 1: 문서로 답할 수 있는 질문 5개 (sample_docs 내용 기준, 고객 말투로)
RELATED: list[str] = [
    "물건 받은 지 사흘 됐는데 반품돼요?",
    "주문 금액이 얼마 넘어야 배송비 안 내요?",
    "비밀번호 틀려서 계정이 잠겼어요",
    "카드로 낸 돈 언제 돌아와요?",
    "택배 어디쯤인지 어떻게 봐요?",
]

# TODO 2: 문서와 무관한 질문 5개 (날씨, 주식, 다른 회사 이야기 등)
UNRELATED: list[str] = [
    "내일 서울 날씨 어때요?",
    "요즘 어떤 주식 사면 좋을까요?",
    "파이썬 리스트 정렬하는 법 알려줘",
    "점심 메뉴 추천해 줘",
    "다른 쇼핑몰은 배송 며칠 걸려요?",
]


def best_score(conn, question: str) -> float:
    hits = vector_search(conn, question, ["agent"], k=1)
    return hits[0].score if hits else 0.0


with psycopg.connect(DATABASE_URL) as conn:
    related = [best_score(conn, q) for q in RELATED]
    unrelated = [best_score(conn, q) for q in UNRELATED]

print("관련 질문  :", [round(s, 3) for s in related])
print("무관한 질문:", [round(s, 3) for s in unrelated])

# TODO 4: 관련 질문의 최저점과 무관한 질문의 최고점 사이에 기준값을 하나 정하고,
#   그 기준값으로 걸렀을 때 "관련인데 막힌 것(놓침)" 과 "무관한데 통과한 것(잘못 통과)" 개수를 출력
THRESHOLD = (min(related) + max(unrelated)) / 2 if related and unrelated else 0.55
missed = sum(s < THRESHOLD for s in related)
passed_wrong = sum(s >= THRESHOLD for s in unrelated)
print(f"기준값 {THRESHOLD:.3f} → 놓침 {missed}/{len(related)}, 잘못 통과 {passed_wrong}/{len(unrelated)}")
print(f"(관련 최저 {min(related):.3f} / 무관 최고 {max(unrelated):.3f} — 두 값이 겹치면 기준값 하나로 완벽히 못 가른다)")

# 생각해 보기: 놓침(정답이 있는데 "모릅니다")과 잘못 통과(엉뚱한 문서로 답 지어냄) 중 고객지원에선 뭐가 더 나쁠까?
#              (06 평가 단계의 정밀도/재현율과 같은 이야기)
