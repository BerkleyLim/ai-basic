// k6 부하 테스트: 동시 사용자 1 → 3 명일 때 지연(p95)이 어떻게 변하나
//   k6 run 07-llmops/loadtest/k6_draft.js
//   (ops_app 이 :8002 에 떠 있어야 함. 결과를 보면서 Grafana 대시보드도 같이 본다)
//
// 개발 PC(M2) 의 7B 모델은 한 번에 1~2건만 제대로 처리한다 → 동시 사용자를 늘리면
// "처리 시간" 이 아니라 "기다리는 시간" 이 늘어난다 (큐잉). 그걸 숫자로 보는 게 목표.
// 운영(vLLM + GPU) 에서는 같은 스크립트로 VU 를 20, 50 으로 올려 용량을 잰다.
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  scenarios: {
    ramp: {
      executor: "ramping-vus",
      startVUs: 1,
      stages: [
        { duration: "2m", target: 1 },   // 혼자 쓸 때 기준
        { duration: "3m", target: 3 },   // 3명 동시
      ],
      gracefulRampDown: "2m",
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.05"],                 // 실패 5% 미만
    "http_req_duration{kind:draft}": ["p(95)<180000"], // 초안 p95 3분 미만 (개발 PC 기준, 운영은 훨씬 낮게)
  },
};

const QUESTIONS = [
  { q: "불량이면 반품 사유 코드는 뭘로 해요?", kind: "draft" },
  { q: "얼마 이상 사야 배송비가 무료예요?", kind: "draft" },
  { q: "탈퇴하면 남은 적립금은 어떻게 돼요?", kind: "draft" },
  { q: "요즘 어떤 주식 사면 좋을까요?", kind: "no_doc" },   // LLM 안 부르는 빠른 요청도 섞는다
];

export default function () {
  const item = QUESTIONS[Math.floor(Math.random() * QUESTIONS.length)];
  const res = http.post("http://localhost:8002/assistant/draft", JSON.stringify({ question: item.q }), {
    headers: { "Content-Type": "application/json" },
    timeout: "300s",
    tags: { kind: item.kind },
  });
  check(res, {
    "status 200": (r) => r.status === 200,
    "초안 있음": (r) => r.status === 200 && r.json("draft").length > 0,
  });
  sleep(1);
}
