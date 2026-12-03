/**
 * Step07 실습: 하이브리드 검색의 RRF (Reciprocal Rank Fusion) 합치기
 *
 * 배경: 벡터 검색(뜻이 비슷한 조각)과 키워드 검색(같은 단어가 든 조각)은 잘 찾는 게 다르다 → 둘 다 돌려서 합친다.
 *       그런데 점수 단위가 다르다: 벡터 = 유사도 0~1, 키워드 = ts_rank 0.0x. 그냥 더하면 벡터가 늘 이긴다.
 *       RRF 는 점수 대신 **순위**만 쓴다: score = Σ 1 / (rrfK + 순위)   (순위는 1 부터, rrfK 기본 60)
 *       두 목록 모두에 있는 조각은 점수가 두 번 더해져 위로 올라간다.
 *
 * 할 일: TODO 를 채워서 test/step07/rrf.test.ts 를 전부 초록으로.
 *   npx vitest run test/step07
 * 막히면: solutions/step07/rrf.ts,
 *        완성본: node/support-assistant/src/rag/retriever.ts 의 rrfFuse, 원본: 04-rag/retriever.py 의 hybrid_search
 */

export interface Hit {
  chunkId: number;
  title: string;
  /** 입력: 각 검색의 점수 (쓰지 않는다) / 출력: RRF 점수 */
  score: number;
}

/**
 * 여러 검색 결과 목록(각각 점수 내림차순)을 RRF 로 합쳐 상위 k 개.
 *
 * 규칙 (테스트가 확인한다):
 *   - 같은 조각 = 같은 chunkId. 결과의 hit 는 **처음 나온 것**에 score 만 RRF 점수로 바꾼 **복사본** (입력은 바꾸지 않는다)
 *   - 점수 내림차순. 동점이면 **먼저 들어온 순서** (첫 목록 1위 → 둘째 목록 1위 → ...)
 *   - k 개로 자른다. 목록이 다 비어 있으면 빈 배열
 *
 * 힌트: Map 은 넣은 순서를 기억한다 (= Java LinkedHashMap). Array.prototype.sort 는 안정 정렬이다 (동점이면 원래 순서 유지).
 */
export function rrfFuse(lists: Hit[][], k: number, rrfK = 60): Hit[] {
  // TODO 1: chunkId → 합친 hit 를 담을 Map
  // TODO 2: 목록마다, 순위(1부터)마다 1 / (rrfK + 순위) 를 더한다. 처음 보는 chunkId 면 { ...hit, score: 0 } 에서 시작
  // TODO 3: 점수 내림차순 정렬 → 앞에서 k 개
  void lists;
  void k;
  void rrfK;
  throw new Error('TODO');
}
