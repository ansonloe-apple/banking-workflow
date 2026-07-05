"""工作流核心模型"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class WorkflowStatus(str, Enum):
    """工作流状态"""

    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    APPROVAL_REQUIRED = "approval_required"


class TaskStatus(str, Enum):
    """单个任务状态"""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    APPROVAL_REQUIRED = "approval_required"


class WorkflowTask(BaseModel):
    """工作流中的单个任务"""

    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    name: str
    description: str = ""
    task_type: str  # query, transform, rule_check, notify, approval
    config: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[TaskResult] = None
    retry_count: int = 0
    max_retries: int = 3
    timeout_seconds: int = 300
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class TaskResult(BaseModel):
    """任务执行结果"""

    success: bool
    data: Any = None
    error: Optional[str] = None
    summary: str = ""
    output_fields: list[str] = Field(default_factory=list)
    execution_time_ms: Optional[float] = None


class WorkflowContext(BaseModel):
    """工作流运行时的上下文（保存所有中间数据）"""

    workflow_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    workflow_name: str
    status: WorkflowStatus = WorkflowStatus.PENDING
    tasks: dict[str, WorkflowTask] = Field(default_factory=dict)
    shared_data: dict[str, Any] = Field(default_factory=dict)  # 任务间共享数据
    logs: list[dict] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_by: str = "system"
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowSpec(BaseModel):
    """工作流定义规范（YAML/JSON 可序列化）"""

    name: str
    description: str = ""
    version: str = "1.0"
    tasks: list[dict] = Field(default_factory=list)
    rules: list[dict] = Field(default_factory=list)
    on_success: Optional[dict] = None
    on_failure: Optional[dict] = None
    tags: list[str] = Field(default_factory=list)
    timeout_minutes: int = 60
