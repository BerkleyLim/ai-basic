# step09: Node 완성본 이미지 (빌드 컨텍스트 = 이 폴더)
#   cd 09-backend-integration/node/support-assistant
#   docker build -t support-assistant-node:0.9 .
#   docker run --rm -p 8091:8091 \
#     -e DATABASE_URL=postgres://ai:ai@host.docker.internal:5433/ai_basic \
#     -e LOCAL_LLM_BASE_URL=http://host.docker.internal:11434/v1 \
#     -e EMBEDDING_BASE_URL=http://host.docker.internal:11434/v1 \
#     support-assistant-node:0.9
#
# 멀티 스테이지 (= Spring 이면 Gradle 빌드 스테이지 → JRE 실행 스테이지):
#   1) build  : npm ci (lock 그대로, dev 포함) → tsc 타입 검사 → esbuild 로 src 를 dist/server.js 한 파일로
#   2) runtime: npm ci --omit=dev (express·pg·prom-client 등 실행 의존성만) + dist + docs → node 로 실행 (tsx 없음)
# 폐쇄망이면: 인터넷 PC 에서 빌드 → docker save → 반입 → docker load (08 과 같다)

# ── 1) 빌드 ──
FROM node:20.20.1-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json ./
COPY src/ src/
COPY test/ test/
COPY scripts/ scripts/
COPY eval/ eval/
# 타입 오류가 있으면 이미지를 만들지 않는다 (tsconfig include 가 test·eval 까지 본다)
RUN npx tsc --noEmit && npm run build

# ── 2) 실행 ──
FROM node:20.20.1-bookworm-slim AS runtime
ENV NODE_ENV=production \
    PORT=8091 \
    SAMPLE_DOCS_DIR=/app/docs
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY --from=build /app/dist/ dist/
COPY docs/ docs/

# root 로 돌리지 않는다 (공식 node 이미지에 있는 uid 1000 사용자 node)
USER node

EXPOSE 8091
# liveness 로 (의존성은 안 본다 → LLM 이 죽어도 컨테이너를 unhealthy·재시작으로 만들지 않는다). Node 20 내장 fetch 로, curl 설치 없이
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:'+(process.env.PORT||8091)+'/health/live').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"]
CMD ["node", "dist/server.js"]
