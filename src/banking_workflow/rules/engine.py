"""业务规则引擎"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Optional

from loguru import logger

from ..models.rules import (
    RuleAction,
    RuleActionType,
    RuleCondition,
    RuleDefinition,
    RuleResult,
    RuleSeverity,
    RuleSet,
)


class RuleEngine:
    """业务规则引擎 - 评估数据是否满足规则条件并触发动作

    规则语义:
    - 条件描述的是"触发规则"的情况（即问题场景）
    - logic="all": 所有条件都满足时，规则触发（不通过）
    - logic="any": 任一条件满足时，规则触发（不通过）
    """

    def __init__(self, ruleset: Optional[RuleSet] = None):
        self._rulesets: dict[str, RuleSet] = {}
        if ruleset:
            self.register_ruleset(ruleset)

    def register_ruleset(self, ruleset: RuleSet):
        self._rulesets[ruleset.name] = ruleset
        logger.info(f"Registered ruleset '{ruleset.name}' with {len(ruleset.rules)} rules")

    def get_ruleset(self, name: str) -> Optional[RuleSet]:
        return self._rulesets.get(name)

    def evaluate(self, data: Any, ruleset_name: str = "") -> list[RuleResult]:
        """对数据执行规则评估"""
        rules = self._collect_rules(ruleset_name)
        results = []
        records = self._normalize_data(data)

        for rule in rules:
            if not rule.enabled:
                continue

            passed = True
            failed_conditions = []

            for record in records:
                condition_results = self._evaluate_conditions(
                    rule.conditions, record
                )

                # 规则语义: 条件满足 = 触发规则 = 不通过
                if rule.logic == "all":
                    # ALL 条件都满足 -> 规则触发 -> 不通过
                    if condition_results["all_matched"]:
                        passed = False
                        failed_conditions = condition_results["matched_descriptions"]
                        break
                elif rule.logic == "any":
                    # ANY 条件满足 -> 规则触发 -> 不通过
                    if condition_results["any_matched"]:
                        passed = False
                        failed_conditions = condition_results["matched_descriptions"]
                        break

            rule_result = RuleResult(
                rule_id=rule.id,
                rule_name=rule.name,
                passed=passed,
                severity=rule.severity,
                message=(
                    f"Rule '{rule.name}' passed"
                    if passed
                    else f"Rule '{rule.name}' failed: {', '.join(failed_conditions[:3])}"
                ),
                triggered_actions=(
                    [] if passed else [a.model_dump() for a in rule.actions]
                ),
            )

            results.append(rule_result)
            log_level = (
                "info" if passed else self._severity_to_log_level(rule.severity)
            )
            getattr(logger, log_level)(
                f"Rule '{rule.name}': {'PASSED' if passed else 'FAILED'}"
            )

        return results

    def _collect_rules(self, ruleset_name: str) -> list[RuleDefinition]:
        rules = []
        if ruleset_name:
            rs = self._rulesets.get(ruleset_name)
            if rs:
                rules.extend(rs.get_enabled_rules())
        else:
            for rs in self._rulesets.values():
                rules.extend(rs.get_enabled_rules())
        return sorted(rules, key=lambda r: r.priority)

    def _normalize_data(self, data: Any) -> list[dict]:
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            if "records" in data and isinstance(data["records"], list):
                return data["records"]
            return [data]
        return []

    def _evaluate_conditions(
        self, conditions: list[RuleCondition], record: dict
    ) -> dict:
        """评估单个记录的所有条件"""
        matched = []
        any_matched = False
        all_matched = True
        failed = []  # 不满足条件的描述

        for cond in conditions:
            is_matched = self._evaluate_condition(cond, record)
            desc = f"{cond.field} {cond.operator} {cond.value}"
            if is_matched:
                matched.append(desc)
                any_matched = True
            else:
                all_matched = False
                failed.append(desc)

        return {
            "all_matched": all_matched,
            "any_matched": any_matched,
            "matched_descriptions": matched if matched else failed,
            "failed_descriptions": failed,
        }

    def _evaluate_condition(self, condition: RuleCondition, record: dict) -> bool:
        """评估单个条件 - 返回 True 表示条件满足（匹配）"""
        actual = record.get(condition.field)
        expected = condition.value

        try:
            if condition.operator == "eq":
                return str(actual) == str(expected)
            elif condition.operator == "neq":
                return str(actual) != str(expected)
            elif condition.operator == "gt":
                return float(actual or 0) > float(expected)
            elif condition.operator == "gte":
                return float(actual or 0) >= float(expected)
            elif condition.operator == "lt":
                return float(actual or 0) < float(expected)
            elif condition.operator == "lte":
                return float(actual or 0) <= float(expected)
            elif condition.operator == "contains":
                return str(expected).lower() in str(actual or "").lower()
            elif condition.operator == "not_contains":
                return str(expected).lower() not in str(actual or "").lower()
            elif condition.operator == "in":
                expected_list = expected if isinstance(expected, list) else [expected]
                return actual in expected_list
            elif condition.operator == "not_in":
                expected_list = expected if isinstance(expected, list) else [expected]
                return actual not in expected_list
            elif condition.operator == "between":
                if isinstance(expected, (list, tuple)) and len(expected) == 2:
                    try:
                        a = float(actual or 0)
                        return float(expected[0]) <= a <= float(expected[1])
                    except (ValueError, TypeError):
                        return False
                return False
            elif condition.operator == "regex":
                return bool(re.search(str(expected), str(actual or "")))
            elif condition.operator == "is_null":
                return actual is None or str(actual).strip() == ""
            elif condition.operator == "is_not_null":
                return actual is not None and str(actual).strip() != ""
            elif condition.operator == "date_diff_days":
                other_field = expected.get("field", "")
                op = expected.get("op", ">")
                days = int(expected.get("days", 0))
                other_val = record.get(other_field)
                if actual and other_val:
                    d1 = datetime.fromisoformat(str(actual))
                    d2 = datetime.fromisoformat(str(other_val))
                    diff = abs((d1 - d2).days)
                    if op == ">":
                        return diff > days
                    elif op == ">=":
                        return diff >= days
                    elif op == "<":
                        return diff < days
                return False
            return False
        except (TypeError, ValueError, AttributeError) as e:
            logger.debug(f"Condition evaluation error: {e}")
            return False

    def _severity_to_log_level(self, severity: RuleSeverity) -> str:
        mapping = {
            RuleSeverity.INFO: "info",
            RuleSeverity.WARNING: "warning",
            RuleSeverity.ERROR: "error",
            RuleSeverity.CRITICAL: "critical",
        }
        return mapping.get(severity, "info")
