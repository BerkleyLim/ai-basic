"""
90-extra 공통 가상 데이터 생성기 (모든 장이 여기서 데이터를 가져다 쓴다)

Spring 으로 치면 테스트용 Fixture/Factory 클래스. 실제 회사 데이터는 공개 저장소에 둘 수 없으니
"그럴듯한 가짜"를 코드로 만든다. seed 를 고정해 몇 번을 돌려도 같은 데이터가 나온다.

만드는 데이터 (전부 고객지원 AI 서비스 운영 시나리오)
- make_request_log()   LLM API 요청 로그 1건 = 1행 (지연, 토큰, 상태코드) → 01 데이터, 05 이상 탐지
- make_usage_growth()  일별 (활성 사용자 수, LLM 요청 수)                → 02 회귀, 용량 계획
- make_tickets()       고객 문의 문장 + 정답 카테고리                     → 02 분류, 07 종합 실습
- make_metrics()       5분 단위 GPU 사용률 · p95 지연 + 이상 정답 라벨     → 05 이상 탐지

확인: python 90-extra/sample_data.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SEED = 42
START = "2026-11-02"  # 월요일

# ── 1. LLM 요청 로그 ─────────────────────────────────────────────────────────


def make_request_log(days: int = 14, seed: int = SEED) -> pd.DataFrame:
    """LLM 게이트웨이 요청 로그. 업무 시간에 몰리고, 마지막 주 수요일 14~15시에 장애(지연 폭증 + 5xx)가 있다."""
    rng = np.random.default_rng(seed)
    rows = []
    start = pd.Timestamp(START)
    incident_start = start + pd.Timedelta(days=days - 5, hours=14)  # 마지막 주 수요일 14시
    incident_end = incident_start + pd.Timedelta(hours=1)

    for day in range(days):
        date = start + pd.Timedelta(days=day)
        weekend = date.day_of_week >= 5
        for hour in range(24):
            # 시간대별 평균 요청 수: 업무 시간(9~18시)에 많고 주말엔 적다
            base = 60 if 9 <= hour < 18 else 8
            if weekend:
                base = base // 4 + 2
            n = rng.poisson(base)
            minutes = rng.uniform(0, 60, n)
            for m in minutes:
                ts = date + pd.Timedelta(hours=hour, minutes=float(m))
                endpoint = rng.choice(["/chat", "/rag", "/classify"], p=[0.5, 0.35, 0.15])
                prompt_tokens = int(rng.normal({"/chat": 400, "/rag": 1800, "/classify": 250}[endpoint], 80))
                completion_tokens = int(max(5, rng.normal({"/chat": 220, "/rag": 300, "/classify": 10}[endpoint], 40)))
                # 지연 ≈ 입력 처리 + 출력 토큰 생성 시간 (출력이 지연의 대부분)
                latency = 150 + prompt_tokens * 0.08 + completion_tokens * 18 + rng.gamma(2, 60)
                status = 200
                if incident_start <= ts < incident_end:
                    latency *= rng.uniform(3, 6)
                    status = rng.choice([200, 503, 504], p=[0.7, 0.15, 0.15])
                elif rng.random() < 0.005:
                    status = rng.choice([429, 500])
                rows.append(
                    (ts, f"u{rng.integers(1, 301):03d}", endpoint, "qwen2.5:7b",
                     max(prompt_tokens, 20), completion_tokens, round(latency), int(status))
                )

    df = pd.DataFrame(rows, columns=["ts", "user_id", "endpoint", "model",
                                     "prompt_tokens", "completion_tokens", "latency_ms", "status"])
    return df.sort_values("ts").reset_index(drop=True)


# ── 2. 사용자 수 vs 요청 수 (회귀용) ─────────────────────────────────────────


def make_usage_growth(days: int = 120, seed: int = SEED) -> pd.DataFrame:
    """서비스 오픈 후 120일. 활성 사용자가 늘수록 요청이 거의 직선으로 는다 (1인당 하루 약 18건 + 잡음)."""
    rng = np.random.default_rng(seed)
    day = np.arange(days)
    users = np.round(80 + 6.5 * day + rng.normal(0, 25, days)).clip(50)
    weekend = (pd.date_range(START, periods=days).day_of_week >= 5)
    requests = 18 * users + 300 + rng.normal(0, 250, days) - weekend * 0.35 * 18 * users
    return pd.DataFrame({
        "date": pd.date_range(START, periods=days),
        "active_users": users.astype(int),
        "is_weekend": weekend.astype(int),
        "requests": np.round(requests).astype(int),
    })


# ── 3. 고객 문의 (분류용) ────────────────────────────────────────────────────

CATEGORIES = ["환불", "배송", "교환", "계정", "기타"]

_TEMPLATES = {
    "환불": [
        "{item} 환불 받고 싶어요", "결제 취소 해주세요 {order}", "{item} 반품하고 돈 돌려받을 수 있나요",
        "환불 언제 들어오나요? {order}", "카드 결제 취소가 아직 안 됐어요", "{days}일 지났는데 환불 가능한가요",
        "잘못 결제했어요 취소 부탁드립니다", "부분 환불도 되나요 {item}",
    ],
    "배송": [
        "{item} 언제 와요?", "배송 조회가 안 돼요 {order}", "{days}일째 배송 준비중이에요",
        "택배가 다른 주소로 갔어요", "배송지 변경 가능한가요 {order}", "출고는 됐는데 도착을 안 해요",
        "오늘 도착 예정이었는데 안 왔어요", "송장번호 알려주세요 {order}",
    ],
    "교환": [
        "{item} 사이즈 교환하고 싶어요", "색상이 달라서 교환 원해요", "불량이라 새 걸로 바꿔주세요 {order}",
        "{item} 다른 모델로 교환 되나요", "교환 신청했는데 회수가 안 와요", "받은 {item} 파손돼서 교환 요청합니다",
    ],
    "계정": [
        "비밀번호를 잊어버렸어요", "로그인이 안 돼요", "회원 탈퇴하고 싶어요", "아이디 찾기 어떻게 하나요",
        "휴대폰 번호 변경하려고요", "본인인증이 계속 실패해요", "계정이 잠겼다고 나와요",
    ],
    "기타": [
        "매장 영업시간 알려주세요", "{item} 재입고 언제 되나요", "쿠폰 사용법 알려주세요",
        "대량 구매 할인 있나요", "{item} 사용법이 궁금해요", "영수증 발급 가능한가요",
        "적립금은 어디서 확인하나요",
    ],
}
# 헷갈리는 문장: 두 카테고리 단어가 섞여 있다 (실제 문의도 이렇다). 정답은 "고객이 원하는 최종 행동"
_AMBIGUOUS = [
    ("배송이 너무 늦어서 그냥 환불해 주세요 {order}", "환불"),
    ("교환 말고 환불로 바꿀 수 있나요", "환불"),
    ("환불 대신 교환으로 할게요 {item}", "교환"),
    ("배송 중에 파손돼서 교환 원해요", "교환"),
    ("로그인이 안 돼서 주문 조회를 못 하겠어요", "계정"),
    ("{item} 아직 안 왔는데 취소 되나요", "환불"),
]
_ITEMS = ["운동화", "노트북 파우치", "블루투스 이어폰", "겨울 패딩", "텀블러", "모니터 받침대", "백팩", "무선 마우스"]


def make_tickets(n: int = 600, ambiguous_ratio: float = 0.08, seed: int = SEED) -> pd.DataFrame:
    """고객 문의 n건. 대부분 템플릿 문장이고, 일부는 헷갈리는 문장(ambiguous=1)이다."""
    rng = np.random.default_rng(seed)
    weights = np.array([0.28, 0.27, 0.15, 0.15, 0.15])  # 실제처럼 환불·배송이 많다 (불균형)
    rows = []
    for i in range(n):
        if rng.random() < ambiguous_ratio:
            template, label = _AMBIGUOUS[rng.integers(len(_AMBIGUOUS))]
            ambiguous = 1
        else:
            label = CATEGORIES[rng.choice(len(CATEGORIES), p=weights)]
            template = _TEMPLATES[label][rng.integers(len(_TEMPLATES[label]))]
            ambiguous = 0
        text = template.format(
            item=_ITEMS[rng.integers(len(_ITEMS))],
            order=f"주문번호 {rng.integers(100000, 999999)}",
            days=int(rng.integers(2, 20)),
        )
        if rng.random() < 0.3:
            text += rng.choice([" 빨리 답변 부탁드려요", " ㅠㅠ", "!!", " 확인 부탁드립니다", "?"])
        rows.append((i + 1, text, label, ambiguous))
    return pd.DataFrame(rows, columns=["ticket_id", "text", "category", "ambiguous"])


# ── 4. GPU · 지연 지표 (이상 탐지용) ─────────────────────────────────────────


def make_metrics(days: int = 28, seed: int = SEED) -> pd.DataFrame:
    """5분 단위 지표. 하루 주기(계절성)가 있고, 정답 라벨(is_anomaly)이 붙은 이상 구간 4개가 들어 있다.

    이상 구간 종류
    - spike   : 갑자기 지연 폭증 (모델 서버 OOM 재시작 직후 등)
    - stuck   : GPU 사용률이 0 근처로 붙어 있음 (워커가 죽었는데 헬스체크는 통과)
    - drift   : 지연이 며칠에 걸쳐 서서히 오름 (KV 캐시 압박, 컨텍스트 길이 증가)
    - night   : 새벽인데 낮만큼 바쁨 (배치 작업 오작동, 또는 비정상 트래픽)
    """
    rng = np.random.default_rng(seed)
    ts = pd.date_range(START, periods=days * 24 * 12, freq="5min")
    # pandas 3 에서 Index 는 수정 불가 → numpy 배열로 바꿔서 계산
    hour = ts.hour.to_numpy() + ts.minute.to_numpy() / 60
    weekend = ts.day_of_week.to_numpy() >= 5
    # 하루 주기: 9~18시에 높음. 사인 곡선 + 주말 감소
    daily = np.clip(np.sin((hour - 6) / 24 * 2 * np.pi), 0, None)
    load = 0.15 + 0.7 * daily * np.where(weekend, 0.35, 1.0)

    gpu_util = np.clip(load * 100 + rng.normal(0, 4, len(ts)), 0, 100)
    latency_p95 = 900 + 1800 * load + rng.normal(0, 90, len(ts))
    kind = np.array([""] * len(ts), dtype=object)

    def window(day: int, h0: float, hours: float) -> np.ndarray:
        t0 = pd.Timestamp(START) + pd.Timedelta(days=day, hours=h0)
        return np.asarray((ts >= t0) & (ts < t0 + pd.Timedelta(hours=hours)))

    w = window(9, 11, 0.5)                       # spike
    latency_p95[w] *= 3.5
    kind[w] = "spike"
    w = window(15, 13, 2)                         # stuck
    gpu_util[w] = rng.uniform(0, 3, w.sum())
    kind[w] = "stuck"
    w = window(20, 0, 72)                         # drift (3일)
    latency_p95[w] += np.linspace(0, 1500, w.sum())
    kind[w] = "drift"
    w = window(25, 2, 3)                          # night
    gpu_util[w] = rng.normal(85, 4, w.sum())
    latency_p95[w] = rng.normal(2600, 120, w.sum())
    kind[w] = "night"

    return pd.DataFrame({
        "ts": ts,
        "gpu_util": gpu_util.round(1),
        "latency_p95_ms": latency_p95.round(),
        "is_anomaly": (kind != "").astype(int),
        "anomaly_kind": kind,
    })


if __name__ == "__main__":
    log = make_request_log()
    print(f"request_log : {len(log):,}행", log.columns.tolist())
    print(log.head(3).to_string(), "\n")
    usage = make_usage_growth()
    print(f"usage_growth: {len(usage)}행", usage.columns.tolist())
    tickets = make_tickets()
    print(f"tickets     : {len(tickets)}행  카테고리 분포 {tickets['category'].value_counts().to_dict()}")
    print(tickets.sample(3, random_state=0).to_string(), "\n")
    m = make_metrics()
    print(f"metrics     : {len(m):,}행  이상 구간 {m.groupby('anomaly_kind').size().drop('').to_dict()}")
