import { Router, type Request, type Response } from 'express';
import type { HealthChecker } from './health';
import type { Metrics } from './metrics';

/**
 * step09 운영 엔드포인트 (= Spring Actuator 의 /actuator/health/liveness, /readiness, /actuator/prometheus).
 *
 *   GET /health/live   liveness : 프로세스가 응답하나. 의존성 안 봄 → 항상 200 (Docker HEALTHCHECK, k8s livenessProbe)
 *   GET /health/ready  readiness: DB·LLM·임베딩을 실제로 확인. db down → 503, llm·embedding down → 200 + degraded (step10)
 *   GET /health        = /health/ready (08 과 같은 주소)
 *   GET /metrics       Prometheus 텍스트 형식
 *
 * 왜 나누나: LLM 이 죽었다고 liveness 가 실패하면 오케스트레이터가 **앱을 재시작**한다. 앱은 멀쩡하니 재시작해도
 * LLM 은 그대로 죽어 있고, 재시작만 반복된다(재시작 루프). readiness 실패는 "트래픽만 빼라" 는 뜻이라 안전하다.
 */
export function opsRouter(metrics: Metrics, health?: HealthChecker): Router {
  const router = Router();

  router.get('/health/live', (_req, res) => {
    res.json({ status: 'UP' });
  });

  const ready = async (_req: Request, res: Response) => {
    if (!health) {
      res.status(503).json({ status: 'DOWN', checks: { config: 'down: health checker not configured' }, degraded: [] });
      return;
    }
    const report = await health.readiness();
    res.status(report.status === 'UP' ? 200 : 503).json(report);
  };
  router.get('/health/ready', ready);
  router.get('/health', ready);

  router.get('/metrics', async (_req, res) => {
    res.type(metrics.registry.contentType).send(await metrics.registry.metrics());
  });

  return router;
}
