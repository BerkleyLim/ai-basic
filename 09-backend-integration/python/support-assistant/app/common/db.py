"""DB 연결 (Spring 의 DataSource + TransactionTemplate 역할).

연결 풀(psycopg_pool)이 이 conda env 에 없어서, 연습용으로 **필요할 때 연결을 열고 바로 닫는다**.
운영이라면 psycopg_pool.ConnectionPool 로 바꾼다 (HikariCP 와 같은 역할). 사용하는 쪽 코드는 그대로.

핵심 규칙 (step01~): 연결은 **짧게** 잡는다. LLM 을 부르는 동안에는 연결을 들고 있지 않는다.
  - Spring: open-in-view=false + LLM 호출은 @Transactional 밖
  - 여기  : `with db.connection()` 블록을 LLM 호출 전에 끝낸다
"""

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


class Database:
    def __init__(self, url: str):
        self._url = url

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection]:
        # autocommit=True: 조회는 문장 하나로 끝(= readOnly 트랜잭션처럼 가볍게).
        # 쓰기는 `with conn.transaction():` 으로 BEGIN/COMMIT 을 명시 (예외 나면 ROLLBACK).
        with psycopg.connect(self._url, autocommit=True, row_factory=dict_row, connect_timeout=5) as conn:
            yield conn
