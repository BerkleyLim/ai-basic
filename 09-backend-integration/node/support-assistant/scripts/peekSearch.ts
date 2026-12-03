/**
 * step06 확인용 (검색 API 는 step07): 질문 하나를 임베딩해서 코사인 거리 top3 조각을 찍는다.
 *
 *   cd 09-backend-integration/node/support-assistant
 *   npx tsx scripts/peekSearch.ts "비밀번호를 바꿨는데 로그인이 안 돼요"
 *
 * 먼저 POST /documents/sample 로 문서를 넣어 둔다. 권한 필터(access_role)는 아직 없다 → 내부 문서도 나올 수 있다 (step07 에서 WHERE 로).
 * `<=>` = pgvector 코사인 거리 (0 = 같은 방향, 2 = 반대). 유사도 = 1 - 거리.
 */
import { createEmbeddingClient } from '../src/ai';
import { loadConfig } from '../src/config';
import { createPool } from '../src/db/pool';
import { toPgVector } from '../src/rag/documentRepository';

const question = process.argv[2] ?? '비밀번호를 바꿨는데 로그인이 안 돼요';
const config = loadConfig();
const pool = createPool(config.databaseUrl);
try {
  const [vector] = await createEmbeddingClient(config.embedding).embed([question]); // 문서와 **같은 모델**로
  const { rows } = await pool.query(
    `SELECT d.title, d.access_role AS "accessRole", c.section, round((c.embedding <=> $1::vector)::numeric, 4) AS distance
       FROM support_node.document_chunk c JOIN support_node.document d ON d.id = c.document_id
      ORDER BY c.embedding <=> $1::vector
      LIMIT 3`,
    [toPgVector(vector!)],
  );
  console.log(`질문: ${question}`);
  console.table(rows);
} finally {
  await pool.end();
}
