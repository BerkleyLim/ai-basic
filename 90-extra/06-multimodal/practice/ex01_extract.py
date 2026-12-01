"""
실습 1: 이미지를 직접 인코딩하고 VLM 메시지를 만들어 주문 정보 추출하기

할 일: TODO 1~3 을 채운다 (vlm_common.py 의 image_to_data_url / image_message 를 쓰지 않고 직접).
막히면: ../vlm_common.py 의 image_to_data_url, image_message, extract_order 참고 (정답 코드)
준비: python 90-extra/06-multimodal/make_images.py, Ollama + gemma3:4b
실행: python 90-extra/06-multimodal/practice/ex01_extract.py
"""

from __future__ import annotations

import base64
import io
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # vlm_common.py
from vlm_common import EXTRACT_SYSTEM, IMAGES, VLM_MODEL, client, ensure_ready, parse_json_loose  # noqa: E402


def to_data_url(path: Path, max_side: int = 1024) -> str | None:
    img = Image.open(path).convert("RGB")
    img.thumbnail((max_side, max_side))  # 긴 변을 max_side 이하로 (비율 유지)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    # TODO 1: buf 의 바이트를 base64 문자열로 바꿔 "data:image/png;base64,<문자열>" 형태로 반환
    #   힌트: base64.b64encode(...).decode("ascii")
    _ = base64
    return None


def build_messages(data_url: str) -> list[dict] | None:
    # TODO 2: system 메시지(EXTRACT_SYSTEM) + user 메시지를 만든다.
    #   user 의 content 는 문자열이 아니라 리스트:
    #   [{"type": "image_url", "image_url": {"url": data_url}}, {"type": "text", "text": "...JSON 으로 답하라"}]
    return None


def main() -> None:
    ensure_ready()
    url = to_data_url(IMAGES / "order_01.png")
    if url is None:
        print("TODO 1 을 채우세요: 이미지 → base64 data URL")
        return
    print(f"data URL 길이: {len(url):,}자  앞부분: {url[:40]}...")

    messages = build_messages(url)
    if messages is None:
        print("TODO 2 를 채우세요: system + [image_url, text] 메시지")
        return

    r = client.chat.completions.create(model=VLM_MODEL, messages=messages, temperature=0, max_tokens=300)
    # TODO 3: r.choices[0].message.content 에서 JSON 을 꺼내 dict 로 (parse_json_loose 사용)
    result = None
    _ = parse_json_loose
    if result is None:
        print("TODO 3 을 채우세요: 응답 텍스트 → dict")
        return
    print("추출 결과:", result)
    print(f"입력 토큰 {r.usage.prompt_tokens} (대부분 이미지), 출력 토큰 {r.usage.completion_tokens}")
    print("도전: max_side 를 256 으로 줄이면 입력 토큰과 정확도가 어떻게 바뀌나?")


if __name__ == "__main__":
    main()
