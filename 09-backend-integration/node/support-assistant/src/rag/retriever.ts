import type pg from 'pg';
import type { EmbeddingClient } from '../ai/embeddingClient';
import { log } from '../log';
import { toPgVector } from './documentRepository';

/**
 * 검색기 (step07, = Spring 의 Repository 자리 / 원본 04-rag/retriever.py).
 *
 * - vectorSearch : 의미 검색 (pgvector `<=>` 코사인 거리, 점수 = 1 - 거리)
 * - keywordSearch: 키워드 검색 (PostgreSQL full-text, 'simple' = 띄어쓰기 단위)
 * - hybridSearch : 둘을 RRF 로 합침
 *
 * **권한 필터는 SQL 의 WHERE 에** (`d.access_role = ANY($roles)`). 볼 수 없는 문서는 LLM 입력 후보에 아예 안 올라온다.
 * 프롬프트로 "내부 문서는 쓰지 마" 라고 하는 건 막는 게 아니라 부탁이다 (04 에서 실제로 내부 금액이 새었다).
 */

/** 검색 결과 한 줄 (= Python Hit). score: vector = 유사도, keyword = ts_rank, hybrid = RRF 점수 */
export interface SearchHit {
  chunkId: number;
  documentId: number;
  title: string;
  accessRole: string;
  section: string;
  sourceUri: string;
  content: string;
  score: number;
  /** step08: 벡터 유사도 (1 - 코사인 거리). 하이브리드 결과에서 벡터 목록에 있던 조각만 붙는다 (키워드로만 걸린 조각은 없음) */
  similarity?: number;
}

const COLUMNS = `c.id AS "chunkId", d.id AS "documentId", d.title, d.access_role AS "accessRole",
       c.section, d.source_uri AS "sourceUri", c.content`;

const VECTOR_SQL = `
SELECT ${COLUMNS}, 1 - (c.embedding <=> $1::vector) AS score
  FROM support_node.document_chunk c JOIN support_node.document d ON d.id = c.document_id
 WHERE d.access_role = ANY($2::text[])
 ORDER BY c.embedding <=> $1::vector
 LIMIT $3`;

/** tsquery 문자열은 $1 로 **바인딩** — SQL 에 이어 붙이지 않는다 (= PreparedStatement 의 ?) */
const KEYWORD_SQL = `
SELECT ${COLUMNS}, ts_rank(c.content_tsv, query) AS score
  FROM support_node.document_chunk c JOIN support_node.document d ON d.id = c.document_id,
       to_tsquery('simple', $1) AS query
 WHERE d.access_role = ANY($2::text[]) AND c.content_tsv @@ query
 ORDER BY score DESC
 LIMIT $3`;

/** 양끝에서 떼어 낼 문장부호 (= Python w.strip("?.!,~")) */
const STRIP = /^[?.!,~]+|[?.!,~]+$/g;
/** Python str.isalnum() 근사: 유니코드 글자(한글 포함)·숫자만, 빈 문자열은 false */
const ALNUM = /^[\p{L}\p{N}]+$/u;

/**
 * 키워드 검색용 단어 뽑기 (= keyword_search 의 앞부분, 순수 함수).
 * 공백 분리 → 양끝 `?.!,~` 제거 → 길이 2 이상 & (하이픈 뺀 뒤) 글자/숫자만.
 * 'simple' 사전은 조사를 못 뗀다 → "환불은" 과 "환불" 은 다른 단어 (한국어 키워드 검색의 한계, 벡터 검색이 보완).
 */
export function keywordWords(query: string): string[] {
  return query
    .split(/\s+/)
    .map((w) => w.replace(STRIP, ''))
    .filter((w) => [...w].length >= 2 && ALNUM.test(w.replaceAll('-', '')));
}

/**
 * RRF (Reciprocal Rank Fusion) 합치기 — **순수 함수** (연습장 step07 대상).
 *
 * 점수 대신 **순위**로 합친다: score = Σ 1 / (rrfK + 순위). 순위는 1 부터.
 * 벡터 점수(0~1 유사도)와 키워드 점수(ts_rank, 0.0x)는 단위가 달라서 그냥 더하면 안 된다 → 순위만 쓰면 단위 문제가 없다.
 * 두 목록 모두에 있는 조각은 점수가 두 번 더해져 위로 올라간다.
 *
 * - chunkId 로 합친다 (같은 조각 = 같은 id). 결과 hit 는 **처음 나온 목록의 것**에 score 만 RRF 점수로 바꾼 복사본
 * - 점수 내림차순, 동점이면 **먼저 들어온 순서** (Map 삽입 순서 + 안정 정렬 = Python dict + sorted 와 같음)
 * - 상위 k 개
 */
export function rrfFuse<T extends { chunkId: number; score: number }>(lists: T[][], k: number, rrfK = 60): T[] {
  const fused = new Map<number, T>();
  for (const results of lists) {
    results.forEach((hit, i) => {
      const prev = fused.get(hit.chunkId) ?? { ...hit, score: 0 };
      fused.set(hit.chunkId, { ...prev, score: prev.score + 1 / (rrfK + i + 1) });
    });
  }
  return [...fused.values()].sort((a, b) => b.score - a.score).slice(0, Math.max(k, 0));
}

