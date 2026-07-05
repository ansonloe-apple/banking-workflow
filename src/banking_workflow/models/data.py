"""数据模型：查询结果、数据记录等"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class FieldType(str, Enum):
    """字段数据类型"""

    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    DECIMAL = "decimal"
    CURRENCY = "currency"


class DataField(BaseModel):
    """数据字段定义"""

    name: str
    display_name: str = ""
    field_type: FieldType = FieldType.STRING
    nullable: bool = True
    description: str = ""
    format: Optional[str] = None  # 如日期格式 "YYYY-MM-DD"


class DataRow(BaseModel):
    """单行数据"""

    cells: dict[str, Any] = Field(default_factory=dict)
    row_number: int = 0


class DataSource(BaseModel):
    """数据源定义"""

    name: str
    source_type: str  # database, api, file, csv, excel
    connection_config: dict[str, Any] = Field(default_factory=dict)
    query_template: Optional[str] = None
    parameters: dict[str, Any] = Field(default_factory=dict)


class QueryResult(BaseModel):
    """查询结果封装"""

    success: bool
    source: str
    rows: list[DataRow] = Field(default_factory=list)
    fields: list[DataField] = Field(default_factory=list)
    total_rows: int = 0
    execution_time_ms: Optional[float] = None
    error: Optional[str] = None
    raw_data: Any = None

    def to_dataframe(self):
        """转换为 pandas DataFrame"""
        import pandas as pd

        records = [row.cells for row in self.rows]
        return pd.DataFrame(records)

    def to_dict_list(self) -> list[dict]:
        return [row.cells for row in self.rows]


class DataRecord(BaseModel):
    """统一数据记录（处理后的结构化数据）"""

    record_id: str = ""
    source: str = ""
    fields: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.now)
