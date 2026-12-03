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
};
