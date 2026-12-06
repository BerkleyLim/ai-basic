#!/usr/bin/env bash
# Colab(우분투, root) 준비 스크립트 — 노트북 첫 셀들이 부른다. 여러 번 돌려도 된다 (이미 된 것은 건너뜀).
#
#   bash colab/setup.sh ollama models=qwen2.5:7b,bge-m3 pg
#
# 인자 (필요한 것만):
#   ollama          Ollama 설치 + 백그라운드 실행 (자체 LLM 서버, 내 PC 의 brew services 역할)
#   models=a,b      모델 받기 (ollama pull)
#   pg              PostgreSQL + pgvector (내 PC 의 docker compose postgres 역할). 포트 5433, ai/ai, DB ai_basic
#   k6              부하 도구 k6 (07)
#   node            Node.js 20+ (09 Node)
#   java            JDK 21 (09 Spring)
#
# 왜 Docker 가 아니라 직접 설치인가: Colab 에서는 Docker 를 못 쓴다. 대신 컨테이너가 하던 일을 그대로 흉내 낸다
#   (포트·계정·DB 이름을 내 PC 와 같게 → 저장소 코드의 기본값을 하나도 안 바꾸고 돈다).
set -euo pipefail

LOG=/content/setup-logs
mkdir -p "$LOG"
APT_UPDATED=0

say() { echo "▶ $*"; }

apt_install() {
  # update 실패(Colab 에 붙은 다른 저장소 문제 등)는 무시하고 설치를 시도한다
  if [ "$APT_UPDATED" = 0 ]; then apt-get -qq update > "$LOG/apt-update.log" 2>&1 || say "apt update 경고 (무시하고 진행, $LOG/apt-update.log)"; APT_UPDATED=1; fi
  DEBIAN_FRONTEND=noninteractive apt-get -qq install -y "$@" >> "$LOG/apt.log" 2>&1
}

wait_http() {  # wait_http URL 초
  for _ in $(seq "$2"); do curl -sf "$1" > /dev/null && return 0; sleep 1; done
  echo "✗ $1 가 $2초 안에 응답하지 않음" >&2; return 1
}

setup_ollama() {
  if ! command -v ollama > /dev/null; then
    say "Ollama 설치 (1~2분)"
    apt_install zstd pciutils lshw
    curl -fsSL https://ollama.com/install.sh | sh > "$LOG/ollama-install.log" 2>&1
  fi
  if ! curl -sf localhost:11434/api/version > /dev/null; then
    say "Ollama 시작 (백그라운드, 로그 $LOG/ollama.log)"
    # OLLAMA_CONTEXT_LENGTH=4096: 내 PC 측정과 같은 조건 (Ollama 는 버전·VRAM 에 따라 기본 컨텍스트가 다르다)
    OLLAMA_HOST=127.0.0.1:11434 OLLAMA_CONTEXT_LENGTH=4096 OLLAMA_KEEP_ALIVE=30m \
      nohup ollama serve > "$LOG/ollama.log" 2>&1 &
    wait_http localhost:11434/api/version 60
  fi
  say "Ollama $(curl -s localhost:11434/api/version)"
}

pull_models() {
  IFS=',' read -ra list <<< "$1"
  for m in "${list[@]}"; do
    say "모델 받기: $m"
    ollama pull "$m" > "$LOG/pull-${m//[:\/]/_}.log" 2>&1
  done
  ollama list
}

