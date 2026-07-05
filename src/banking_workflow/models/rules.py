"""业务规则模型"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class RuleSeverity(str, Enum):
    """规则严重级别"""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class RuleActionType(str, Enum):
    """规则触发后的动作类型"""

    FLAG = "flag"  # 标记问题
    BLOCK = "block"  # 阻止流程
    NOTIFY = "notify"  # 发送通知
    AUTO_CORRECT = "auto_correct"  # 自动修正
    REQUIRE_APPROVAL = "require_approval"  # 要求人工审批
    TRANSFORM = "transform"  # 转换数据
    CALCULATE = "calculate"  # 计算衍生字段


class RuleCondition(BaseModel):
    """规则条件"""

    field: str  # 数据字段名
    operator: str  # eq, neq, gt, gte, lt, lte, contains, in, not_in, between, regex, is_null
    value: Any  # 比较值
    value_type: str = "literal"  # literal, field, expression


class RuleAction(BaseModel):
    """规则触发的动作"""

    action_type: RuleActionType
    message: str = ""
    target_field: Optional[str] = None
    target_value: Any = None
    notify_to: list[str] = Field(default_factory=list)
    escalate_after_minutes: int = 0


class RuleDefinition(BaseModel):
    """规则定义"""

    id: str = ""
    name: str
    description: str = ""
    severity: RuleSeverity = RuleSeverity.WARNING
    conditions: list[RuleCondition] = Field(default_factory=list)
    logic: str = "all"  # all (AND), any (OR)
    actions: list[RuleAction] = Field(default_factory=list)
    enabled: bool = True
    priority: int = 100  # 数字越小优先级越高
    category: str = "general"  # 规则分类
    tags: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    version: str = "1.0"


class RuleResult(BaseModel):
    """规则检查结果"""

    rule_id: str
    rule_name: str
    passed: bool
    severity: RuleSeverity = RuleSeverity.WARNING
    message: str = ""
    triggered_actions: list[dict] = Field(default_factory=list)
    evaluated_data: Optional[dict] = None


class RuleSet(BaseModel):
    """规则集合"""

    name: str
    description: str = ""
    rules: list[RuleDefinition] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)

    def add_rule(self, rule: RuleDefinition):
        self.rules.append(rule)

    def get_rules_by_category(self, category: str) -> list[RuleDefinition]:
        return [r for r in self.rules if r.category == category and r.enabled]

    def get_enabled_rules(self) -> list[RuleDefinition]:
        return [r for r in self.rules if r.enabled]
