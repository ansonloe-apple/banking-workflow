"""文件连接器 (CSV, Excel, JSON)"""

from __future__ import annotations

import csv
import io
import json
import time
from pathlib import Path
from typing import Any, Optional

from loguru import logger

from .base import BaseConnector
from ..models.data import QueryResult


class FileConnector(BaseConnector):
    """文件读取连接器"""

    def __init__(self, config: dict[str, Any]):
        super().__init__(config)
        self._file_path = config.get("file_path", "")
        self._file_type = config.get("file_type", "csv")

    async def query(self, query: str = "", params: Optional[dict] = None) -> QueryResult:
        start = time.time()
        path = Path(self._file_path)

        if not path.exists():
            return QueryResult(
                success=False,
                source=self.name,
                rows=[],
                fields=[],
                error=f"File not found: {self._file_path}",
            )

        try:
            rows = await self._read_file(path)
            elapsed = (time.time() - start) * 1000
            logger.info(f"File read completed in {elapsed:.0f}ms, rows={len(rows)}")
            return self._build_result(rows, self.name, elapsed)
        except Exception as e:
            elapsed = (time.time() - start) * 1000
            logger.error(f"File read failed: {e}")
            return QueryResult(
                success=False,
                source=self.name,
                rows=[],
                fields=[],
                error=str(e),
                execution_time_ms=elapsed,
            )

    async def _read_file(self, path: Path) -> list[dict]:
        """根据文件类型读取数据"""
        ext = self._file_type.lower() or path.suffix.lower().lstrip(".")

        if ext in ("csv", "txt"):
            return self._read_csv(path)
        elif ext in ("xls", "xlsx"):
            return self._read_excel(path)
        elif ext == "json":
            return self._read_json(path)
        elif ext == "jsonl":
            return self._read_jsonl(path)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

    def _read_csv(self, path: Path) -> list[dict]:
        import asyncio

        # CSV 读取是 IO 密集但非 CPU 密集，小文件可以直接读
        with open(path, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            return list(reader)

    def _read_excel(self, path: Path) -> list[dict]:
        import pandas as pd

        df = pd.read_excel(path, dtype=str)
        df = df.where(pd.notna(df), None)
        return df.to_dict(orient="records")

    def _read_json(self, path: Path) -> list[dict]:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("data", "results", "items", "records"):
                if key in data and isinstance(data[key], list):
                    return data[key]
            return [data]
        return []

    def _read_jsonl(self, path: Path) -> list[dict]:
        rows = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows

    async def test_connection(self) -> bool:
        return Path(self._file_path).exists()
