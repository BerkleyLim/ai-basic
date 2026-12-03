import { createSseParser } from '../public/js/sse.js';
import { sseCases } from '../test-support/sse-cases.js';

sseCases(createSseParser);
