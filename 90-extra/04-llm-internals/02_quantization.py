"""
04-02. 양자화(Quantization)를 numpy 로 직접 해 보기 — INT8 / INT4, 이상치, 그룹 단위

배우는 것
- 양자화 = 실수 가중치를 작은 정수(INT8: -127~127, INT4: -7~7)로 바꿔 저장하는 것. 저장할 땐 정수 + scale 하나.
  복원(역양자화) = 정수 × scale. 그 과정에서 반올림 오차가 생긴다.
- 대칭 양자화: scale = max(|w|) / 정수 최댓값. 가장 큰 값 하나가 scale 을 정한다.
- 그래서 이상치(outlier, 유난히 큰 가중치) 몇 개만 있어도 나머지 값들이 뭉개진다.
- 해결: 그룹(블록) 단위 양자화 — 32개씩 묶어 묶음마다 scale 을 따로 둔다. GGUF 의 Q4_K 같은 형식의 기본 아이디어.
- 오차는 "가중치 숫자" 보다 "행렬곱 결과(=모델 출력)" 로 봐야 의미가 있다.

준비: conda activate ai-basic
실행: python 90-extra/04-llm-internals/02_quantization.py
"""

import numpy as np

rng = np.random.default_rng(0)
ROWS, COLS = 1024, 1024
W = rng.normal(0, 0.02, (ROWS, COLS)).astype(np.float32)   # 실제 LLM 가중치도 0 근처에 작게 퍼져 있다
X = rng.normal(0, 1, (8, ROWS)).astype(np.float32)          # 입력 8개 (토큰 8개라고 생각)


def quantize(w: np.ndarray, bits: int, group: int | None = None):
    """대칭 양자화. group 이 있으면 각 행을 group 개씩 잘라 묶음마다 scale 을 따로 둔다."""
    qmax = 2 ** (bits - 1) - 1                    # INT8 → 127, INT4 → 7
    if group is None:
        scale = np.abs(w).max() / qmax            # 행렬 전체에 scale 1개
        q = np.clip(np.round(w / scale), -qmax, qmax).astype(np.int8)
        return q, np.float32(scale)
    g = w.reshape(w.shape[0], -1, group)          # (행, 묶음 수, group)
    scale = np.abs(g).max(axis=-1, keepdims=True) / qmax
    scale[scale == 0] = 1.0
    q = np.clip(np.round(g / scale), -qmax, qmax).astype(np.int8)
    return q, scale.astype(np.float32)


def dequantize(q: np.ndarray, scale, shape) -> np.ndarray:
    return (q.astype(np.float32) * scale).reshape(shape)


def bits_per_weight(bits: int, group: int | None) -> float:
    """정수 비트 + scale(FP16 2바이트) 을 묶음 크기로 나눈 부가 비용"""
    return bits + (16 / group if group else 0)


def report(label: str, w: np.ndarray, bits: int, group: int | None = None) -> None:
    q, scale = quantize(w, bits, group)
    w_hat = dequantize(q, scale, w.shape)
    mae = np.mean(np.abs(w - w_hat))
    rel = np.linalg.norm(w - w_hat) / np.linalg.norm(w)
    y, y_hat = X @ w, X @ w_hat
    out_rel = np.linalg.norm(y - y_hat) / np.linalg.norm(y)
    bpw = bits_per_weight(bits, group)
    saving = 1 - bpw / 16
    print(f"{label:<26}{bpw:>6.2f}bit  메모리 -{saving:>5.1%}   가중치 MAE {mae:.6f}  상대오차 {rel:>6.2%}   "
          f"출력 상대오차 {out_rel:>6.2%}")


print("=" * 104)
print(f"1. 정상 가중치 {ROWS}×{COLS} (정규분포, 표준편차 0.02) — FP16(16bit) 대비")
print("=" * 104)
report("INT8 (행렬 전체 scale 1개)", W, 8)
report("INT4 (행렬 전체 scale 1개)", W, 4)
report("INT4 (32개씩 그룹 scale)", W, 4, group=32)
print("→ 볼 것: INT8 은 오차가 1% 안팎이라 거의 티가 안 난다. INT4 는 정수 칸이 15개뿐이라 오차가 확 커진다.")
print("         그룹 단위로 scale 을 두면 scale 저장 비용(+0.5bit)을 내고 오차를 크게 줄인다.\n")

W_out = W.copy()
idx = rng.choice(W.size, 8, replace=False)
W_out.flat[idx] = rng.choice([-1, 1], 8) * 0.6   # 표준편차의 30배짜리 이상치 8개 (전체 100만 개 중)
print("=" * 104)
print(f"2. 이상치 8개 추가 (전체 {W.size:,}개 중 8개만 |w|=0.6, 보통 값의 30배)")
print("=" * 104)
report("INT8 (행렬 전체 scale 1개)", W_out, 8)
report("INT4 (행렬 전체 scale 1개)", W_out, 4)
report("INT4 (32개씩 그룹 scale)", W_out, 4, group=32)
q, scale = quantize(W_out, 4)
zero_ratio = np.mean(q == 0)
print(f"→ 볼 것: 행렬 전체 scale 은 이상치에 맞춰져서 scale={float(scale):.4f}. 보통 값(±0.02)은 거의 다 0 으로 반올림된다")
print(f"         (INT4 정수가 0 인 비율 {zero_ratio:.1%}). 이상치 8개가 나머지 100만 개를 망친다.")
print("         그룹 단위면 이상치가 들어간 묶음 8개만 손해 보고 나머지는 멀쩡하다 → 실제 4bit 형식이 그룹을 쓰는 이유.\n")

print("=" * 104)
print("3. 운영자가 기억할 것")
print("=" * 104)
print("- FP16 → INT8: 메모리 절반, 품질 손실 거의 없음.  FP16 → 4bit(그룹): 메모리 약 1/3.5, 품질 손실 작지만 있음.")
print("- Ollama 태그 q8_0 = 8bit, q4_K_M = 4bit 계열(K-quant, 그룹 단위, M=중간 크기). 기본 태그가 대부분 q4_K_M.")
print("- 양자화 모델로 바꿀 때는 반드시 같은 평가셋으로 품질을 다시 잰다 (메인 06 평가).")
