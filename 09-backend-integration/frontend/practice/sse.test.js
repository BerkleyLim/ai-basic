// 연습장 step10 채점: npm run practice
// 정답으로 돌려 보기:   SSE_IMPL=./solutions/sse.js npm run practice
import { sseCases } from '../test-support/sse-cases.js';

const { createSseParser } = await import(process.env.SSE_IMPL ?? './sse.js');
sseCases(createSseParser);
