"""
04-01. GPU 메모리 계산기 — 가중치 + KV 캐시 + 여유분

배우는 것
- 가중치 메모리 = 파라미터 수 × 바이트 (FP16 = 2, INT8 = 1, 4bit = 0.5)
- KV 캐시 메모리 = 2(K,V) × 레이어 수 × KV 헤드 수 × 헤드 차원 × 토큰 수 × 바이트
  (토큰 수 = 컨텍스트 길이 × 동시 요청 수)
- "이 GPU 에 이 모델을 몇 명까지 받을 수 있나" 를 숫자로 답하는 함수 fits()

주의: 아래 모델 구조값은 **대략값**이다 (공개된 7B/8B/70B급 모델의 대표 구조).
      실제 운영 모델은 반드시 그 모델의 config.json 에서 확인한다:
      num_hidden_layers, hidden_size, num_attention_heads, num_key_value_heads, (head_dim = hidden_size / num_attention_heads)
단위: 1 GiB = 2^30 바이트 (nvidia-smi 가 보여주는 단위와 같은 계열). 이 문서에서 "GB" 라고 쓰면 GiB 다.

준비: conda activate ai-basic
실행: python 90-extra/04-llm-internals/01_memory_calc.py
"""

from dataclasses import dataclass

GiB = 2 ** 30


@dataclass(frozen=True)
class ModelSpec:
    name: str
    params_b: float      # 파라미터 수 (십억 개)
    layers: int          # num_hidden_layers
    hidden: int          # hidden_size
    q_heads: int         # num_attention_heads
    kv_heads: int        # num_key_value_heads (GQA: q_heads 보다 적다)
    head_dim: int        # hidden / q_heads


# 대략값. 실제는 모델 config.json 을 확인!
MODELS = {
    "7B": ModelSpec("7B급", 7.6, layers=28, hidden=3584, q_heads=28, kv_heads=4, head_dim=128),
    "8B": ModelSpec("8B급", 8.0, layers=32, hidden=4096, q_heads=32, kv_heads=8, head_dim=128),
    "70B": ModelSpec("70B급", 70.6, layers=80, hidden=8192, q_heads=64, kv_heads=8, head_dim=128),
}

GPU_MEMORY_UTILIZATION = 0.90   # vLLM --gpu-memory-utilization 기본값: GPU 의 90% 까지만 쓴다
RUNTIME_OVERHEAD_GIB = 2.0      # CUDA 컨텍스트, 활성값(activation) 임시 버퍼 등. 가정값 (실제는 기동 로그로 확인)
KV_BYTES = 2                    # KV 캐시는 보통 FP16/BF16 (가중치를 4bit 로 줄여도 KV 는 그대로인 경우가 많다)


def weight_gib(m: ModelSpec, bits: float) -> float:
    """가중치 메모리 = 파라미터 수 × (비트 / 8) 바이트"""
    return m.params_b * 1e9 * bits / 8 / GiB


def kv_bytes_per_token(m: ModelSpec, kv_bytes: int = KV_BYTES) -> int:
    """토큰 1개가 차지하는 KV 캐시 = 2(K,V) × 레이어 × KV 헤드 × 헤드 차원 × 바이트"""
    return 2 * m.layers * m.kv_heads * m.head_dim * kv_bytes


def kv_gib(m: ModelSpec, ctx: int, concurrency: int) -> float:
    return kv_bytes_per_token(m) * ctx * concurrency / GiB


