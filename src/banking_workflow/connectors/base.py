"""连接器基类"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from ..models.data import DataField, FieldType, QueryResult, DataRow


class BaseConnector(ABC):
    """数据连接器基类"""

    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.name = config.get("name", "unnamed_connector")

    @abstractmethod
    async def query(self, query: str, params: Optional[dict] = None) -> QueryResult:
        """执行查询"""
        ...

    @abstractmethod
    async def test_connection(self) -> bool:
        """测试连接"""
        ...

    def _build_result(
        self,
        rows: list[dict],
        source: str,
        execution_ms: Optional[float] = None,
    ) -> QueryResult:
        """将原始行数据转为 QueryResult"""
        if not rows:
            return QueryResult(
                success=True,
                source=source,
                rows=[],
                fields=[],
                total_rows=0,
                execution_time_ms=execution_ms,
            )

        # 从第一行推断字段
        fields = []
        for key, value in rows[0].items():
            ftype = self._infer_type(value)
            fields.append(DataField(name=key, display_name=key, field_type=ftype))

        data_rows = [
            DataRow(cells=row, row_number=i + 1) for i, row in enumerate(rows)
        ]

        return QueryResult(
            success=True,
            source=source,
            rows=data_rows,
            fields=fields,
            total_rows=len(rows),
            execution_time_ms=execution_ms,
        )

    def _infer_type(self, value: Any) -> FieldType:
        if value is None:
            return FieldType.STRING
        if isinstance(value, bool):
            return FieldType.BOOLEAN
        if isinstance(value, int):
            return FieldType.INTEGER
        if isinstance(value, float):
            return FieldType.FLOAT
        if isinstance(value, str):
            return FieldType.STRING
        return FieldType.STRING
