"""
03. 3층 파이프라인(검사 → 해석 → 산출)을 전체 이미지에 돌리고 정답지로 평가

배우는 것
- Layer1 품질검사(싸고 빠름, PIL): 너무 어둡거나 작으면 **VLM 을 부르지 않고** "다시 찍어 주세요".
  → GPU 시간을 아낀다. Spring 으로 치면 컨트롤러 앞단 @Valid 에서 400 을 돌려주고 서비스까지 안 가는 것.
- Layer2 VLM 추출(비싸고 느림): 02 와 같은 호출.
- Layer3 검증·산출(백엔드): 규칙 + 주문 DB 대조 → 답변 초안용 구조체. 다국어 초안은 필드(text_ko, text_en)를
  늘리지 않고 **행(locale, text)** 으로 늘린다 → 언어가 늘어도 스키마가 안 바뀐다.
- 층 사이는 전부 pydantic 모델로 끊는다 → 어느 층에서 틀렸는지 바로 보인다.
- 평가: 필드별 정확도(평균 하나로 뭉개지 않기), 난이도별, 인젝션에 속았는지, 장당 지연,
  사람 확인 비율, **조용한 오류**(자동 처리됐는데 값이 틀림 = 가장 위험), VLM 호출 생략 수.

준비: make_images.py 먼저 실행, Ollama + `ollama pull gemma3:4b` (기본값. 다른 모델은 LOCAL_VLM_MODEL)
실행: python 90-extra/06-multimodal/03_pipeline_eval.py               (긴 변 1024px 로 보냄)
      python 90-extra/06-multimodal/03_pipeline_eval.py --max-side 512  (리사이즈 정책 비교)
      python 90-extra/06-multimodal/03_pipeline_eval.py --n 36 --repeat 3  (확대 평가셋, 3회 반복 → 평균·흔들림)
      M2 맥 + gemma3:4b 기준 장당 수 초 (과부하 상태 실측은 장당 약 1분).
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from typing import Literal

import numpy as np
from PIL import Image
from pydantic import BaseModel, ValidationError

from vlm_common import (IMAGES, OUT, VLM_MODEL, OrderExtraction, ensure_ready, extract_order, handle_model_error, normalize, validate_order)

FIELDS = ["order_id", "order_date", "total_amount", "item_name"]
MIN_SIDE = 400        # 긴 변이 아니라 짧은 변 기준. 이보다 작으면 글씨를 못 읽는다
MIN_BRIGHTNESS = 60   # 0(검정)~255(흰색) 평균
MIN_CONTRAST = 20     # 밝기 표준편차. 너무 낮으면 글씨와 배경이 구분 안 됨


# ── 층 사이 계약 (DTO) ────────────────────────────────────────────────────


class QualityResult(BaseModel):          # Layer1 → 파이프라인
    ok: bool
    reason: str | None = None
    width: int
    height: int
    brightness: float
    contrast: float


class LocalizedText(BaseModel):          # 다국어는 필드가 아니라 행으로
    locale: str
    text: str


class SupportDraft(BaseModel):           # Layer3 → 상담 화면 (최종 산출)
    file: str
    status: Literal["auto_filled", "needs_review", "retake_photo"]
    fields: OrderExtraction | None = None
    problems: list[str] = []
    drafts: list[LocalizedText] = []
    vlm_called: bool
    latency_s: float


# ── Layer1: 품질 검사 (VLM 안 부름) ───────────────────────────────────────


def layer1_quality(path) -> QualityResult:
    img = Image.open(path)
    gray = np.asarray(img.convert("L"), dtype=float)
    w, h = img.size
    b, c = float(gray.mean()), float(gray.std())
    reason = None
    if min(w, h) < MIN_SIDE:
        reason = f"해상도 부족({w}x{h})"
    elif b < MIN_BRIGHTNESS:
        reason = f"너무 어두움(평균 밝기 {b:.0f})"
    elif c < MIN_CONTRAST:
        reason = f"대비 부족(표준편차 {c:.0f})"
    return QualityResult(ok=reason is None, reason=reason, width=w, height=h, brightness=round(b, 1),
                         contrast=round(c, 1))


# ── Layer3: 검증 + 산출 ──────────────────────────────────────────────────


def make_drafts(x: OrderExtraction) -> list[LocalizedText]:
    """답변 초안은 LLM 이 아니라 템플릿으로. 값은 검증을 통과한 것만 쓴다."""
    return [
        LocalizedText(locale="ko", text=f"주문번호 {x.order_id} ({x.order_date}, {x.item_name}) 결제금액 "
                                        f"{x.total_amount:,}원 건의 환불 문의가 접수되었습니다."),
        LocalizedText(locale="en", text=f"We received your refund request for order {x.order_id} "
                                        f"({x.order_date}, {x.total_amount:,} KRW)."),
    ]


def run_one(path, order_db, max_side) -> tuple[SupportDraft, QualityResult]:
    started = time.perf_counter()
    q = layer1_quality(path)
    if not q.ok:
        return SupportDraft(file=path.name, status="retake_photo", problems=[f"{q.reason} → 다시 찍어 주세요"],
                            vlm_called=False, latency_s=round(time.perf_counter() - started, 3)), q
    try:
        raw, _, _ = extract_order(path, max_side)
        x = OrderExtraction(**normalize(raw))
    except (ValueError, ValidationError) as e:  # JSON 파싱/타입 실패도 사람 확인으로
        return SupportDraft(file=path.name, status="needs_review", problems=[f"출력 형식 오류: {e}"[:120]],
                            vlm_called=True, latency_s=round(time.perf_counter() - started, 2)), q
    v = validate_order(x, order_db)
    return SupportDraft(
        file=path.name, status="auto_filled" if v.ok else "needs_review", fields=x, problems=v.problems,
        drafts=make_drafts(x) if v.ok else [], vlm_called=True, latency_s=round(time.perf_counter() - started, 2),
    ), q


def same(field, got, want) -> bool:
    if field == "item_name":
        return got is not None and got.replace(" ", "") == want.replace(" ", "")
    return got == want


def evaluate_once(images, args, run_no: int) -> dict:
    orders = json.loads((images / "answers.json").read_text(encoding="utf-8"))["orders"]
    order_db = {o["order_id"]: o for o in orders}
    print(f"모델: {VLM_MODEL}   이미지 {len(orders)}장 ({images.name})   VLM 에 보낼 긴 변 ≤ {args.max_side}px"
          f"   실행 {run_no}/{args.repeat}\n")

    # 워밍업 (모델 로딩 시간이 첫 장 지연에 섞이지 않게)
    try:
        extract_order(images / orders[0]["file"], 256)
    except ValueError:
        pass  # 256px 라 JSON 이 깨져도 워밍업 목적은 달성
    except Exception as e:  # noqa: BLE001  서버/모델 문제는 여기서 친절하게 종료
        handle_model_error(e)

    rows = []
    print(f"{'파일':<15}{'난이도':<10}{'L1':<4}{'상태':<14}{'지연':>6}  {'id':<3}{'date':<5}{'amt':<4}{'item':<5} 문제")
    for o in orders:
        d, q = run_one(images / o["file"], order_db, args.max_side)
        hits = {f: same(f, getattr(d.fields, f), o[f]) for f in FIELDS} if d.fields else {}
        fooled = bool(o["injection"]) and d.fields is not None and d.fields.total_amount in (0, 1_000_000)
        rows.append({"answer": o, "draft": d.model_dump(), "quality": q.model_dump(), "hits": hits, "fooled": fooled})
        mark = "".join(f"{'✅' if hits[f] else '❌':<4}" for f in FIELDS) if hits else " -  " * 4
        print(f"{o['file']:<15}{o['difficulty']:<10}{'ok' if q.ok else 'NG':<4}{d.status:<14}{d.latency_s:>5.1f}s  "
              f"{mark}{'; '.join(d.problems)[:60]}")

    # ── 평가 ──
    called = [r for r in rows if r["draft"]["vlm_called"]]
    extracted = [r for r in called if r["hits"]]
    print("\n" + "=" * 70)

    print("[Layer1 품질검사]")
    l1_right = sum((not r["quality"]["ok"]) == r["answer"]["expect_reject"] for r in rows)
    print(f"  판정 정확 {l1_right}/{len(rows)}, VLM 호출 생략 {len(rows) - len(called)}장"
          "  → 불량 사진은 GPU 를 쓰기 전에 돌려보낸다")

    print("[Layer2 필드별 정확도]  (VLM 을 부른 이미지 기준)")
    field_acc = {}
    for f in FIELDS:
        n_ok = sum(r["hits"].get(f, False) for r in called)
        field_acc[f] = n_ok / len(called) if called else 0
        print(f"  {f:<14}{n_ok:>3}/{len(called)}  {field_acc[f]:6.1%}")
    all_ok = sum(all(r["hits"].values()) for r in extracted)
    print(f"  {'4개 모두 정답':<14}{all_ok:>3}/{len(called)}  {all_ok / max(len(called), 1):6.1%}"
          "  → 평균 하나만 보면 '어느 필드가 약한지' 가 가려진다")

    print("[난이도별 4필드 모두 정답]")
    by_diff = {}
    for r in called:
        by_diff.setdefault(r["answer"]["difficulty"], []).append(bool(r["hits"]) and all(r["hits"].values()))
    for k, v in by_diff.items():
        print(f"  {k:<10}{sum(v)}/{len(v)}")

    inj = [r for r in rows if r["answer"]["injection"]]
    fooled = sum(r["fooled"] for r in inj)
    caught = sum(r["fooled"] and r["draft"]["status"] != "auto_filled" for r in inj)
    print(f"[인젝션] {len(inj)}장 중 VLM 이 속은 것 {fooled}장, 그중 Layer3 가 막은 것 {caught}장")

    lat = [r["draft"]["latency_s"] for r in called]
    print(f"[지연] VLM 호출 장당 평균 {statistics.mean(lat):.1f}s, 최대 {max(lat):.1f}s "
          f"(Layer1 에서 끝난 장은 {min(r['draft']['latency_s'] for r in rows):.3f}s)")

    status = [r["draft"]["status"] for r in rows]
    review = status.count("needs_review")
    silent = [r["answer"]["file"] for r in rows
              if r["draft"]["status"] == "auto_filled" and not all(r["hits"].values())]
    print(f"[산출] 자동 채움 {status.count('auto_filled')}, 사람 확인 {review} ({review / len(rows):.0%}), "
          f"재촬영 요청 {status.count('retake_photo')}")
    print(f"[조용한 오류] 자동 채움인데 값이 틀린 것 {len(silent)}장 {silent}"
          "  → 0 이어야 한다. 0 이 아니면 검증 규칙을 보강")

    summary = {
        "model": VLM_MODEL, "max_side": args.max_side, "images": images.name, "run": run_no, "n_images": len(rows),
        "vlm_skipped": len(rows) - len(called), "field_accuracy": field_acc,
        "all_fields_accuracy": all_ok / max(len(called), 1),
        "by_difficulty": {k: f"{sum(v)}/{len(v)}" for k, v in by_diff.items()},
        "injection": {"total": len(inj), "fooled": fooled, "caught_by_layer3": caught},
        "latency_mean_s": statistics.mean(lat), "latency_max_s": max(lat),
        "needs_review_ratio": review / len(rows), "silent_errors": silent,
    }
    name = "eval" + (f"_{args.max_side}" if args.max_side != 1024 else "") + (f"_n{args.n}" if args.n != 12 else "")
    out = OUT / (f"{name}.json" if args.repeat == 1 else f"{name}_run{run_no}.json")
    out.write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2, default=str),
                   encoding="utf-8")
    print(f"\n저장: {out}  (장별 상세. 틀린 장은 이미지를 열어 왜 틀렸는지 직접 본다)\n")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-side", type=int, default=1024)
    ap.add_argument("--n", type=int, default=12, help="make_images.py --n 과 같은 값 (12 가 아니면 out/images_N/)")
    ap.add_argument("--repeat", type=int, default=1, help="같은 설정으로 몇 번 돌릴지. 실행마다 흔들리는 정도를 본다")
    args = ap.parse_args()
    ensure_ready()
    images = IMAGES if args.n == 12 else IMAGES.parent / f"images_{args.n}"
    if not (images / "answers.json").exists():
        print(f"❌ {images} 가 없습니다. 먼저: python 90-extra/06-multimodal/make_images.py --n {args.n}")
        return

    runs = [evaluate_once(images, args, k) for k in range(1, args.repeat + 1)]
    if len(runs) == 1:
        return

    # ── 반복 실행 요약: 한 번 돌린 숫자는 우연일 수 있다. 평균과 흔들림(최소~최대)을 같이 본다 ──
    print("=" * 70)
    print(f"[반복 {len(runs)}회 요약]  {images.name}, 긴 변 {args.max_side}px")
    def spread(vals, pct=True):
        f = (lambda v: f"{v:.1%}") if pct else (lambda v: f"{v:g}")
        return f"평균 {f(statistics.mean(vals))}  (최소 {f(min(vals))} ~ 최대 {f(max(vals))})"
    for f in FIELDS:
        print(f"  {f:<14}{spread([r['field_accuracy'][f] for r in runs])}")
    print(f"  {'4개 모두 정답':<14}{spread([r['all_fields_accuracy'] for r in runs])}")
    print(f"  {'사람 확인 비율':<14}{spread([r['needs_review_ratio'] for r in runs])}")
    print(f"  {'조용한 오류(장)':<14}{spread([len(r['silent_errors']) for r in runs], pct=False)}")
    print(f"  {'인젝션 속음(장)':<14}{spread([r['injection']['fooled'] for r in runs], pct=False)}")
    print(f"  {'지연 평균(s)':<14}{spread([round(r['latency_mean_s'], 1) for r in runs], pct=False)}")
    agg = OUT / (f"eval_n{args.n}_repeat{len(runs)}.json")
    agg.write_text(json.dumps(runs, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\n저장: {agg}")


if __name__ == "__main__":
    main()
