"""
03. ML vs LLM 비교표 + 하이브리드 시뮬레이션 + 결정 보고서(out/report.md) 자동 생성

배우는 것
- 같은 정답지로 잰 숫자를 한 표에 놓는다: 정확도 · 매크로 F1 · 헷갈리는 문장 · 새 표현 · 지연 · 자원.
- 하이브리드: ML 이 먼저 분류하고, ML 확신도(predict_proba 최댓값)가 임계값보다 낮은 것만 LLM 으로 넘긴다.
  임계값을 올릴수록 LLM 호출 비율 ↑, 정확도 ↑(보통), GPU 사용 ↑. 그 사이 '적당한 점' 을 숫자로 고른다.
  Spring 비유: 캐시(ML) 먼저 보고 miss 일 때만 DB(LLM) 조회하는 구조. hit 율 = ML 이 혼자 처리한 비율.
- 마지막에 상사에게 올릴 1페이지 보고서(배경/비교/권고/리스크)를 마크다운으로 만든다.

준비: 01_ml_baseline.py 를 먼저 실행 (02_llm_classify.py 결과가 있으면 LLM·하이브리드까지 비교)
실행: python 90-extra/07-capstone/03_hybrid_report.py
결과: 90-extra/07-capstone/out/report.md
"""

from __future__ import annotations

import sys
from datetime import date

import numpy as np

from common import LLM_RESULTS, ML_RESULTS, OUT, load_json

THRESHOLDS = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]
DAILY_TICKETS = 10_000   # 하루 문의 1만 건이라고 가정하고 GPU 점유 시간을 계산

ml = load_json(ML_RESULTS)
llm = load_json(LLM_RESULTS)
if ml is None:
    print("out/ml_results.json 이 없습니다. 먼저 실행하세요: python 90-extra/07-capstone/01_ml_baseline.py")
    sys.exit(1)
if llm is None:
    print("⚠️ out/llm_results.json 이 없습니다 → ML 만으로 표를 만듭니다.")
    print("   LLM·하이브리드까지 보려면 02 를 먼저 돌리세요: python 90-extra/07-capstone/02_llm_classify.py\n")


def fmt(v, kind="pct"):
    if v is None:
        return "-"
    return f"{v:.1%}" if kind == "pct" else f"{v:,.1f}"


# ── 1. 비교표 ───────────────────────────────────────────────────────────────
m, l = ml["summary"], (llm or {}).get("summary")
rows = [
    ("정확도 (테스트)", fmt(m["accuracy"]), fmt(l and l["accuracy"])),
    ("매크로 F1", fmt(m["macro_f1"]), fmt(l and l["macro_f1"])),
    ("헷갈리는 문장 정확도", fmt(m["ambiguous_accuracy"]), fmt(l and l["ambiguous_accuracy"])),
    ("새 표현 정확도 (15건)", fmt(m["novel_accuracy"]), fmt(l and l["novel_accuracy"])),
    ("1건 지연 (ms, ML 중앙값·LLM 평균)", fmt(m["latency_ms_mean"], "num"), fmt(l and l["latency_ms_mean"], "num")),
    ("1건 지연 p95 (ms)", fmt(m["latency_ms_p95"], "num"), fmt(l and l["latency_ms_p95"], "num")),
    ("자원", f"CPU, 모델 {m['model_kb']:.0f}KB", "GPU, 모델 약 4.7GB (7B 4bit)" if l else "-"),
    ("파싱 실패", "없음 (항상 5개 중 하나)",
     f"JSON {l['parse_fail']['json']} / 허용값 밖 {l['parse_fail']['invalid_value']}" if l else "-"),
    ("학습 데이터 필요", "필요 (라벨 480건)", "불필요 (규칙서 프롬프트)" if l else "-"),
]
print(f"{'항목':<22}{'ML (TF-IDF+LR)':>26}{'LLM (' + (l['model'] if l else '-') + ')':>30}")
print("-" * 80)
for name, a, b in rows:
    print(f"{name:<22}{a:>26}{b:>30}")
if l and l["n_test"] < m["n_test"]:
    print(f"\n※ LLM 은 테스트 {l['n_test']}건만 돌렸다 (--limit). ML 숫자는 {m['n_test']}건 기준이라 정확히 같은 조건은 아니다.")