/**
 * 검색 단계 장애 (임베딩 서버 다운, DB 오류) → 503 + stage "search" (DESIGN "의존성 장애는 503 + 어느 단계인지", 08 의 search_error).
 * step06 의 문서 등록에서는 같은 임베딩 장애가 stage "embedding" 이다 — **어느 기능의 어느 단계에서** 멈췄는지가 다르니까.
 */
export class SearchUnavailableError extends Error {
  override name = 'SearchUnavailableError';
  constructor(message: string, options?: { cause?: unknown }) {
    super(message, options);
  }
}

/** 검색 결과 → 초안·화면에서 쓰는 모양. 초안 흐름이 Retriever 전체가 아니라 이것만 알면 테스트에서 가짜를 넣기 쉽다 */
export interface Searcher {
  hybridSearch(query: string, roles: readonly string[], k?: number, rrfK?: number): Promise<SearchHit[]>;
  /**
   * step08: 이 권한으로 볼 수 있는 조각 중 **벡터 유사도 최고값** (없으면 0). 관련성 문턱 확인용 (= 06 vector_search(k=1)).
   * 하이브리드 결과에 similarity 가 하나도 없을 때만 부른다 (질문을 한 번 더 임베딩하니까)
   */
  bestSimilarity(query: string, roles: readonly string[]): Promise<number>;
}

export class Retriever implements Searcher {
  constructor(
    private readonly pool: pg.Pool,
    private readonly embeddingClient: EmbeddingClient, // 문서 등록(step06)과 **같은 모델**이어야 비교가 된다
  ) {}

  async vectorSearch(queryVector: number[], roles: readonly string[], k: number): Promise<SearchHit[]> {
    const { rows } = await this.pool.query<SearchHit>(VECTOR_SQL, [toPgVector(queryVector), [...roles], k]);
    return rows.map(numberScore);
  }

  async keywordSearch(query: string, roles: readonly string[], k: number): Promise<SearchHit[]> {
    const words = keywordWords(query);
    if (words.length === 0) return []; // 빈 tsquery 는 오류 → 아예 안 부른다
    const { rows } = await this.pool.query<SearchHit>(KEYWORD_SQL, [words.join(' | '), [...roles], k]);
    return rows.map(numberScore);
  }

  /**
   * 질문 임베딩 1번 → 벡터 k*2 + 키워드 k*2 → RRF → 상위 k.
   * 트랜잭션 없음 (조회만, pool.query 마다 커넥션을 빌리고 바로 반납). 임베딩(외부 호출) 동안 커넥션을 잡지 않는다.
   * 어디서 실패하든(임베딩·DB) SearchUnavailableError 로 바꿔 던진다 → 503 stage "search".
   */
  async hybridSearch(query: string, roles: readonly string[], k = 4, rrfK = 60): Promise<SearchHit[]> {
    const started = Date.now();
    try {
      const [vector] = await this.embeddingClient.embed([query]);
      const embedMs = Date.now() - started;
      const vectorHits = await this.vectorSearch(vector!, roles, k * 2);
      const keywordHits = await this.keywordSearch(query, roles, k * 2);
      // step08: 벡터 목록에 있던 조각에는 벡터 유사도를 붙여 둔다 (RRF 점수와 따로) → 관련성 문턱에 쓴다
      const similarity = new Map(vectorHits.map((h) => [h.chunkId, h.score]));
      const hits = rrfFuse([vectorHits, keywordHits], k, rrfK).map((h) =>
        similarity.has(h.chunkId) ? { ...h, similarity: similarity.get(h.chunkId)! } : h,
      );
      log.info(
        `search roles=${roles.join(',')} k=${k} vector=${vectorHits.length} keyword=${keywordHits.length} hits=${hits.length} ` +
          `embedMs=${embedMs} totalMs=${Date.now() - started}`,
      );
      return hits;
    } catch (err) {
      throw new SearchUnavailableError(`검색 실패 (${Date.now() - started}ms): ${err instanceof Error ? err.message : String(err)}`, {
        cause: err,
      });
    }
  }

  async bestSimilarity(query: string, roles: readonly string[]): Promise<number> {
    const started = Date.now();
    try {
      const [vector] = await this.embeddingClient.embed([query]);
      const [best] = await this.vectorSearch(vector!, roles, 1);
      return best?.score ?? 0;
    } catch (err) {
      throw new SearchUnavailableError(`검색 실패 (${Date.now() - started}ms): ${err instanceof Error ? err.message : String(err)}`, {
        cause: err,
      });
    }
  }
}

/** pg 는 numeric/real 계산 결과를 경우에 따라 문자열로 준다 → number 로 맞춘다 */
function numberScore(hit: SearchHit): SearchHit {
  return { ...hit, score: Number(hit.score) };
}
