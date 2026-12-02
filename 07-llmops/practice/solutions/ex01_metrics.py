"""[정답] 실습 1: 지표 직접 심기 + p95 계산 (LLM·서버 없이)

배경: "느려요" 라는 신고를 숫자로 바꾸는 게 운영의 시작. 평균은 느린 요청을 숨긴다 → **p95** 를 본다.
정답본: 이 파일
할 일: TODO 를 채워서 가짜 요청 100건의 지연을 Histogram 에 기록하고, 평균과 p95 를 비교한다.
막히면: ../ops_app.py 의 지표 정의, 정답본: solutions/ex01_metrics.py
실행: python 07-llmops/practice/solutions/ex01_metrics.py
"""

import random

from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

random.seed(7)
registry = CollectorRegistry()  # 이 실습 전용 저장소 (전역과 섞이지 않게)

# TODO 1: 요청 지연 Histogram — 이름 "demo_request_seconds", 버킷 (1, 2, 5, 10, 20, 30, 60, 120), registry=registry
REQUEST_SECONDS = Histogram("demo_request_seconds", "요청 지연", buckets=(1, 2, 5, 10, 20, 30, 60, 120), registry=registry)

# TODO 2: 결과 Counter — 이름 "demo_requests_total", 라벨 ["outcome"], registry=registry
REQUESTS = Counter("demo_requests_total", "요청 결과", ["outcome"], registry=registry)

latencies = []
for i in range(100):
    # 대부분 5~15초, 가끔(10%) 60초 넘게 걸리는 요청 (큐잉, 긴 입력) — 실제 LLM 서비스의 흔한 모양
    seconds = random.uniform(5, 15) if random.random() > 0.1 else random.uniform(60, 110)
    outcome = "ok" if seconds < 100 else "timeout"
    latencies.append(seconds)
    REQUEST_SECONDS.observe(seconds)
    REQUESTS.labels(outcome).inc()


avg = sum(latencies) / len(latencies)
# TODO 4: p95 = 정렬했을 때 95번째 값 (100건 기준 인덱스 94)
p95 = sorted(latencies)[94]
print(f"평균 {avg:.1f}s  vs  p95 {p95:.1f}s   ← 평균만 보면 '10초대 괜찮네' 로 보인다")

# Prometheus 가 긁어 가는 형식 확인 (/metrics 에 나가는 내용)
text = generate_latest(registry).decode()
print("\n".join(line for line in text.splitlines() if line.startswith(("demo_request_seconds_bucket", "demo_requests_total"))))

# 생각해 보기: Grafana 에서 p95 는 histogram_quantile(0.95, sum(rate(demo_request_seconds_bucket[5m])) by (le)).
#             버킷 경계(30, 60, 120)가 거칠면 p95 도 거칠게 나온다 → 버킷은 SLO(예: 30초) 근처를 촘촘히.
