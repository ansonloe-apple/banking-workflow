"""数据校验器"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Optional

from loguru import logger

from ..models.data import DataField, FieldType, QueryResult


class DataValidator:
    """数据质量校验"""

    @staticmethod
    def validate(
        data: QueryResult,
        rules: list[dict],
    ) -> dict:
        """对查询结果执行数据质量校验"""
        issues = []
        rows = [row.cells for row in data.rows]

        for rule in rules:
            rule_type = rule.get("type", "")
            field = rule.get("field", "")

            if rule_type == "required":
                for i, row in enumerate(rows):
                    if row.get(field) is None or str(row.get(field, "")).strip() == "":
                        issues.append(
                            {
                                "row": i + 1,
                                "field": field,
                                "rule": "required",
                                "message": f"Field '{field}' is required",
                                "value": row.get(field),
                            }
                        )

            elif rule_type == "unique":
                seen = set()
                for i, row in enumerate(rows):
                    val = row.get(field)
                    if val is not None and val != "":
                        if val in seen:
                            issues.append(
                                {
                                    "row": i + 1,
                                    "field": field,
                                    "rule": "unique",
                                    "message": f"Duplicate value '{val}' in field '{field}'",
                                    "value": val,
                                }
                            )
                        seen.add(val)

            elif rule_type == "range":
                min_val = rule.get("min")
                max_val = rule.get("max")
                for i, row in enumerate(rows):
                    val = row.get(field)
                    try:
                        num_val = float(val) if val is not None else None
                        if num_val is not None:
                            if min_val is not None and num_val < min_val:
                                issues.append(
                                    {
                                        "row": i + 1,
                                        "field": field,
                                        "rule": "range",
                                        "message": f"Value {num_val} below minimum {min_val}",
                                        "value": val,
                                    }
                                )
                            if max_val is not None and num_val > max_val:
                                issues.append(
                                    {
                                        "row": i + 1,
                                        "field": field,
                                        "rule": "range",
                                        "message": f"Value {num_val} exceeds maximum {max_val}",
                                        "value": val,
                                    }
                                )
                    except (ValueError, TypeError):
                        pass

            elif rule_type == "pattern":
                pattern = rule.get("pattern", "")
                for i, row in enumerate(rows):
                    val = str(row.get(field, ""))
                    if val and not re.match(pattern, val):
                        issues.append(
                            {
                                "row": i + 1,
                                "field": field,
                                "rule": "pattern",
                                "message": f"Value '{val}' does not match pattern '{pattern}'",
                                "value": val,
                            }
                        )

            elif rule_type == "type_check":
                expected_type = rule.get("expected_type", "string")
                for i, row in enumerate(rows):
                    val = row.get(field)
                    if val is not None and val != "":
                        if not DataValidator._check_type(val, expected_type):
                            issues.append(
                                {
                                    "row": i + 1,
                                    "field": field,
                                    "rule": "type_check",
                                    "message": f"Value '{val}' is not of type '{expected_type}'",
                                    "value": val,
                                }
                            )

        result = {
            "total_rows": len(rows),
            "total_issues": len(issues),
            "pass_rate": (1 - len(issues) / max(len(rows) * (len(rules) or 1), 1)) * 100,
            "issues": issues,
        }
        logger.info(
            f"Validation completed: {result['pass_rate']:.1f}% pass rate, "
            f"{result['total_issues']} issues"
        )
        return result

    @staticmethod
    def _check_type(value: Any, expected_type: str) -> bool:
        try:
            if expected_type in ("int", "integer"):
                float(value)
                return str(value).isdigit() or (isinstance(value, (int, float)))
            elif expected_type in ("float", "decimal", "number"):
                float(value)
                return True
            elif expected_type == "date":
                datetime.strptime(str(value), "%Y-%m-%d")
                return True
            elif expected_type == "datetime":
                datetime.fromisoformat(str(value))
                return True
            elif expected_type == "bool":
                return str(value).lower() in ("true", "false", "1", "0", "yes", "no")
            elif expected_type == "string":
                return isinstance(value, str)
            return True
        except (ValueError, TypeError):
            return False
