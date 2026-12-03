/**
 * Step07 정답: RRF 합치기 (완성본 node/support-assistant/src/rag/retriever.ts 의 rrfFuse 와 같다).
 * src/step07/rrf.ts 에 통째로 복사해도 테스트가 통과한다.
 */

export interface Hit {
  chunkId: number;
  title: string;
  score: number;
}

export function rrfFuse(lists: Hit[][], k: number, rrfK = 60): Hit[] {
  const fused = new Map<number, Hit>(); // 넣은 순서 유지 = Python dict
  for (const results of lists) {
    results.forEach((hit, i) => {
      const prev = fused.get(hit.chunkId) ?? { ...hit, score: 0 }; // 복사본 (입력을 바꾸지 않는다)
      fused.set(hit.chunkId, { ...prev, score: prev.score + 1 / (rrfK + i + 1) }); // 순위 = i + 1
    });
  }
  // sort 는 안정 정렬 → 동점이면 Map 에 먼저 들어온 순서
  return [...fused.values()].sort((a, b) => b.score - a.score).slice(0, Math.max(k, 0));
}
