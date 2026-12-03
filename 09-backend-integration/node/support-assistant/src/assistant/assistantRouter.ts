import { Router } from 'express';
import { LlmCancelledError, LlmServerError, LlmUnavailableError } from '../ai/errors';
import { AiResponseError, NotFoundError } from '../common/errors';
import { parseId } from '../common/params';
import { userRole } from '../common/userRole';
import { log } from '../log';
import { SearchUnavailableError } from '../rag/retriever';
import type { AssistantService } from './assistantService';
import type { ClassificationService } from './classify/classificationService';
import { openSse, sendEvent } from './sse';

/** AI 기능 API (= AssistantController). 기존 ticketRouter 는 건드리지 않고 옆에 붙인다. */
export function assistantRouter(assistantService: AssistantService, classificationService: ClassificationService): Router {
  const router = Router();

  /**
   * step01: 상담원 화면의 "답변 초안 만들기" 버튼 (한 번에)
   * step07: 응답에 sources(백엔드가 검색 결과로), searchQuery, internalRefs(X-User-Role: admin 일 때만)
   */
  router.post('/tickets/:ticketId/draft', async (req, res) => {
    res.json(await assistantService.draft(parseId(req.params.ticketId, 'ticketId'), userRole(req.get('X-User-Role'))));
  });

  /**
   * step02: 같은 기능을 스트리밍(SSE)으로. 글자가 생기는 대로 화면에 흘린다.
   *   event: token  data: 글자 조각        (여러 번)
   *   event: done   data: {"model":..., "inputTokens":..., "outputTokens":..., "orderFacts":[...], "sources":[...], "searchQuery":..., "internalRefs":[...]}
   *   event: error  data: {"message": "...", "stage"?: "search"} (이미 200 으로 응답을 시작했으므로 HTTP 상태 대신 이벤트로 알린다)
   *
   * Spring 은 가상 스레드 하나가 이 요청을 끝까지 맡는다. Node 는 스레드 하나(이벤트 루프)가
   * await 마다 다른 요청을 처리하다 돌아온다 → 별도 스레드 풀이 필요 없다.
   */
  router.post('/tickets/:ticketId/draft/stream', async (req, res) => {
    const ticketId = parseId(req.params.ticketId, 'ticketId');
    const role = userRole(req.get('X-User-Role'));
    openSse(res);

    // 상담원이 화면을 닫거나 취소 → 응답 소켓이 닫힘 → LLM 호출도 취소 (Ollama 는 연결이 끊기면 생성을 멈춘다)
    const cancel = new AbortController();
    res.on('close', () => {
      if (!res.writableEnded) cancel.abort();
    });

    try {
      const result = await assistantService.streamDraft(ticketId, (token) => sendEvent(res, 'token', token), cancel.signal, role);
      // step04: orderFacts 도 같이 (Spring 판 done 에는 없다 — 스트리밍 화면에서도 근거를 보여 주려고 Node 에서 추가)
      // step07: 출처는 본문이 다 나온 뒤 done 에 (백엔드가 검색 결과로 붙인 것)
      sendEvent(res, 'done', {
        model: result.model,
        inputTokens: result.inputTokens,
        outputTokens: result.outputTokens,
        orderFacts: result.orderFacts,
        sources: result.sources,
        searchQuery: result.searchQuery,
        internalRefs: result.internalRefs,
      });
    } catch (err) {
      if (err instanceof LlmCancelledError || cancel.signal.aborted) {
        log.info(`stream client disconnected ticket=${ticketId} (LLM 호출 취소)`);
        return;
      }
      if (err instanceof SearchUnavailableError) {
        log.error(`stream failed ticket=${ticketId} stage=search ${err.message}`);
        sendEvent(res, 'error', { message: userMessage(err), stage: 'search' });
        return;
      }
      if (err instanceof NotFoundError || err instanceof LlmUnavailableError || err instanceof LlmServerError || err instanceof AiResponseError) {
        log.warn(`stream failed ticket=${ticketId} error=${err.message}`);
      } else {
        log.error(`stream failed ticket=${ticketId}`, err);
      }
      sendEvent(res, 'error', { message: userMessage(err) });
    } finally {
      if (!res.writableEnded) res.end();
    }
  });

  /** step03: 문의 자동 분류 (카테고리·긴급도·근거) → 저장 */
  router.post('/tickets/:ticketId/classify', async (req, res) => {
    res.json(await classificationService.classify(parseId(req.params.ticketId, 'ticketId')));
  });

  /** step03: 저장된 분류 결과 조회 (LLM 안 부름) */
  router.get('/tickets/:ticketId/classification', async (req, res) => {
    res.json(await classificationService.get(parseId(req.params.ticketId, 'ticketId')));
  });

  return router;
}

function userMessage(err: unknown): string {
  if (err instanceof NotFoundError || err instanceof AiResponseError) return err.message;
  if (err instanceof SearchUnavailableError) return '문서 검색에 실패했습니다 (임베딩 서버·DB 확인). 잠시 후 다시 시도해주세요.';
  if (err instanceof LlmUnavailableError) return 'AI 서버에 연결할 수 없습니다. 잠시 후 다시 시도해주세요.';
  if (err instanceof LlmServerError) return 'AI 서비스 오류입니다.';
  return '초안 생성 중 오류가 발생했습니다.';
}
