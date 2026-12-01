"""
01. VLM 기본 호출: 이미지 1장을 자체 VLM 에 보여 주고 설명 받기 + 해상도에 따른 토큰·지연 비교

배우는 것
- 이미지는 base64 data URL 로 JSON 안에 넣는다. content 가 문자열이 아니라 [image_url, text] 리스트가 된다.
- usage.prompt_tokens 를 보면 **이미지도 토큰** 이라는 게 숫자로 보인다.
- 같은 이미지를 긴 변 512px 로 줄이면 이미지 토큰·지연이 얼마나 줄어드는지 (= 리사이즈 정책의 근거).

준비: make_images.py 먼저 실행, Ollama 실행 + `ollama pull gemma3:4b` (기본값. 다른 모델은 LOCAL_VLM_MODEL)
실행: python 90-extra/06-multimodal/01_vlm_basic.py
      python 90-extra/06-multimodal/01_vlm_basic.py out/images/order_07.png   (다른 이미지, 06-multimodal 기준 상대경로)
"""

from __future__ import annotations

import sys
import time

from vlm_common import HERE, IMAGES, VLM_MODEL, client, ensure_ready, handle_model_error, image_message, image_to_data_url

QUESTION = "<attachment>고객 첨부 이미지</attachment> 이 이미지가 어떤 문서인지 한국어 한 문장으로 설명하라."


def ask(path, max_side, max_tokens=80):
    url, sent = image_to_data_url(path, max_side)
    started = time.perf_counter()
    try:
        r = client.chat.completions.create(
            model=VLM_MODEL, temperature=0, max_tokens=max_tokens,
            messages=[image_message(url, QUESTION)],
        )
    except Exception as e:  # noqa: BLE001
        handle_model_error(e)
    return r, time.perf_counter() - started, sent, len(url)


def main() -> None:
    ensure_ready()
    path = HERE / sys.argv[1] if len(sys.argv) > 1 else IMAGES / "order_01.png"
    print(f"모델: {VLM_MODEL}   이미지: {path.name}\n")

    # 0) 워밍업: 첫 호출은 모델(언어 모델 + 비전 인코더)을 메모리에 올리느라 느리다 → 비교에서 뺀다
    _, t, _, _ = ask(path, 512, max_tokens=5)
    print(f"[워밍업] {t:.1f}s  ← 첫 호출은 모델 로딩 포함. 운영에서는 서버 기동 후 워밍업 요청을 한 번 보낸다\n")

    results = []
    for label, side in [("원본", None), ("긴 변 512px", 512)]:
        r, t, sent, url_len = ask(path, side)
        results.append((label, sent, url_len, r.usage.prompt_tokens, r.usage.completion_tokens, t))
        print(f"[{label}] 보낸 크기 {sent[0]}x{sent[1]}, base64 {url_len / 1024:.0f}KB")
        print(f"  답: {r.choices[0].message.content.strip()}")
        print(f"  finish={r.choices[0].finish_reason}  input_tokens={r.usage.prompt_tokens}  "
              f"output_tokens={r.usage.completion_tokens}  지연={t:.1f}s\n")

    print("=" * 66)
    print(f"{'':<14}{'크기':<12}{'base64':>9}{'입력 토큰':>10}{'출력 토큰':>10}{'지연':>8}")
    for label, sent, url_len, pt, ct, t in results:
        print(f"{label:<14}{f'{sent[0]}x{sent[1]}':<12}{url_len / 1024:>7.0f}KB{pt:>10}{ct:>10}{t:>7.1f}s")
    (_, _, _, pt0, _, t0), (_, _, _, pt1, _, t1) = results
    print(f"\n→ 512px 로 줄이면 입력 토큰 {pt0}→{pt1} ({pt1 / pt0:.0%}), 지연 {t0:.1f}s→{t1:.1f}s.")
    print("  입력 토큰 대부분이 이미지다 (질문 글자는 수십 토큰).")
    if pt1 < pt0:
        print("  이 모델은 해상도에 비례해 이미지 토큰이 는다 (qwen2.5vl 계열) → 해상도 = 토큰 = GPU 메모리(KV 캐시)·지연.")
    else:
        print("  이 모델은 해상도와 상관없이 이미지를 고정 개수 토큰으로 바꾼다 (gemma3 계열, 실측 308→308).")
        print("  → 토큰은 그대로지만 전처리·전송이 줄어 지연은 준다. 모델마다 다르니 '해상도 = 토큰' 을 단정하지 말고 잰다.")
    print("  단, 너무 줄이면 작은 글씨를 못 읽는다 → 정확도와 같이 재서 정한다 (03 에서 정확도 측정).")


if __name__ == "__main__":
    main()
