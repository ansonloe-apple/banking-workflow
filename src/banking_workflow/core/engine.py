"""工作流引擎 - 基于 LangGraph 的状态图编排"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Callable, Optional

from loguru import logger

from ..models.workflow import (
    TaskResult,
    TaskStatus,
    WorkflowContext,
    WorkflowSpec,
    WorkflowStatus,
    WorkflowTask,
)


class WorkflowEngine:
    """工作流引擎：解析规范、编排任务执行、管理上下文"""

    def __init__(self):
        self._task_handlers: dict[str, Callable] = {}
        self._context: Optional[WorkflowContext] = None

    def register_handler(self, task_type: str, handler: Callable):
        """注册任务类型对应的处理器"""
        self._task_handlers[task_type] = handler
        logger.info(f"Registered handler for task type: {task_type}")

    def load_spec(self, spec: WorkflowSpec) -> str:
        """加载工作流定义，返回 workflow_id"""
        context = WorkflowContext(
            workflow_name=spec.name,
            metadata={
                "version": spec.version,
                "description": spec.description,
                "tags": spec.tags,
                "timeout_minutes": spec.timeout_minutes,
            },
        )

        # 解析并注册任务
        for task_def in spec.tasks:
            task = WorkflowTask(
                name=task_def.get("name", "unnamed"),
                description=task_def.get("description", ""),
                task_type=task_def.get("type", "query"),
                config=task_def.get("config", {}),
                depends_on=task_def.get("depends_on", []),
                max_retries=task_def.get("max_retries", 3),
                timeout_seconds=task_def.get("timeout_seconds", 300),
            )
            context.tasks[task.id] = task

        self._context = context
        logger.info(f"Loaded workflow '{spec.name}' with {len(context.tasks)} tasks")
        return context.workflow_id

    async def run(self, workflow_id: Optional[str] = None) -> WorkflowContext:
        """执行工作流"""
        ctx = self._get_context(workflow_id)
        ctx.status = WorkflowStatus.RUNNING
        ctx.started_at = datetime.now()
        self._add_log(ctx, "info", "Workflow started")

        try:
            # 按依赖拓扑排序执行
            execution_order = self._resolve_dependencies(ctx)
            logger.info(f"Execution order: {[t.name for t in execution_order]}")

            for task in execution_order:
                if ctx.status == WorkflowStatus.CANCELLED:
                    break

                await self._execute_task(ctx, task)

            # 检查是否全部完成
            all_success = all(
                t.status == TaskStatus.SUCCESS or t.status == TaskStatus.SKIPPED
                for t in ctx.tasks.values()
            )
            ctx.status = WorkflowStatus.COMPLETED if all_success else WorkflowStatus.FAILED
            self._add_log(
                ctx,
                "info",
                f"Workflow completed: {ctx.status.value}",
            )

        except Exception as e:
            ctx.status = WorkflowStatus.FAILED
            self._add_log(ctx, "error", f"Workflow failed: {e}")
            logger.error(f"Workflow execution error: {e}")

        ctx.completed_at = datetime.now()
        return ctx

    async def _execute_task(self, ctx: WorkflowContext, task: WorkflowTask):
        """执行单个任务"""
        handler = self._task_handlers.get(task.task_type)
        if not handler:
            task.status = TaskStatus.FAILED
            task.result = TaskResult(
                success=False,
                error=f"No handler registered for task type: {task.task_type}",
                summary=f"Unsupported task type '{task.task_type}'",
            )
            self._add_log(ctx, "error", f"Task '{task.name}' failed: no handler")
            return

        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now()
        self._add_log(ctx, "info", f"Task '{task.name}' started")

        import time

        start_time = time.time()

        try:
            # 注入上下文数据到 config
            enriched_config = {
                **task.config,
                "_shared_data": ctx.shared_data,
                "_task_id": task.id,
                "_workflow_id": ctx.workflow_id,
            }

            result = await handler(task, enriched_config, ctx)

            task.result = result
            task.status = TaskStatus.SUCCESS if result.success else TaskStatus.FAILED
            task.completed_at = datetime.now()

            if result.success and result.data is not None:
                # 将结果存入共享数据
                ctx.shared_data[task.id] = result.data
                ctx.shared_data[f"{task.name}_result"] = result.data

            level = "info" if result.success else "error"
            self._add_log(ctx, level, f"Task '{task.name}': {result.summary}")

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.result = TaskResult(success=False, error=str(e), summary=f"Exception: {e}")
            task.completed_at = datetime.now()
            self._add_log(ctx, "error", f"Task '{task.name}' exception: {e}")

        elapsed = (time.time() - start_time) * 1000
        if task.result:
            task.result.execution_time_ms = elapsed

    def _resolve_dependencies(self, ctx: WorkflowContext) -> list[WorkflowTask]:
        """拓扑排序，按依赖关系确定执行顺序"""
        tasks = list(ctx.tasks.values())
        task_map = {t.id: t for t in tasks}
        visited = set()
        result = []

        def visit(task_id: str, path: set):
            if task_id in path:
                raise ValueError(f"Circular dependency detected: {task_id}")
            if task_id in visited:
                return
            path.add(task_id)
            task = task_map[task_id]
            for dep_id in task.depends_on:
                if dep_id in task_map:
                    visit(dep_id, path)
            path.remove(task_id)
            visited.add(task_id)
            result.append(task)

        for task in tasks:
            if task.id not in visited:
                visit(task.id, set())

        return result

    def _get_context(self, workflow_id: Optional[str] = None) -> WorkflowContext:
        if self._context is None:
            raise RuntimeError("No workflow loaded. Call load_spec() first.")
        if workflow_id and self._context.workflow_id != workflow_id:
            raise ValueError(f"Workflow {workflow_id} not found")
        return self._context

    def _add_log(self, ctx: WorkflowContext, level: str, message: str):
        ctx.logs.append(
            {
                "timestamp": datetime.now().isoformat(),
                "level": level,
                "message": message,
            }
        )
        log_fn = getattr(logger, level, logger.info)
        log_fn(f"[{ctx.workflow_name}] {message}")

    def cancel(self, workflow_id: Optional[str] = None):
        """取消工作流"""
        ctx = self._get_context(workflow_id)
        ctx.status = WorkflowStatus.CANCELLED
        self._add_log(ctx, "warning", "Workflow cancelled")

    def get_status(self, workflow_id: Optional[str] = None) -> dict:
        """获取工作流状态"""
        ctx = self._get_context(workflow_id)
        task_statuses = {
            name: {"status": t.status.value, "result": t.result.summary if t.result else ""}
            for name, t in ctx.tasks.items()
        }
        return {
            "workflow_id": ctx.workflow_id,
            "name": ctx.workflow_name,
            "status": ctx.status.value,
            "tasks": task_statuses,
            "progress": f"{sum(1 for t in ctx.tasks.values() if t.status in (TaskStatus.SUCCESS, TaskStatus.FAILED))}/{len(ctx.tasks)}",
            "created_at": ctx.created_at.isoformat(),
            "completed_at": ctx.completed_at.isoformat() if ctx.completed_at else None,
        }
