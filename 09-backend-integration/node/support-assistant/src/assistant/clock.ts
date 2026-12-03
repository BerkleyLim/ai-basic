import type { LocalDate } from '../order/order';

/**
 * 오늘 날짜 (step04, = ClockConfig 의 Clock Bean). 생성자로 주입 → 테스트에서 고정 날짜로 바꿔 끼운다.
 * 함수 하나면 충분하다: () => '2026-12-03'
 */
export type Today = () => LocalDate;

/**
 * 시스템 시간대 기준 오늘 (= Clock.systemDefaultZone()).
 * 주의: new Date().toISOString().slice(0, 10) 은 **UTC 날짜**다 → 한국 시간 00:00~09:00 에는 어제가 된다.
 * 그래서 getFullYear/getMonth/getDate (로컬 시간대) 로 만든다.
 */
export const systemToday: Today = () => {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};
