"""step10 후속: 운영 중 DB 장애 → 503 + stage="db" (세 언어 같은 모양), 처리 못 한 예외 → 500 Problem Details.

컨테이너 실측(DB 를 운영 중에 내림)에서 GET /tickets 가 Python 은 text/plain 500, Node 는 500 Problem Details,
Spring 은 36초 뒤 Boot 기본 JSON 500 이었다 → 503 + stage 로 맞춘다.

실행: python -m pytest tests/test_db_errors.py
"""
import psycopg
from fastapi.testclient import TestClient

from app.dependencies import get_ticket_service
from app.main import app


class DeadDbTickets:
    def find_all(self):
        raise psycopg.OperationalError("connection failed: Connection refused")

    def get(self, ticket_id: int):
        raise RuntimeError("버그 흉내")


def test_DB_연결_실패는_503_stage_db():
    app.dependency_overrides[get_ticket_service] = lambda: DeadDbTickets()
    try:
        res = TestClient(app).get("/tickets")
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 503
    assert res.headers["content-type"].startswith("application/problem+json")
    body = res.json()
    assert body["stage"] == "db"
    assert "DB" in body["detail"]
    assert "Connection refused" not in body["detail"]   # 내부 원인은 로그에만


def test_처리_못한_예외도_500_ProblemDetail():
    app.dependency_overrides[get_ticket_service] = lambda: DeadDbTickets()
    try:
        res = TestClient(app, raise_server_exceptions=False).get("/tickets/1")
    finally:
        app.dependency_overrides.clear()
    assert res.status_code == 500
    assert res.headers["content-type"].startswith("application/problem+json")
    assert res.json()["detail"] == "서버 오류입니다."
    assert "버그 흉내" not in res.text
