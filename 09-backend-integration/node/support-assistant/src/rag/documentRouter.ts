import { Router } from 'express';
import { CreateDocumentRequest } from './document';
import type { DocumentService } from './documentService';

/**
 * 문서 등록 API (step06, = DocumentController). 질문 처리와 따로 — 관리자가 미리 넣어 두는 쪽.
 * 기동 시 자동 등록은 하지 않는다: 임베딩 서버가 꺼져 있어도 앱(문의 CRUD)은 떠야 하니까.
 */
export function documentRouter(documentService: DocumentService): Router {
  const router = Router();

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