print("→ 정확도 차이는 작고 지연·자원 차이는 수백 배인지, 아니면 새 표현에서 LLM 이 확실히 나은지를 본다.\n")

# ── 2. 하이브리드 시뮬레이션 ───────────────────────────────────────────────────
hybrid = []
if llm:
    for part in ("test", "novel"):
        llm_by_id = {str(r["ticket_id"]): r for r in llm[part]}
        items = [r for r in ml[part] if str(r["ticket_id"]) in llm_by_id]  # LLM 결과가 있는 것만 (--limit 대응)
        for t in THRESHOLDS:
            routed = [r["confidence"] < t for r in items]
            preds = [llm_by_id[str(r["ticket_id"])]["pred"] if go else r["pred"] for r, go in zip(items, routed)]
            acc = float(np.mean([p == r["label"] for p, r in zip(preds, items)]))
            ratio = float(np.mean(routed))
            avg_ms = m["latency_ms_mean"] + ratio * l["latency_ms_mean"]
            hybrid.append({"part": part, "t": t, "ratio": ratio, "acc": acc, "avg_ms": avg_ms, "n": len(items)})

    print("하이브리드: ML 확신도 < 임계값 이면 LLM 으로 (임계 0 = ML 만)")
    print(f"{'임계값':>6} | {'테스트: LLM 호출':>14} {'정확도':>7} {'평균 지연':>9} | {'새 표현: LLM 호출':>15} {'정확도':>7}")
    for t in THRESHOLDS:
        a = next(h for h in hybrid if h["part"] == "test" and h["t"] == t)
        b = next(h for h in hybrid if h["part"] == "novel" and h["t"] == t)
        print(f"{t:>6.2f} | {a['ratio']:>14.1%} {a['acc']:>7.1%} {a['avg_ms']:>7.0f}ms | {b['ratio']:>15.1%} {b['acc']:>7.1%}")
    print(f"{'LLM만':>6} | {1:>14.1%} {l['accuracy']:>7.1%} {l['latency_ms_mean']:>7.0f}ms | {1:>15.1%} {l['novel_accuracy']:>7.1%}")
    print("→ 새 표현(=실제 운영에 가까운 입력)에서 LLM 호출 비율을 조금만 올려도 정확도가 오르는지 본다.\n")

# 권고 임계값: 새 표현 정확도가 가장 높은 것 중 LLM 호출이 가장 적은 것
rec = None
if hybrid:
    nov = [h for h in hybrid if h["part"] == "novel"]
    best = max(h["acc"] for h in nov)
    rec_n = min((h for h in nov if h["acc"] == best), key=lambda h: h["ratio"])
    rec_t = next(h for h in hybrid if h["part"] == "test" and h["t"] == rec_n["t"])
    rec = {"t": rec_n["t"], "novel": rec_n, "test": rec_t}
    gpu_hours = DAILY_TICKETS * rec_t["ratio"] * l["latency_ms_mean"] / 1000 / 3600
    gpu_hours_all = DAILY_TICKETS * l["latency_ms_mean"] / 1000 / 3600
    print(f"권고 임계값 {rec['t']}: 테스트 LLM 호출 {rec_t['ratio']:.1%} / 정확도 {rec_t['acc']:.1%}, "
          f"새 표현 LLM 호출 {rec_n['ratio']:.1%} / 정확도 {rec_n['acc']:.1%}")
    print(f"하루 {DAILY_TICKETS:,}건 기준 GPU 점유(직렬 처리 가정): LLM 만 {gpu_hours_all:.1f}시간 vs 하이브리드 "
          f"{gpu_hours:.1f}시간 (테스트 호출 비율 기준)\n")

# ── 3. 보고서 ───────────────────────────────────────────────────────────────
table = "\n".join(["| 항목 | ML (TF-IDF + 로지스틱 회귀) | LLM (자체 " + (l["model"] if l else "-") + ") |",
                   "| --- | --- | --- |"] + [f"| {a} | {b} | {c} |" for a, b, c in rows])
