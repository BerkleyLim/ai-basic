"""support_py.customer_order 테이블 SQL (step04, Spring 의 CustomerOrder + Repository + OrderDataInitializer).

기존 주문 시스템 자리: 조회 SQL 만 있다 (INSERT 는 샘플 넣기용 init_schema 안에만).
샘플은 Spring 과 같은 3건 (02 MCP 서버의 support_data.py 데이터 + 배송완료일).
"""

from datetime import date

import psycopg

DDL = """
CREATE TABLE IF NOT EXISTS support_py.customer_order (
    id            BIGINT       PRIMARY KEY,   -- 주문번호: 기존 시스템 번호를 그대로 (IDENTITY 아님)
    customer_name VARCHAR(255) NOT NULL,
    item          VARCHAR(255) NOT NULL,
    quantity      INT          NOT NULL,
    status        VARCHAR(20)  NOT NULL,
    ordered_at    DATE         NOT NULL,
    delivered_at  DATE,                       -- 배송 전이면 NULL
    carrier_note  VARCHAR(255)
);
"""

SEED = [
    (1001, "김민수", "무선 이어폰", 1, "DELAYED", date(2026, 11, 21), None, "물류센터 출고 지연"),
    (1002, "김민수", "충전 케이블", 2, "DELIVERED", date(2026, 10, 2), date(2026, 10, 4), None),
    (1003, "이지은", "노트북 파우치", 1, "SHIPPING", date(2026, 11, 29), None, None),
]


def init_schema(conn: psycopg.Connection) -> None:
    """앱 시작 시 한 번: 테이블 생성 + 비어 있으면 샘플 3건 (support_py 스키마는 ticket 쪽이 먼저 만든다)."""
    with conn.transaction():
        conn.execute(DDL)
        if conn.execute("SELECT count(*) AS n FROM support_py.customer_order").fetchone()["n"] == 0:
            with conn.cursor() as cur:
                cur.executemany(
                    """INSERT INTO support_py.customer_order
                       (id, customer_name, item, quantity, status, ordered_at, delivered_at, carrier_note)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                    SEED,
                )


def find_by_customer(conn: psycopg.Connection, customer_name: str) -> list[dict]:
    # Spring: findByCustomerNameOrderByOrderedAtDesc (메서드 이름 = 쿼리) → 여기는 SQL 그대로
    return conn.execute(
        "SELECT * FROM support_py.customer_order WHERE customer_name = %s ORDER BY ordered_at DESC",
        (customer_name,),
    ).fetchall()


def find_by_id(conn: psycopg.Connection, order_id: int) -> dict | None:
    return conn.execute("SELECT * FROM support_py.customer_order WHERE id = %s", (order_id,)).fetchone()
