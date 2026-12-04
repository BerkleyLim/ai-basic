# step09: Spring 완성본 이미지 — 멀티 스테이지 (빌드: JDK + Gradle → 실행: JRE 만)
#
#   빌드 컨텍스트 = 이 폴더 (09-backend-integration/spring/support-assistant). 저장소 루트 파일은 안 쓴다
#     docker build -t support-assistant-spring:step09 .
#   실행 (호스트의 DB 5433 · Ollama 11434 를 쓴다):
#     docker run --rm -p 8090:8090 --add-host=host.docker.internal:host-gateway support-assistant-spring:step09
#
# PC 부하가 높아 이미지 안 Gradle 빌드가 너무 오래 걸리면 → Dockerfile.jar (호스트에서 만든 bootJar 를 복사하는 단일 스테이지)
# 실측 (2026-12-04, 부하 평균 43~54): 처음 292초, 소스만 바뀌면 의존성 층 캐시, 변경 없으면 7초. 09 compose 는 이 파일을 쓴다
# BuildKit 이 베이스 이미지 메타데이터에서 수백 초 멈추면 → 자격 증명 도우미(docker-credential-desktop) PATH 문제 (step09 실측 5)
#
# 의존성 버전: build.gradle 에 동적 버전(+, latest)이 없고 Spring Boot BOM 이 나머지를 고정한다 → 같은 build.gradle 이면 같은 jar.
#   (npm ci / requirements.lock.txt 자리. 더 엄격히 하려면 Gradle dependency locking — gradle.lockfile, 실습 과제)

# ---- 1단계: 빌드 ----
FROM eclipse-temurin:21.0.13.1_2-jdk-noble AS build
WORKDIR /src
# 빌드 설정만 먼저 복사 → 의존성 다운로드 레이어가 소스 변경과 무관하게 캐시된다 (pom.xml 먼저 복사하는 Maven 요령과 같다)
COPY gradlew settings.gradle build.gradle ./
COPY gradle/ gradle/
RUN --mount=type=cache,target=/root/.gradle ./gradlew --no-daemon -q dependencies --configuration runtimeClasspath > /dev/null
COPY src/main/ src/main/
RUN --mount=type=cache,target=/root/.gradle ./gradlew --no-daemon -q bootJar -x test \
 && cp build/libs/support-assistant-0.0.1-SNAPSHOT.jar /app.jar

# ---- 2단계: 실행 (JDK·Gradle·소스 없이 JRE + jar 만) ----
FROM eclipse-temurin:21.0.13.1_2-jre-alpine
# root 로 돌리지 않는다 (컨테이너가 뚫려도 호스트 쪽 권한을 덜 준다)
RUN addgroup -S app && adduser -S -G app app
WORKDIR /app
COPY --from=build --chown=app:app /app.jar app.jar
USER app

# 설정은 환경변수로 (application.yml 의 ${...} 와 Spring relaxed binding). 컨테이너 안의 localhost 는 컨테이너 자신이다
ENV SPRING_DATASOURCE_URL=jdbc:postgresql://host.docker.internal:5433/ai_basic \
    LOCAL_LLM_BASE_URL=http://host.docker.internal:11434/v1 \
    EMBEDDING_BASE_URL=http://host.docker.internal:11434/v1 \
    JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75"

EXPOSE 8090
# HEALTHCHECK 는 liveness 로 (의존성 안 봄). readiness 로 하면 LLM 이 죽었을 때 컨테이너가 unhealthy → 재시작 루프
HEALTHCHECK --interval=15s --timeout=5s --start-period=90s --retries=3 \
  CMD wget -qO /dev/null http://127.0.0.1:8090/health/live || exit 1
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
