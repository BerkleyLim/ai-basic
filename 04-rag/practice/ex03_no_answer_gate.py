"""실습 3: "관련 문서 없음" 기준값을 데이터로 정하기

배경: 03_rag_answer.py 는 의미 검색 1등의 유사도가 MIN_SIMILARITY(0.55) 보다 낮으면 LLM 을 안 부른다.
      이 값은 감이 아니라 **관련 질문 / 무관한 질문의 점수 분포**를 보고 정해야 한다.
할 일: TODO 를 채우고 실행 → 두 그룹의 점수를 보고 기준값을 직접 골라 본다.
먼저: python 04-rag/02_ingest.py
정답본: solutions/ex03_no_answer_gate.py
실행: python 04-rag/practice/ex03_no_answer_gate.py
"""

import sys
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import DATABASE_URL  # noqa: E402
from retriever import vector_search  # noqa: E402

# TODO 1: 문서로 답할 수 있는 질문 5개 (sample_docs 내용 기준, 고객 말투로)
RELATED: list[str] = []

# TODO 2: 문서와 무관한 질문 5개 (날씨, 주식, 다른 회사 이야기 등)
UNRELATED: list[str] = []


def best_score(conn, question: str) -> float:
    # TODO 3: vector_search(conn, question, ["agent"], k=1) 의 1등 score 를 돌려준다 (결과 없으면 0.0)
    return 0.0


with psycopg.connect(DATABASE_URL) as conn:
    related = [best_score(conn, q) for q in RELATED]
    unrelated = [best_score(conn, q) for q in UNRELATED]

print("관련 질문  :", [round(s, 3) for s in related])
print("무관한 질문:", [round(s, 3) for s in unrelated])

# TODO 4: 관련 질문의 최저점과 무관한 질문의 최고점 사이에 기준값을 하나 정하고,
#   그 기준값으로 걸렀을 때 "관련인데 막힌 것(놓침)" 과 "무관한데 통과한 것(잘못 통과)" 개수를 출력
THRESHOLD = 0.0

# 생각해 보기: 놓침(정답이 있는데 "모릅니다")과 잘못 통과(엉뚱한 문서로 답 지어냄) 중 고객지원에선 뭐가 더 나쁠까?
#              (06 평가 단계의 정밀도/재현율과 같은 이야기)
