"""数据转换处理器"""

from __future__ import annotations

from typing import Any, Optional

from loguru import logger

from ..models.data import DataRecord, QueryResult


class DataTransformer:
    """数据转换器 - 处理清洗、映射、聚合、计算"""

    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}

    def transform(self, data: Any, operations: list[dict]) -> dict:
        """执行一系列转换操作"""
        if isinstance(data, QueryResult):
            records = [row.cells for row in data.rows]
        elif isinstance(data, list):
            records = data
        else:
            records = data.get("rows", data) if isinstance(data, dict) else []

        result = {"records": records, "summary": {}, "errors": []}

        for op in operations:
            op_type = op.get("type", "")
            try:
                result = self._apply_operation(result, op)
                logger.debug(f"Applied transformation: {op_type}")
            except Exception as e:
                error_msg = f"Transform '{op_type}' failed: {e}"
                result["errors"].append(error_msg)
                logger.error(error_msg)

        result["total"] = len(result["records"])
        return result

    def _apply_operation(self, data: dict, op: dict) -> dict:
        op_type = op.get("type")
        records = data["records"]

        if op_type == "filter":
            field = op["field"]
            operator = op.get("operator", "eq")
            value = op.get("value")
            records = [r for r in records if self._compare(r.get(field), operator, value)]

        elif op_type == "select":
            fields = op["fields"]
            records = [{f: r.get(f) for f in fields} for r in records]

        elif op_type == "rename":
            mapping = op["mapping"]  # {old_name: new_name}
            records = [
                {mapping.get(k, k): v for k, v in r.items()} for r in records
            ]

        elif op_type == "add_field":
            field_name = op["field_name"]
            default_value = op.get("default_value")
            expression = op.get("expression")
            for r in records:
                if expression:
                    r[field_name] = self._eval_expression(expression, r)
                else:
                    r[field_name] = default_value

        elif op_type == "remove_field":
            fields = op["fields"] if isinstance(op["fields"], list) else [op["fields"]]
            records = [{k: v for k, v in r.items() if k not in fields} for r in records]

        elif op_type == "sort":
            field = op["field"]
            reverse = op.get("descending", False)
            records = sorted(records, key=lambda r: r.get(field) or "", reverse=reverse)

        elif op_type == "aggregate":
            group_by = op.get("group_by", [])
            agg_field = op["agg_field"]
            agg_func = op.get("func", "count")  # count, sum, avg, min, max
            records = self._aggregate(records, group_by, agg_field, agg_func)

        elif op_type == "fillna":
            field = op["field"]
            fill_value = op.get("value", "")
            for r in records:
                if r.get(field) is None or r.get(field) == "":
                    r[field] = fill_value

        elif op_type == "map_values":
            field = op["field"]
            mapping = op["mapping"]  # {old_value: new_value}
            default = op.get("default")
            for r in records:
                val = r.get(field)
                r[field] = mapping.get(val, default if default else val)

        elif op_type == "deduplicate":
            field = op.get("field")
            seen = set()
            deduped = []
            for r in records:
                key = r.get(field) if field else str(r)
                if key not in seen:
                    seen.add(key)
                    deduped.append(r)
            records = deduped

        data["records"] = records
        return data

    def _compare(self, actual: Any, operator: str, expected: Any) -> bool:
        try:
            if operator == "eq":
                return actual == expected
            elif operator == "neq":
                return actual != expected
            elif operator == "gt":
                return (actual or 0) > expected
            elif operator == "gte":
                return (actual or 0) >= expected
            elif operator == "lt":
                return (actual or 0) < expected
            elif operator == "lte":
                return (actual or 0) <= expected
            elif operator == "contains":
                return str(expected).lower() in str(actual or "").lower()
            elif operator == "in":
                return actual in (expected or [])
            elif operator == "not_in":
                return actual not in (expected or [])
            elif operator == "is_null":
                return actual is None or actual == ""
            elif operator == "is_not_null":
                return actual is not None and actual != ""
            return False
        except (TypeError, ValueError):
            return False

    def _aggregate(
        self,
        records: list[dict],
        group_by: list[str],
        agg_field: str,
        agg_func: str,
    ) -> list[dict]:
        groups = {}
        for r in records:
            key = tuple(r.get(g) for g in group_by) if group_by else ("__all__",)
            if key not in groups:
                groups[key] = []
            groups[key].append(r)

        result = []
        for key, group in groups.items():
            values = [r.get(agg_field, 0) or 0 for r in group]
            row = dict(zip(group_by, key)) if group_by else {}
            if agg_func == "count":
                row[f"{agg_func}_{agg_field}"] = len(values)
            elif agg_func == "sum":
                row[f"{agg_func}_{agg_field}"] = sum(values)
            elif agg_func == "avg":
                row[f"{agg_func}_{agg_field}"] = sum(values) / len(values) if values else 0
            elif agg_func == "min":
                row[f"{agg_func}_{agg_field}"] = min(values)
            elif agg_func == "max":
                row[f"{agg_func}_{agg_field}"] = max(values)
            result.append(row)

        return result

    def _eval_expression(self, expression: str, record: dict) -> Any:
        """简易表达式求值（安全子集）"""
        # 只支持基本的字段运算
        try:
            if " + " in expression:
                parts = expression.split(" + ")
                result = 0
                for p in parts:
                    p = p.strip()
                    val = record.get(p, 0) if not p.isdigit() else float(p)
                    result += float(val or 0)
                return result
            elif " - " in expression:
                parts = expression.split(" - ")
                result = float(record.get(parts[0].strip(), 0) or 0)
                for p in parts[1:]:
                    p = p.strip()
                    val = record.get(p, 0) if not p.isdigit() else float(p)
                    result -= float(val or 0)
                return result
            elif "concat(" in expression:
                import re
                match = re.match(r"concat\((.+)\)", expression)
                if match:
                    fields = [f.strip().strip("'\"") for f in match.group(1).split(",")]
                    return "".join(str(record.get(f, "")) for f in fields)
            return expression
        except Exception:
            return expression
