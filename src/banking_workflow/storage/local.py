"""本地存储层 - 用于持久化工作流状态和结果"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from loguru import logger

from ..models.workflow import WorkflowContext


class LocalStorage:
    """本地文件存储"""

    def __init__(self, base_path: str = "work"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        (self.base_path / "workflows").mkdir(exist_ok=True)
        (self.base_path / "results").mkdir(exist_ok=True)
        (self.base_path / "logs").mkdir(exist_ok=True)

    def save_workflow(self, ctx: WorkflowContext) -> str:
        """保存工作流上下文"""
        path = self.base_path / "workflows" / f"{ctx.workflow_id}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(
                json.loads(ctx.model_dump_json(indent=2)),
                f,
                ensure_ascii=False,
                indent=2,
                default=str,
            )
        logger.debug(f"Workflow saved to {path}")
        return str(path)

    def load_workflow(self, workflow_id: str) -> Optional[WorkflowContext]:
        """加载工作流上下文"""
        path = self.base_path / "workflows" / f"{workflow_id}.json"
        if not path.exists():
            logger.warning(f"Workflow {workflow_id} not found")
            return None
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return WorkflowContext(**data)

    def save_result(self, workflow_id: str, name: str, data: Any) -> str:
        """保存工作流结果（如 CSV/Excel）"""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.base_path / "results" / f"{name}_{ts}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        logger.info(f"Result saved to {path}")
        return str(path)

    def save_report(self, workflow_id: str, report: dict) -> str:
        """保存执行报告"""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.base_path / "logs" / f"report_{workflow_id}_{ts}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2, default=str)
        return str(path)

    def list_workflows(self) -> list[dict]:
        """列出所有已保存的工作流"""
        wf_dir = self.base_path / "workflows"
        if not wf_dir.exists():
            return []
        results = []
        for f in sorted(wf_dir.glob("*.json"), reverse=True):
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                results.append(
                    {
                        "id": data.get("workflow_id", ""),
                        "name": data.get("workflow_name", ""),
                        "status": data.get("status", ""),
                        "created": data.get("created_at", ""),
                    }
                )
            except Exception:
                pass
        return results
