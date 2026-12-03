/**
 * 아주 작은 로거 (= @Slf4j 의 log.info / log.warn / log.error).
 * 실무에서는 pino 같은 JSON 로거를 쓰지만, 학습용이라 의존성을 늘리지 않는다.
 */
function line(level: string, message: string): string {
  return `${new Date().toISOString()} ${level.padEnd(5)} ${message}`;
}

export const log = {
  info: (message: string) => console.log(line('INFO', message)),
  warn: (message: string) => console.warn(line('WARN', message)),
  error: (message: string, err?: unknown) => {
    console.error(line('ERROR', message));
    if (err instanceof Error && err.stack) console.error(err.stack);
  },
  /**
   * step09: 구조화 로그 한 줄 (JSON). 사람이 읽는 줄과 섞여도 `grep '"event":"draft"'` 나 jq 로 골라낼 수 있다.
   * 로그 수집기(Loki, ELK)는 필드로 검색·집계한다 (예: outcome="search_error" 인 줄의 stage 분포).
   */
  event: (level: 'INFO' | 'ERROR', fields: Record<string, unknown>) => {
    const text = JSON.stringify({ ts: new Date().toISOString(), level, ...fields });
    if (level === 'ERROR') console.error(text);
    else console.log(text);
  },
};
