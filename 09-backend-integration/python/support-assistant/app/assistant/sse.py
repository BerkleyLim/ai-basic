"""SSE(Server-Sent Events) 한 이벤트를 문자열로 만든다 (step02, Spring SseEmitter.event() 자리).

형식:  event: token\n data: 글자\n \n   (빈 줄 = 이벤트 끝)
"""

import json
from typing import Any


def sse_event(event: str, data: Any) -> str:
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    # 줄바꿈이 든 조각은 data: 줄 여러 개로 나눈다 (받는 쪽이 \n 으로 다시 잇는다).
    # "data: " 뒤 공백 한 칸은 규격상 받는 쪽이 지운다 → 그래서 일부러 한 칸 넣어야 " 김민수" 같은 앞 공백이 산다.
    lines = "".join(f"data: {line}\n" for line in text.split("\n"))
    return f"event: {event}\n{lines}\n"
