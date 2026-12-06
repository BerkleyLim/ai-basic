"""
01. 임베딩 — 문장을 숫자 배열(벡터)로 바꾸기 (자체 임베딩 모델 bge-m3)

배우는 것
- 임베딩 = 문장 → 고정 길이 숫자 배열. bge-m3 는 어떤 문장이든 **1024개 숫자**가 된다.
- 임베딩 모델은 채팅 LLM(qwen2.5) 과 **다른 모델**이다. 답을 만들지 않고 "의미 좌표" 만 준다.
- 여러 문장을 한 번에 보내면(배치) 훨씬 빠르다 → 문서 적재할 때 중요.

준비: ollama pull bge-m3  (약 1.2GB, MIT 라이선스, 한국어 지원)
실행: python 03-embedding-vectordb/01_embedding.py
"""

import time

from common import EMBEDDING_MODEL, embed

sentences = [
    "환불은 언제까지 되나요?",
    "돈 돌려받으려면 며칠 안에 말해야 돼요?",
    "배송은 얼마나 걸리나요?",
]

# 1. 한 문장
started = time.perf_counter()
[vector] = embed([sentences[0]])
print(f"모델: {EMBEDDING_MODEL}")
print(f"문장: {sentences[0]}")
print(f"차원(숫자 개수): {len(vector)}")
print(f"앞 5개: {[round(x, 4) for x in vector[:5]]} ...")
print(f"걸린 시간: {time.perf_counter() - started:.2f}s  (첫 호출은 모델 로딩 포함)\n")

# 2. 여러 문장을 한 번에 (배치)
started = time.perf_counter()
vectors = embed(sentences)
print(f"{len(sentences)}문장 배치: {time.perf_counter() - started:.2f}s, 각 {len(vectors[0])}차원")

# 3. 벡터의 길이(크기) — bge-m3 는 길이가 1 로 맞춰져 나온다(정규화) → 코사인 유사도 = 내적
norm = sum(x * x for x in vectors[0]) ** 0.5
print(f"벡터 길이(norm): {norm:.4f}  (1 이면 정규화된 벡터)")
