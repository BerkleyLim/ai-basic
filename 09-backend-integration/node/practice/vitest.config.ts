import { defineConfig } from 'vitest/config';

// 채점 대상은 test/ 만. solutions/ 는 돌리지 않는다.
export default defineConfig({
  test: {
    include: ['test/**/*.test.ts'],
  },
});
