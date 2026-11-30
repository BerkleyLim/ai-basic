# 학습 방법

제로 베이스에서 "읽고 끝"이 아니라 **손으로 익히기** 위한 루틴.

## 단계마다 하는 순서

```
1. 개념 읽기      00-concepts 의 해당 항목 + 단계 README 의 "핵심 개념"
2. 예제 실행      예제 파일을 위에서부터 읽고 → 실행 → 결과 확인
3. 실습 풀기      practice/ 의 TODO 채우기 (막히면 예제 = 정답 참고)
4. 바꿔보기       값/프롬프트/옵션을 하나씩 바꾸고 결과가 어떻게 변하는지 관찰
5. 기록하기       docs/til/ 에 배운 것, 헷갈린 것, 에러 해결을 남김
6. 체크리스트     단계 README 의 체크리스트 전부 체크되면 다음 단계
```

## 폴더 구조와 역할

```
ai-basic/
├── 00-concepts/         개념 용어집 (먼저 읽기)
├── 01-llm-api/
│   ├── README.md        단계 설명 + 개념 + 체크리스트
│   ├── 01_basic.py ...  예제 (= 정답 코드, 주석에 개념 설명)
│   └── practice/        실습 (TODO 를 직접 채움)
├── 02 ~ 07/             다음 단계들 (같은 구조로 채워나감)
├── docs/
│   ├── roadmap.md       전체 로드맵
│   ├── setup.md         환경 설정 / 실행 / 에러 해결
│   ├── integration-java-node.md   기존 Java / Node 프로젝트에 붙이기
│   ├── notes/           실무 경험 기반 설계 노트
│   └── til/             내 학습 기록
├── docker-compose.yml   PostgreSQL(pgvector) + Redis
└── infra/init.sql       DB 초기화 SQL
```

## 실습 팁

- **예제 파일 상단 주석부터** 읽는다. 무엇을 배우는 파일인지 적혀 있다.
- 에러가 나면 바로 고치기 전에 **에러 메시지를 til 에 복사**해두면, 다음에 같은 에러를 만났을 때 빠르다.
- API 호출은 돈이 든다. 연습할 때는 `effort: low`, 짧은 질문으로. (01 단계 전체를 돌려도 보통 몇백 원 수준)
- Java 로 치면 무엇인지 비교하면서 보면 빨리 익는다. ([setup.md 비교표](setup.md#0-javaspring-개발자를-위한-비교))

## 기록 남기기 (TIL)

`docs/til/` 에 날짜별로 남긴다. 템플릿: [docs/til/_template.md](til/_template.md)

```bash
cp docs/til/_template.md docs/til/2026-12-01.md
```
