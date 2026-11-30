@AGENTS.md

## Claude Code 전용

- 역할 에이전트 (`.claude/agents/`): `tutor` (개념 설명), `practice-reviewer` (실습 리뷰), `ops-drill` (장애 훈련). 역할 지침 원본은 `.agents/roles/`.
- Skills (`.claude/skills` → `.agents/skills` 공유): `new-step` (Spring step 추가), `til` (학습 기록).
- 권한은 `.claude/settings.json` (공용). 내 PC 전용은 `.claude/settings.local.json` (커밋 안 함).
- 이 설정들이 무엇인지: [docs/ai-coding-tools.md](docs/ai-coding-tools.md)
