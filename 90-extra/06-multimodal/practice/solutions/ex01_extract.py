"""
실습 1: 이미지를 직접 인코딩하고 VLM 메시지를 만들어 주문 정보 추출하기
정답본. 먼저 ../ex01_extract.py 를 직접 풀어 보고 볼 것. (실행: python 90-extra/06-multimodal/practice/solutions/ex01_extract.py)

할 일: TODO 1~3 을 채운다 (vlm_common.py 의 image_to_data_url / image_message 를 쓰지 않고 직접).
막히면: 90-extra/06-multimodal/vlm_common.py 의 image_to_data_url, image_message, extract_order 참고
정답: 90-extra/06-multimodal/practice/solutions/ex01_extract.py
준비: python 90-extra/06-multimodal/make_images.py, Ollama + gemma3:4b
실행: python 90-extra/06-multimodal/practice/ex01_extract.py

예제와 같은 설정: vlm_common.extract_order 와 같은 요청을 만든다
  - 이미지: 긴 변 1024px 이하 PNG → base64 data URL
  - 메시지: system = EXTRACT_SYSTEM, user = [image_url, text=EXTRACT_USER]
  - 호출: temperature=0, max_tokens=300, response_format={"type": "json_object"}
  → 결과가 02_extract_fields.py (order_01.png) 의 ① VLM 원본 출력과 같아야 한다.

기대 결과 (정답본 실행 값, gemma3:4b, 과부하 상태라 약 8분 걸림)
  - data URL 길이 111,026자, 앞부분 data:image/png;base64,iVBORw0KGgo...
  - 추출 결과: {'order_id': 'ORD-850285', 'order_date': '2026-11-22', 'total_amount': 29600, 'item_name': '무선 마우스'}
    (정답지와 4필드 모두 같음. 03 실행 결과 out/eval.json 의 order_01.png 와도 같음)
  - 입력 토큰 540, 출력 토큰 56
"""

from __future__ import annotations

import base64
import io
import sys
from pathlib import Path

from PIL import Image

CHAPTER = next(p for p in Path(__file__).resolve().parents if p.name == "06-multimodal")
sys.path.insert(0, str(CHAPTER))  # vlm_common.py
from vlm_common import (EXTRACT_SYSTEM, EXTRACT_USER, IMAGES, VLM_MODEL, client, ensure_ready,  # noqa: E402
                        parse_json_loose)


def to_data_url(path: Path, max_side: int = 1024) -> str | None:
    img = Image.open(path).convert("RGB")
    img.thumbnail((max_side, max_side))  # 긴 변을 max_side 이하로 (비율 유지)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    # TODO 1: buf 의 바이트를 base64 문자열로 바꿔 "data:image/png;base64,<문자열>" 형태로 반환
    #   힌트: base64.b64encode(...).decode("ascii")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def build_messages(data_url: str) -> list[dict] | None:
    # TODO 2: system 메시지(EXTRACT_SYSTEM) + user 메시지를 만든다.
    #   user 의 content 는 문자열이 아니라 리스트:
    #   [{"type": "image_url", "image_url": {"url": data_url}}, {"type": "text", "text": EXTRACT_USER}]
    #   (EXTRACT_USER = vlm_common.py 의 질문 문구. 예제와 같은 문구를 써야 결과를 비교할 수 있다)
    return [
        {"role": "system", "content": EXTRACT_SYSTEM},
        {"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": data_url}},
            {"type": "text", "text": EXTRACT_USER},
        ]},
    ]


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

    r = client.chat.completions.create(model=VLM_MODEL, messages=messages, temperature=0, max_tokens=300,
                                       response_format={"type": "json_object"})  # extract_order 와 같은 JSON 모드
    # TODO 3: r.choices[0].message.content 에서 JSON 을 꺼내 dict 로 (parse_json_loose 사용)
    result = parse_json_loose(r.choices[0].message.content)
    if result is None:
        print("TODO 3 을 채우세요: 응답 텍스트 → dict")
        return
    print("추출 결과:", result)
    print(f"입력 토큰 {r.usage.prompt_tokens} (대부분 이미지), 출력 토큰 {r.usage.completion_tokens}")
    print("도전: max_side 를 256 으로 줄이면 입력 토큰과 정확도가 어떻게 바뀌나?")


if __name__ == "__main__":
    main()