hy_table = ""
if hybrid:
    hy_table = "\n".join(
        ["| 임계값 | 테스트 LLM 호출 | 테스트 정확도 | 새 표현 LLM 호출 | 새 표현 정확도 |", "| --- | --- | --- | --- | --- |"]
        + [f"| {t:.2f} | {a['ratio']:.1%} | {a['acc']:.1%} | {b['ratio']:.1%} | {b['acc']:.1%} |"
           for t in THRESHOLDS
           for a in [next(h for h in hybrid if h['part'] == 'test' and h['t'] == t)]
           for b in [next(h for h in hybrid if h['part'] == 'novel' and h['t'] == t)]])

if rec:
    recommend = (f"**하이브리드 채택 권고.** ML 이 먼저 분류하고, ML 확신도가 {rec['t']} 미만인 문의만 자체 LLM 으로 넘긴다.\n"
                 f"- 테스트: LLM 호출 {rec['test']['ratio']:.1%}, 정확도 {rec['test']['acc']:.1%} "
                 f"(ML 단독 {m['accuracy']:.1%}, LLM 단독 {l['accuracy']:.1%})\n"
                 f"- 새 표현: LLM 호출 {rec['novel']['ratio']:.1%}, 정확도 {rec['novel']['acc']:.1%} "
                 f"(ML 단독 {m['novel_accuracy']:.1%}, LLM 단독 {l['novel_accuracy']:.1%})\n"
                 f"- 하루 {DAILY_TICKETS:,}건 가정 시 GPU 점유: LLM 단독 약 {gpu_hours_all:.1f}시간 → 하이브리드 약 {gpu_hours:.1f}시간")
else:
    recommend = "LLM 결과가 없어 ML 단독 수치만 있다. 02_llm_classify.py 실행 후 다시 작성."

report = f"""# 고객 문의 자동 분류 방식 결정 보고 (ML vs 자체 LLM)

- 작성일: {date.today():%Y-%m-%d}
- 근거: 90-extra/07-capstone 실험 (가상 데이터 문의 600건, 테스트 {m['n_test']}건 + 새 표현 15건)

## 1. 배경
- 문의 접수 시 카테고리(환불/배송/교환/계정/기타)를 자동 분류해 담당 큐로 보내고자 한다.
- 외부 LLM API 는 사용할 수 없고(보안 정책), 자체 LLM 서버의 GPU 는 챗봇·RAG 와 **공유**한다.
- 질문: 분류를 자체 LLM 으로 할 것인가, 가벼운 ML 모델로 할 것인가.

## 2. 비교 (같은 정답지)
{table}

{"### 하이브리드 (ML 확신도 < 임계값 → LLM)" if hy_table else ""}
{hy_table}

## 3. 권고
{recommend}

## 4. 리스크와 대응
| 리스크 | 대응 |
| --- | --- |
| 지연·GPU 점유 수치는 측정 환경(동시 부하, GPU 종류)에 크게 좌우된다 | 운영 GPU 서버(vLLM)에서 같은 스크립트로 재측정 후 확정 |
| 실제 문의는 가상 데이터보다 다양하다 (테스트 정확도가 낙관적) | 운영 첫 2주 상담원 수정률을 측정, '새 표현' 평가셋을 실제 문의로 교체 |
| LLM 응답 형식 오류 | JSON 검증 + 허용값 밖이면 '기타', 파싱 실패율을 대시보드 지표로 |
| LLM 경로가 GPU 를 점유해 챗봇이 느려짐 | 분류 요청은 낮은 우선순위 큐, 동시 처리 수 제한, LLM 장애 시 ML 결과로 대체(폴백) |
| 카테고리 추가·변경 | ML 은 재학습(라벨 필요), LLM 은 프롬프트 수정 → 둘 다 평가셋 재실행 후 반영 |
| 프롬프트 인젝션 | 문의를 <ticket> 태그로 감싸고 태그 안 지시 무시를 명시, 분류 결과는 허용값만 통과 |
"""
OUT.mkdir(exist_ok=True)
(OUT / "report.md").write_text(report, encoding="utf-8")
print(f"보고서 저장: {(OUT / 'report.md').relative_to(OUT.parent.parent.parent)}  ← 상사에게 올릴 1페이지 초안")
