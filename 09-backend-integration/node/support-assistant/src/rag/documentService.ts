import type pg from 'pg';
import type { EmbeddingClient } from '../ai/embeddingClient';
import { BadRequestError } from '../common/errors';
import { withTransaction } from '../db/pool';
import { log } from '../log';
import { chunkDocument, type SourceDocument } from './chunker';
import type { DocumentSummary } from './document';
import type { DocumentRepository } from './documentRepository';
import { loadSampleDocs } from './sampleDocs';

/**
 * 문서 등록 (step06). **순서가 핵심**:
 *   1. 청킹    — 메모리 안 순수 함수
 *   2. 임베딩  — 외부 HTTP 호출, **트랜잭션 밖** (부하 때 수십 초. 그동안 DB 커넥션을 잡지 않는다)
 *   3. 저장    — 짧은 쓰기 트랜잭션: 같은 source_uri 삭제 → document + chunks insert
 * 임베딩이 실패하면 3 에 가지 않는다 → DB 는 이전 버전 그대로.
 */
export class DocumentService {
  constructor(
    private readonly pool: pg.Pool,
    private readonly embeddingClient: EmbeddingClient,
    private readonly repository: DocumentRepository,
    private readonly sampleLoader: () => Promise<SourceDocument[]> = loadSampleDocs,
  ) {}

  async ingest(doc: SourceDocument): Promise<DocumentSummary> {
    const chunks = chunkDocument(doc); // 1
    if (chunks.length === 0) throw new BadRequestError('등록할 본문이 없습니다 (## 섹션 아래 내용이 비어 있음).');

    const started = Date.now();
    const vectors = await this.embeddingClient.embed(chunks.map((c) => c.content)); // 2 (트랜잭션 밖, 문서 하나를 한 번에)
    const embedMs = Date.now() - started;

    const saved = await withTransaction(this.pool, (client) =>
      this.repository.replace(client, doc, chunks, vectors, this.embeddingClient.model),
    ); // 3
    log.info(
      `ingest doc=${saved.id} source=${doc.sourceUri} role=${doc.accessRole} chunks=${chunks.length} ` +
        `model=${this.embeddingClient.model} embedMs=${embedMs} totalMs=${Date.now() - started}`,
    );
    return saved;
  }

  /** 앱 안 샘플 4개 등록 (재등록 = 교체). 문서마다 임베딩 → 저장. 중간에 실패하면 그 앞 문서까지만 바뀐다 */
  async ingestSamples(): Promise<DocumentSummary[]> {
    const results: DocumentSummary[] = [];
    for (const doc of await this.sampleLoader()) {
      results.push(await this.ingest(doc));
    }
    return results;
  }

  list(): Promise<DocumentSummary[]> {
    return this.repository.findAll();
  }
}
