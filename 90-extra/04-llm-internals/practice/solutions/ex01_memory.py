"""실습 04-1: 가중치 · KV 캐시 메모리 공식을 직접 채우고 용량 질문에 답하기
정답본. 먼저 ../ex01_memory.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/04-llm-internals/practice/solutions/ex01_memory.py)

할 일: TODO 3곳을 채운다.
막히면: 90-extra/04-llm-internals/01_memory_calc.py 의 weight_gib(), kv_bytes_per_token(), fits() 참고
정답: 90-extra/04-llm-internals/practice/solutions/ex01_memory.py
실행: python 90-extra/04-llm-internals/practice/ex01_memory.py

문제: "우리 서버 L40S 48GB 한 장에 8B 모델을 FP16 으로 띄우고, 컨텍스트 8k(8192 토큰)로 열면
       모든 사용자가 컨텍스트를 꽉 채운다고 할 때(최악) 동시에 몇 명까지 받을 수 있나?"
조건: GPU 의 90% 만 사용 (vLLM --gpu-memory-utilization 0.9), 런타임 여유분 2GB, KV 캐시는 FP16(2바이트)
8B급 구조(대략값): 32층, KV 헤드 8, 헤드 차원 128, 파라미터 80억 개

예제와 같은 설정: 01_memory_calc.py 의 MODELS["8B"], GPU_MEMORY_UTILIZATION 0.9, RUNTIME_OVERHEAD_GIB 2.0, KV_BYTES 2.
  → 답이 01_memory_calc.py 4번 표의 '8B FP16 / 8k / 48GB' 칸과 같아야 한다.

기대 결과 (정답본 실행 값)
  - 가중치 14.9 GB, KV 캐시 128 KiB/토큰, 1.00 GB/요청(8k), KV 예산 26.3 GB
  - 답: 동시 26명  (01_memory_calc.py 4번 표 '8B FP16 8k 48GB' = 26 과 같음)
"""

import sys

GiB = 2 ** 30
PARAMS = 8.0e9
LAYERS, KV_HEADS, HEAD_DIM = 32, 8, 128
GPU_GB, UTIL, OVERHEAD_GB = 48, 0.90, 2.0
CTX = 8192


def weight_gib(params: float, bits: float):
    # TODO 1: 가중치 메모리(GiB) = 파라미터 수 × (비트 / 8) 바이트 ÷ GiB
    return params * bits / 8 / GiB


def kv_bytes_per_token(layers: int, kv_heads: int, head_dim: int, kv_bytes: int = 2):
    # TODO 2: 토큰 1개당 KV 캐시 바이트 = 2(K,V) × 레이어 × KV 헤드 × 헤드 차원 × 바이트
    return 2 * layers * kv_heads * head_dim * kv_bytes


w = weight_gib(PARAMS, 16)
per_token = kv_bytes_per_token(LAYERS, KV_HEADS, HEAD_DIM)
if w is None or per_token is None:
    print("TODO 1, 2 를 채우세요: weight_gib(), kv_bytes_per_token()")
    sys.exit(0)

print(f"가중치 (FP16)        : {w:.1f} GB   ← 약 14.9 가 나와야 한다")
print(f"KV 캐시 / 토큰       : {per_token / 1024:.0f} KiB  ← 128 이 나와야 한다")
per_request = per_token * CTX / GiB
print(f"KV 캐시 / 요청(8k)   : {per_request:.2f} GB")

kv_budget = GPU_GB * UTIL - w - OVERHEAD_GB
print(f"KV 캐시에 쓸 수 있는 양: {kv_budget:.1f} GB")

# TODO 3: 최대 동시 요청 수 = KV 예산 ÷ 요청 1개 KV (정수로 내림. 힌트: int(a // b))
max_users = int(kv_budget // per_request)
if max_users is None:
    print("TODO 3 을 채우세요: 최대 동시 요청 수")
    sys.exit(0)

print(f"\n답: 8k 컨텍스트를 꽉 채운 요청 기준 동시 {max_users}명")
print("생각해 볼 것:")
print("  1) 실제 문의는 평균 2k 토큰 정도라면? (vLLM 은 PagedAttention 으로 쓰는 만큼만 잡는다)")
print("  2) INT8(8bit) 가중치로 바꾸면 몇 명이 되나? weight_gib(PARAMS, 8) 로 다시 계산")
print("  3) --max-model-len 을 32768 로 올리면? CTX 를 바꿔 보기")
