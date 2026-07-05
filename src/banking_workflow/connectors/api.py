"""HTTP API 连接器"""

from __future__ import annotations

import json
import time
from typing import Any, Optional

from loguru import logger

from .base import BaseConnector
from ..models.data import QueryResult

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False
    logger.warning("httpx not installed. API connector will not function.")


class APIConnector(BaseConnector):
    """HTTP API 连接器 (REST/SOAP/GraphQL)"""

    def __init__(self, config: dict[str, Any]):
        super().__init__(config)
        self._base_url = config.get("base_url", "")
        self._timeout = config.get("timeout", 30)
        self._auth = config.get("auth", None)
        self._headers = config.get("default_headers", {})

    async def query(
        self,
        query: str = "",
        params: Optional[dict] = None,
        method: str = "GET",
        endpoint: str = "",
        body: Optional[dict] = None,
    ) -> QueryResult:
        if not HAS_HTTPX:
            return QueryResult(
                success=False,
                source=self.name,
                rows=[],
                fields=[],
                error="httpx not installed",
            )

        start = time.time()
        url = f"{self._base_url}{endpoint}"

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                headers=self._headers,
                verify=self.config.get("verify_ssl", True),
            ) as client:
                if method.upper() == "GET":
                    resp = await client.get(url, params=params)
                elif method.upper() == "POST":
                    resp = await client.post(url, json=body or params)
                elif method.upper() == "PUT":
                    resp = await client.put(url, json=body or params)
                else:
                    resp = await client.request(method, url, json=body, params=params)

                resp.raise_for_status()
                data = resp.json()

            elapsed = (time.time() - start) * 1000

            rows = self._extract_rows(data)
            logger.info(f"API query completed in {elapsed:.0f}ms, rows={len(rows)}")
            return self._build_result(rows, self.name, elapsed)

        except Exception as e:
            elapsed = (time.time() - start) * 1000
            logger.error(f"API query failed: {e}")
            return QueryResult(
                success=False,
                source=self.name,
                rows=[],
                fields=[],
                error=str(e),
                execution_time_ms=elapsed,
            )

    def _extract_rows(self, data: Any) -> list[dict]:
        """从 API 响应中提取数据行列表"""
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("data", "results", "items", "records", "list", "rows"):
                if key in data and isinstance(data[key], list):
                    return data[key]
            return [data]
        return []

    async def test_connection(self) -> bool:
        if not HAS_HTTPX:
            return False
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(self._base_url)
                return resp.status_code < 500
        except Exception:
            return False