setup_pg() {
  if ! command -v pg_ctlcluster > /dev/null; then
    say "PostgreSQL 설치 (1분)"
    apt_install postgresql postgresql-contrib postgresql-server-dev-all build-essential git
  fi
  local ver; ver=$(ls /usr/lib/postgresql | sort -V | tail -1)
  if [ ! -f "/usr/share/postgresql/$ver/extension/vector.control" ]; then
    say "pgvector 빌드 (PostgreSQL $ver, 1분)"
    rm -rf /tmp/pgvector
    git -c advice.detachedHead=false clone -q --depth 1 --branch v0.8.0 https://github.com/pgvector/pgvector.git /tmp/pgvector
    make -C /tmp/pgvector > "$LOG/pgvector.log" 2>&1
    make -C /tmp/pgvector install >> "$LOG/pgvector.log" 2>&1
  fi
  local conf="/etc/postgresql/$ver/main/postgresql.conf"
  if ! grep -q "^port = 5433" "$conf"; then
    sed -i "s/^port = .*/port = 5433/" "$conf"   # 내 PC 의 docker compose 와 같은 포트
    service postgresql restart > /dev/null
  fi
  service postgresql start > /dev/null
  for _ in $(seq 30); do pg_isready -h localhost -p 5433 -q && break; sleep 1; done
  local psql_pg=(su postgres -c)
  if ! "${psql_pg[@]}" "psql -p 5433 -tAc \"SELECT 1 FROM pg_roles WHERE rolname='ai'\"" | grep -q 1; then
    # 실습 전용 계정 (내 PC 의 POSTGRES_USER/PASSWORD 와 같다). 확장 생성 때문에 SUPERUSER
    "${psql_pg[@]}" "psql -p 5433 -qc \"CREATE USER ai WITH PASSWORD 'ai' SUPERUSER\""
  fi
  if ! "${psql_pg[@]}" "psql -p 5433 -tAc \"SELECT 1 FROM pg_database WHERE datname='ai_basic'\"" | grep -q 1; then
    "${psql_pg[@]}" "createdb -p 5433 -O ai ai_basic"
  fi
  # 내 PC 의 infra/init.sql 과 같은 내용 (컨테이너 최초 기동 때 하던 일). 노트북만 올려도 되게 여기 직접 둔다
  PGPASSWORD=ai PGOPTIONS="-c client_min_messages=warning" psql -h localhost -p 5433 -U ai -d ai_basic -q -v ON_ERROR_STOP=1 <<'SQL'
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS support;
CREATE SCHEMA IF NOT EXISTS rag;
SQL
  say "PostgreSQL $ver + pgvector: $(PGPASSWORD=ai psql -h localhost -p 5433 -U ai -d ai_basic -tAc "SELECT extversion FROM pg_extension WHERE extname='vector'")"
}

setup_k6() {
  if ! command -v k6 > /dev/null; then
    local tag
    tag=$(curl -s https://api.github.com/repos/grafana/k6/releases/latest | grep -o '"tag_name": *"[^"]*"' | grep -o 'v[0-9.]*' || true)
    tag=${tag:-v1.3.0}
    say "k6 $tag 받기"
    curl -fsSL "https://github.com/grafana/k6/releases/download/$tag/k6-$tag-linux-amd64.tar.gz" | tar -xz -C /tmp
    mv "/tmp/k6-$tag-linux-amd64/k6" /usr/local/bin/k6
  fi
  k6 version
}

setup_node() {
  local major=0
  command -v node > /dev/null && major=$(node -p 'process.versions.node.split(".")[0]')
  if [ "$major" -lt 20 ]; then
    say "Node.js 22 설치"
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash - > "$LOG/node.log" 2>&1
    apt_install nodejs
  fi
  say "node $(node -v), npm $(npm -v)"
}

setup_java() {
  if ! java -version 2>&1 | grep -q '"21'; then
    say "JDK 21 설치 (1~2분)"
    apt_install openjdk-21-jdk-headless
    update-alternatives --set java "$(update-alternatives --list java | grep 21 | head -1)" > /dev/null
  fi
  java -version 2>&1 | head -1
}

for arg in "$@"; do
  case "$arg" in
    ollama) setup_ollama ;;
    models=*) pull_models "${arg#models=}" ;;
    pg) setup_pg ;;
    k6) setup_k6 ;;
    node) setup_node ;;
    java) setup_java ;;
    *) echo "모르는 인자: $arg" >&2; exit 2 ;;
  esac
done
say "준비 끝"
