"""工作流构建器 - 提供链式 API 构建工作流"""

from __future__ import annotations

from typing import Any, Optional

from ..models.workflow import WorkflowSpec
from ..models.rules import RuleDefinition


class WorkflowBuilder:
    """工作流构建器，支持链式调用"""

    def __init__(self, name: str):
        self._spec = WorkflowSpec(name=name)
        self._task_seq = 0

    def describe(self, description: str) -> "WorkflowBuilder":
        self._spec.description = description
        return self

    def version(self, version: str) -> "WorkflowBuilder":
        self._spec.version = version
        return self

    def tag(self, *tags: str) -> "WorkflowBuilder":
        self._spec.tags.extend(tags)
        return self

    def timeout(self, minutes: int) -> "WorkflowBuilder":
        self._spec.timeout_minutes = minutes
        return self

    # ── 任务构建 ──

    def _add_task(self, task_type: str, name: str, **kwargs) -> "WorkflowBuilder":
        self._task_seq += 1
        task = {
            "name": name or f"{task_type}_{self._task_seq}",
            "type": task_type,
            **kwargs,
        }
        self._spec.tasks.append(task)
        return self

    def query_database(
        self,
        name: str = "",
        connection: str = "",
        sql: str = "",
        params: Optional[dict] = None,
        dsn: str = "",
        depends_on: Optional[list[str]] = None,
    ) -> "WorkflowBuilder":
        """查询数据库"""
        config = {
            "connection": connection,
            "sql": sql,
            "params": params or {},
        }
        if dsn:
            config["dsn"] = dsn
        return self._add_task(
            "query_database",
            name,
            config=config,
            depends_on=depends_on or [],
        )

    def query_api(
        self,
        name: str = "",
        endpoint: str = "",
        method: str = "GET",
        base_url: str = "",
        headers: Optional[dict] = None,
        params: Optional[dict] = None,
        body: Optional[dict] = None,
        depends_on: Optional[list[str]] = None,
    ) -> "WorkflowBuilder":
        """调用 API 查询"""
        config = {
            "endpoint": endpoint,
            "method": method,
            "headers": headers or {},
            "params": params or {},
            "body": body or {},
        }
        if base_url:
            config["base_url"] = base_url
        return self._add_task(
            "query_api",
            name,
            config=config,
            depends_on=depends_on or [],
        )

    def read_file(
        self,
        name: str = "",
        file_path: str = "",
        file_type: str = "csv",  # csv, excel, json
        depends_on: Optional[list[str]] = None,
    ) -> "WorkflowBuilder":
        """读取文件"""
        return self._add_task(
            "read_file",
            name,
            config={
                "file_path": file_path,
                "file_type": file_type,
            },
            depends_on=depends_on or [],
        )

    def transform(
        self,
        name: str = "",
        data_source: str = "",
        operations: Optional[list[dict]] = None,
        depends_on: Optional[list[str]] = None,
    ) -> "WorkflowBuilder":
        """数据转换"""
        return self._add_task(
            "transform",
            name,
            config={
                "data_source": data_source,
                "operations": operations or [],
            },
            depends_on=depends_on or [],
        )

    def rule_check(
        self,
        name: str = "",
        rules: Optional[list["RuleDefinition"]] = None,
        data_source: str = "",
        depends_on: Optional[list[str]] = None,
    ) -> "WorkflowBuilder":
        """执行业务规则检查"""
        return self._add_task(
            "rule_check",
            name,
            config={
                "rules": [r.model_dump() for r in (rules or [])],
                "data_source": data_source,
            },
            depends_on=depends_on or [],
        )

    def notify(
        self,
        name: str = "",
        channel: str = "email",
        recipients: Optional[list[str]] = None,
        template: str = "",
        depends_on: Optional[list[str]] = None,
    ) -> "WorkflowBuilder":
        """发送通知"""
        return self._add_task(
            "notify",
            name,
            config={
                "channel": channel,
                "recipients": recipients or [],
                "template": template,
            },
            depends_on=depends_on or [],
        )

    def require_approval(
        self,
        name: str = "",
        approvers: Optional[list[str]] = None,
        reason: str = "",
        depends_on: Optional[list[str]] = None,
    ) -> "WorkflowBuilder":
        """人工审批节点"""
        return self._add_task(
            "approval",
            name,
            config={
                "approvers": approvers or [],
                "reason": reason,
            },
            depends_on=depends_on or [],
        )

    def python_fn(
        self,
        name: str = "",
        code: str = "",
        data_source: str = "",
        depends_on: Optional[list[str]] = None,
    ) -> "WorkflowBuilder":
        """自定义 Python 处理"""
        return self._add_task(
            "python_fn",
            name,
            config={
                "code": code,
                "data_source": data_source,
            },
            depends_on=depends_on or [],
        )

    def on_success(self, action: dict) -> "WorkflowBuilder":
        self._spec.on_success = action
        return self

    def on_failure(self, action: dict) -> "WorkflowBuilder":
        self._spec.on_failure = action
        return self

    def build(self) -> WorkflowSpec:
        """构建 WorkflowSpec"""
        return self._spec
