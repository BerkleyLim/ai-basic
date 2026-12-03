import { Router } from 'express';
import { userRole, visibleRoles } from '../common/userRole';
import { CreateDocumentRequest, SearchQuery } from './document';
import type { DocumentService } from './documentService';
import type { Searcher } from './retriever';

/**
 * 문서 등록 API (step06, = DocumentController). 질문 처리와 따로 — 관리자가 미리 넣어 두는 쪽.
 * 기동 시 자동 등록은 하지 않는다: 임베딩 서버가 꺼져 있어도 앱(문의 CRUD)은 떠야 하니까.
 */
export function documentRouter(documentService: DocumentService, searcher: Searcher): Router {
  const router = Router();

  /**
   * step07 확인용: GET /documents/search?q=...&k=4 → [{title, section, sourceUri, score(RRF)}]
   * **고객용 화면 API 가 아니라 검색 품질 확인용** (운영자가 "이 질문에 어떤 조각이 걸리나" 를 볼 때).
   * 권한은 초안과 같은 X-User-Role 헤더 (기본 agent → 공개 문서만, admin → 내부 문서 포함). 본문(content)은 안 돌려준다.
   */
  router.get('/search', async (req, res) => {
    const { q, k } = SearchQuery.parse(req.query);
    const hits = await searcher.hybridSearch(q, visibleRoles(userRole(req.get('X-User-Role'))), k);
    res.json(hits.map((h) => ({ title: h.title, section: h.section, sourceUri: h.sourceUri, score: h.score })));
  });

  router.get('/', async (_req, res) => {
    res.json(await documentService.list());
  });

  router.post('/', async (req, res) => {
    const body = CreateDocumentRequest.parse(req.body); // @Valid: accessRole 이 agent|admin 아니거나 body 가 비면 400
    const saved = await documentService.ingest(body);
    res.status(201).json({
      id: saved.id,
      title: saved.title,
      accessRole: saved.accessRole,
      chunkCount: saved.chunkCount,
      embeddingModel: saved.embeddingModel,
    });
  });

  /** 샘플 4개 (docs/*.md) 등록. 다시 부르면 교체 (멱등) */
  router.post('/sample', async (_req, res) => {
    res.json(await documentService.ingestSamples());
  });

  return router;
}