def fits(model: str, gpu_gb: float, ctx: int, concurrency: int, bits: float = 16) -> dict:
    """GPU(gpu_gb GiB) 한 장에 model 을 bits 정밀도로 올리고, ctx 토큰 대화를 concurrency 개 동시에 받을 수 있나?

    최악 기준(모든 요청이 ctx 를 꽉 채움)으로 계산한다. 실제 vLLM 은 PagedAttention 으로
    쓰는 만큼만 KV 를 잡기 때문에, 평균 길이가 짧으면 더 많이 받는다.
    """
    m = MODELS[model]
    usable = gpu_gb * GPU_MEMORY_UTILIZATION
    weights = weight_gib(m, bits)
    kv_budget = usable - weights - RUNTIME_OVERHEAD_GIB
    need = kv_gib(m, ctx, concurrency)
    per_req = kv_gib(m, ctx, 1)
    return {
        "ok": kv_budget >= need,
        "weights_gib": round(weights, 1),
        "kv_need_gib": round(need, 1),
        "kv_budget_gib": round(kv_budget, 1),
        "max_concurrency": max(int(kv_budget // per_req), 0) if kv_budget > 0 else 0,
    }


if __name__ == "__main__":
    print("=" * 78)
    print("1. 가중치 메모리 (파라미터 수 × 바이트)")
    print("=" * 78)
    print(f"{'모델':<8}{'파라미터':>10}{'FP16(16bit)':>14}{'INT8(8bit)':>13}{'4bit':>10}{'Q4_K_M(≈4.85bit)':>19}")
    for m in MODELS.values():
        print(f"{m.name:<8}{m.params_b:>9.1f}B"
              + "".join(f"{weight_gib(m, b):>12.1f}GB" for b in (16, 8))
              + f"{weight_gib(m, 4):>8.1f}GB{weight_gib(m, 4.85):>17.1f}GB")
    print("→ 볼 것: 7B급 FP16 ≈ 14GB. Ollama 의 qwen2.5:7b(Q4_K_M) 파일이 약 4.7GB 인 이유 = 4bit 남짓으로 줄였기 때문.")
    print("         70B급은 FP16 으로 130GB 넘게 필요 → 80GB GPU 한 장에 안 들어간다(여러 장 또는 양자화).\n")

    print("=" * 78)
    print("2. KV 캐시 — 토큰 1개당 크기와 GQA 효과")
    print("=" * 78)
    for m in MODELS.values():
        gqa = kv_bytes_per_token(m)
        mha = 2 * m.layers * m.q_heads * m.head_dim * KV_BYTES  # KV 헤드를 Q 헤드만큼 썼다면 (옛날 방식 MHA)
        print(f"{m.name:<7} 2 × {m.layers}층 × KV헤드 {m.kv_heads} × {m.head_dim} × {KV_BYTES}B = "
              f"{gqa / 1024:>4.0f} KiB/토큰   (GQA 안 쓰면 {mha / 1024:>5.0f} KiB, {m.q_heads // m.kv_heads}배)")
    print("→ 볼 것: GQA(여러 Q 헤드가 K/V 헤드를 나눠 씀) 덕분에 KV 캐시가 4~8배 작다. 모델 고를 때 kv_heads 를 본다.\n")

    print("=" * 78)
    print("3. KV 캐시 총량 (GB) = 토큰당 크기 × 컨텍스트 × 동시 요청")
    print("=" * 78)
    ctxs = [4096, 8192, 32768]
    concs = [1, 8, 32]
    header = "".join(f"{f'{c // 1024}k×{n}':>10}" for c in ctxs for n in concs)
    print(f"{'모델':<8}{header}")
    for m in MODELS.values():
        print(f"{m.name:<8}" + "".join(f"{kv_gib(m, c, n):>10.1f}" for c in ctxs for n in concs))
    print("→ 볼 것: 컨텍스트 4배, 동시 요청 4배 → KV 캐시 16배. 8B급 32k×32 = 128GB 로 가중치(15GB)보다 훨씬 크다.")
    print("         '모델은 올라가는데 동시 요청이 몇 개 안 된다' 의 원인이 대부분 이것.\n")

    print("=" * 78)
    print(f"4. fits(): GPU 한 장에 최대 동시 요청 수 (GPU 의 {GPU_MEMORY_UTILIZATION:.0%} 사용, 여유분 {RUNTIME_OVERHEAD_GIB}GB, 최악 기준)")
    print("=" * 78)
    print(f"{'모델·정밀도':<14}{'컨텍스트':>8}{'24GB':>10}{'48GB':>10}{'80GB':>10}")
    for key, bits, label in [("7B", 16, "7B FP16"), ("7B", 4.85, "7B Q4"), ("8B", 16, "8B FP16"),
                             ("8B", 8, "8B INT8"), ("70B", 4.85, "70B Q4"), ("70B", 16, "70B FP16")]:
        for ctx in (8192, 32768):
            cells = []
            for gpu in (24, 48, 80):
                r = fits(key, gpu, ctx, 1, bits)
                cells.append(f"{r['max_concurrency']:>10}" if r["kv_budget_gib"] > 0 else f"{'안 올라감':>9}")
            print(f"{label:<14}{ctx // 1024:>7}k" + "".join(cells))
    print("→ 볼 것: 같은 GPU 라도 컨텍스트를 8k → 32k 로 늘리면 동시 요청이 1/4 로 준다.")
    print("         vLLM 의 --max-model-len 을 필요 이상 크게 잡지 말아야 하는 이유.\n")

    print("=" * 78)
    print("5. 예: 질문에 답해 보기")
    print("=" * 78)
    r = fits("8B", 48, 8192, 16, bits=16)
    print(f"fits('8B', gpu_gb=48, ctx=8192, concurrency=16, bits=16) → {r}")
    print("→ 해석: 48GB 한 장, 8B FP16, 8k 대화 16명은 여유 있게 들어간다. 최대값이 운영 한계선의 출발점.")
    r = fits("70B", 80, 8192, 8, bits=16)
    print(f"fits('70B', gpu_gb=80, ctx=8192, concurrency=8, bits=16) → {r}")
    print("→ 해석: 가중치만으로 GPU 를 넘는다(kv_budget 음수). 70B 는 GPU 여러 장(텐서 병렬) 또는 4bit 양자화가 필요.")
