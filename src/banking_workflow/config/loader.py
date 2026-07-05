"""配置加载器"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import yaml
from loguru import logger

from ..core.builder import WorkflowBuilder
from ..models.workflow import WorkflowSpec


class ConfigLoader:
    """从 YAML/JSON 文件加载工作流配置"""

    @staticmethod
    def from_yaml(path: str) -> WorkflowSpec:
        """从 YAML 文件加载工作流定义"""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        return ConfigLoader._parse(data)

    @staticmethod
    def from_dict(data: dict) -> WorkflowSpec:
        """从字典加载工作流定义"""
        return ConfigLoader._parse(data)

    @staticmethod
    def _parse(data: dict) -> WorkflowSpec:
        spec = WorkflowSpec(
            name=data.get("name", "unnamed"),
            description=data.get("description", ""),
            version=data.get("version", "1.0"),
            tags=data.get("tags", []),
            timeout_minutes=data.get("timeout_minutes", 60),
        )

        for task_def in data.get("tasks", []):
            spec.tasks.append(task_def)

        spec.on_success = data.get("on_success")
        spec.on_failure = data.get("on_failure")

        return spec

    @staticmethod
    def save_example(path: str = "examples/workflow.yaml"):
        """保存示例工作流配置"""
        example = {
            "name": "客户信息核对工作流",
            "description": "从核心系统和 CRM 系统查询客户信息，核对一致性并生成报告",
            "version": "1.0",
            "tags": ["客户管理", "核对"],
            "timeout_minutes": 30,
            "tasks": [
                {
                    "name": "查询核心系统客户信息",
                    "type": "query_database",
                    "config": {
                        "connection": "core_bank_db",
                        "sql": "SELECT customer_id, name, id_number, phone, email FROM customers WHERE customer_id = :cust_id",
                        "params": {"cust_id": "{input.customer_id}"},
                    },
                },
                {
                    "name": "查询CRM系统客户信息",
                    "type": "query_api",
                    "depends_on": [],
                    "config": {
                        "endpoint": "/api/crm/customers/{input.customer_id}",
                        "method": "GET",
                    },
                },
                {
                    "name": "合并客户数据",
                    "type": "transform",
                    "depends_on": ["查询核心系统客户信息", "查询CRM系统客户信息"],
                    "config": {
                        "data_source": "",
                        "operations": [
                            {"type": "rename", "mapping": {"name": "core_name", "phone": "core_phone"}},
                        ],
                    },
                },
                {
                    "name": "客户信息一致性检查",
                    "type": "rule_check",
                    "depends_on": ["合并客户数据"],
                    "config": {
                        "data_source": "",
                        "rules": [
                            {
                                "name": "姓名一致性检查",
                                "severity": "error",
                                "conditions": [
                                    {"field": "core_name", "operator": "neq", "value": "crm_name"}
                                ],
                                "logic": "any",
                                "actions": [{"action_type": "flag", "message": "姓名不一致"}],
                            },
                            {
                                "name": "身份证号一致性检查",
                                "severity": "critical",
                                "conditions": [
                                    {"field": "id_number", "operator": "neq", "value": "crm_id_number"}
                                ],
                                "logic": "any",
                                "actions": [{"action_type": "block", "message": "身份证号不一致，需人工处理"}],
                            },
                        ],
                    },
                },
                {
                    "name": "生成核对报告",
                    "type": "python_fn",
                    "depends_on": ["客户信息一致性检查"],
                    "config": {
                        "code": """
                            # 生成核对报告
                            import datetime
                            result = {
                                "report_date": datetime.datetime.now().isoformat(),
                                "customer_id": data.get("customer_id", ""),
                                "status": "一致" if not ctx.shared_data.get("errors") else "不一致",
                                "details": str(data)[:500],
                            }
                        """,
                    },
                },
                {
                    "name": "通知客户经理",
                    "type": "notify",
                    "depends_on": ["生成核对报告"],
                    "config": {
                        "channel": "email",
                        "recipients": ["manager@bank.com"],
                        "template": "customer_check_report",
                    },
                },
            ],
        }

        path_obj = Path(path)
        path_obj.parent.mkdir(parents=True, exist_ok=True)
        with open(path_obj, "w", encoding="utf-8") as f:
            yaml.dump(
                example,
                f,
                allow_unicode=True,
                default_flow_style=False,
                sort_keys=False,
            )
        logger.info(f"Example workflow saved to {path}")
        return str(path_obj)
