"""数据库连接器"""

from __future__ import annotations

import time
from typing import Any, Optional

from loguru import logger

from .base import BaseConnector
from ..models.data import QueryResult

# sqlalchemy 可选导入
try:
    from sqlalchemy import create_engine, text
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False
    logger.warning("sqlalchemy not installed. Database connector will not function.")


class DatabaseConnector(BaseConnector):
    """通用数据库连接器 (支持 PostgreSQL, MySQL, SQLite, Oracle 等)"""

    def __init__(self, config: dict[str, Any]):
        super().__init__(config)
        self._engine = None
        self._dsn = config.get("dsn", config.get("connection", ""))
        self._pool_size = config.get("pool_size", 5)
        self._max_overflow = config.get("max_overflow", 10)
        self._sqlite_path = config.get("sqlite_path", None)

    def _get_engine(self):
        if not HAS_SQLALCHEMY:
            raise RuntimeError("sqlalchemy is required for database connections. Install with: pip install sqlalchemy")

        if self._engine is None:
            # 如果指定了 sqlite 路径则使用 SQLite
            dsn = self._dsn
            if self._sqlite_path:
                dsn = f"sqlite:///{self._sqlite_path}"
            elif not dsn:
                dsn = "sqlite:///:memory:"

            self._engine = create_engine(
                dsn,
                pool_size=self._pool_size,
                max_overflow=self._max_overflow,
                echo=self.config.get("echo", False),
            )
        return self._engine

    async def query(self, query: str = "", params: Optional[dict] = None) -> QueryResult:
        """执行 SQL 查询"""
        import asyncio

        if not HAS_SQLALCHEMY:
            return QueryResult(
                success=False,
                source=self.name,
                rows=[],
                fields=[],
                error="sqlalchemy not installed",
            )

        start = time.time()
        try:
            engine = self._get_engine()
            loop = asyncio.get_event_loop()

            def _run():
                with engine.connect() as conn:
                    result = conn.execute(text(query or ""), parameters=params or {})
                    rows = [dict(row._mapping) for row in result]
                    return rows

            rows = await loop.run_in_executor(None, _run)
            elapsed = (time.time() - start) * 1000
            logger.info(f"Database query completed in {elapsed:.0f}ms, rows={len(rows)}")
            return self._build_result(rows, self.name, elapsed)

        except Exception as e:
            elapsed = (time.time() - start) * 1000
            logger.error(f"Database query failed: {e}")
            return QueryResult(
                success=False,
                source=self.name,
                rows=[],
                fields=[],
                error=str(e),
                execution_time_ms=elapsed,
            )

    async def test_connection(self) -> bool:
        if not HAS_SQLALCHEMY:
            return False
        try:
            engine = self._get_engine()
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info(f"Database connection OK: {self.name}")
            return True
        except Exception as e:
            logger.error(f"Database connection failed: {self.name} - {e}")
            return False
