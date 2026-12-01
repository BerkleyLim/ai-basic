"""브라우저(Pyodide)와 로컬 Python 이 **똑같이** 쓰는 계산 코드.

- pyodide_demo.html 은 이 파일을 fetch 해서 브라우저 안 Python 으로 실행한다.
- 01_same_calc_local 노트북은 이 파일을 import 해서 로컬 numpy 로 실행한다.
→ 같은 코드, 같은 입력이면 같은 결과가 나와야 한다.

numpy 만 쓴다 (Pyodide 기본 패키지). 네트워크, 파일, 스레드 없음.
"""

import numpy as np

# 아주 작은 "임베딩": 키워드 사전의 등장 횟수 벡터 (실제 임베딩 모델 대신, 브라우저에서 돌릴 수 있는 크기)
VOCAB = ["환불", "취소", "배송", "택배", "도착", "비밀번호", "로그인", "계정", "교환", "불량", "!", "급"]

FAQ = {
    "환불·취소 절차": "환불 취소 환불 접수 후 영업일 3일 안에 환불",
    "배송 조회·지연": "배송 택배 도착 배송 조회 택배사 지연",
    "계정·로그인 문제": "비밀번호 로그인 계정 잠금 비밀번호 재설정",
    "교환·불량": "교환 불량 교환 접수 불량 사진",
}

# 미리 학습해 둔 작은 로지스틱 회귀 가중치 ("긴급 문의" 확률). 서버에서 학습 → 숫자만 브라우저로 배포했다고 가정.
URGENT_W = np.array([0.6, 0.5, 0.2, 0.2, 0.1, 0.3, 0.3, 0.2, 0.1, 0.6, 0.8, 1.5])
URGENT_B = -2.0


def vectorize(text: str) -> np.ndarray:
    return np.array([text.count(w) for w in VOCAB], dtype=float)


def cosine(u: np.ndarray, v: np.ndarray) -> float:
    nu, nv = np.linalg.norm(u), np.linalg.norm(v)
    if nu == 0 or nv == 0:
        return 0.0
    return float(u @ v / (nu * nv))


def urgent_prob(x: np.ndarray) -> float:
    z = float(x @ URGENT_W + URGENT_B)
    return 1 / (1 + np.exp(-z))


def analyze(text: str) -> dict:
    """문의 한 건 → FAQ 유사도 순위 + 긴급 확률. JS 로 넘기기 쉽게 기본 타입(dict, list, float)만 돌려준다."""
    x = vectorize(text)
    ranking = sorted(((name, round(cosine(x, vectorize(doc)), 4)) for name, doc in FAQ.items()), key=lambda t: -t[1])
    return {
        "text": text,
        "vector": [int(v) for v in x],
        "ranking": [[n, s] for n, s in ranking],
        "urgent_prob": round(float(urgent_prob(x)), 4),
        "numpy": str(np.__version__),
    }


SAMPLES = [
    "택배가 아직도 도착 안 했어요!! 배송 조회가 안 돼요",
    "불량이라 환불이나 교환 급하게 해주세요!",
    "비밀번호를 바꿨는데 로그인이 안 됩니다",
]
