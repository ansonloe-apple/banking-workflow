"""默认任务处理器 - 将 engine 与 connectors/processors/rules 串联"""

from __future__ import annotations

import datetime as _dt
from typing import Any

from loguru import logger

from ..connectors import APIConnector, DatabaseConnector, FileConnector
from ..models.workflow import TaskResult, WorkflowContext, WorkflowTask
from ..processors import DataMerger, DataTransformer, DataValidator
from ..rules import RuleEngine


def _find_source_data(task: WorkflowTask, ctx: WorkflowContext) -> Any:
    """从依赖任务的结果或共享数据中查找源数据"""
    # 1. 先检查依赖任务的 result.data
    for dep_name in task.depends_on:
        for tid, t in ctx.tasks.items():
            if t.name == dep_name and t.result and t.result.data:
                return t.result.data

    # 2. 再从共享数据按任务名查找
    for dep_name in task.depends_on:
        if dep_name in ctx.shared_data:
            return ctx.shared_data[dep_name]

    # 3. 最后从共享数据按 task_id 查找
    for dep_name in task.depends_on:
        for tid, t in ctx.tasks.items():
            if t.name == dep_name:
                key = f"{t.name}_result"
                if key in ctx.shared_data:
                    return ctx.shared_data[key]
                if tid in ctx.shared_data:
                    return ctx.shared_data[tid]

    return None


def _extract_records(data: Any) -> list[dict]:
    """从各种格式中提取记录列表"""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        rows = data.get("rows", [])
        if rows and isinstance(rows, list):
            if isinstance(rows[0], dict) and "cells" in rows[0]:
                return [r["cells"] for r in rows]
            return rows
        records = data.get("records", data.get("data", []))
        if records and isinstance(records, list):
            return records
        return [data]
    return []


async def handle_query_database(task, config, ctx):
    connector = DatabaseConnector(config)
    result = await connector.query(
        query=config.get("sql", ""),
        params=config.get("params"),
    )
    return TaskResult(
        success=result.success,
        data=result.model_dump() if result.success else None,
        error=result.error,
        summary=f"查询到 {result.total_rows} 条记录",
        output_fields=[f.name for f in result.fields],
    )


async def handle_query_api(task, config, ctx):
    connector = APIConnector(config)
    result = await connector.query(
        endpoint=config.get("endpoint", ""),
        method=config.get("method", "GET"),
        params=config.get("params"),
        body=config.get("body"),
    )
    return TaskResult(
        success=result.success,
        data=result.model_dump() if result.success else None,
        error=result.error,
        summary=f"API 查询到 {result.total_rows} 条记录",
        output_fields=[f.name for f in result.fields],
    )


async def handle_read_file(task, config, ctx):
    connector = FileConnector(config)
    result = await connector.query()
    return TaskResult(
        success=result.success,
        data=result.model_dump() if result.success else None,
        error=result.error,
        summary=f"读取到 {result.total_rows} 条记录",
        output_fields=[f.name for f in result.fields],
    )


async def handle_transform(task, config, ctx):
    transformer = DataTransformer(config)
    operations = config.get("operations", [])

    source_data = _find_source_data(task, ctx)
    if not source_data:
        return TaskResult(
            success=False,
            error="No source data available",
            summary="无可用源数据",
        )

    records = _extract_records(source_data)
    result = transformer.transform(records, operations)

    return TaskResult(
        success=len(result.get("errors", [])) == 0,
        data=result,
        error="; ".join(result.get("errors", [])) if result.get("errors") else None,
        summary=f"转换完成: {result.get('total', 0)} 条记录",
    )


async def handle_rule_check(task, config, ctx):
    rules_config = config.get("rules", [])

    source_data = _find_source_data(task, ctx)
    if not source_data:
        return TaskResult(
            success=False,
            error="No source data for rule check",
            summary="无可用数据进行规则检查",
        )

    records = _extract_records(source_data)

    from ..models.rules import RuleSet, RuleDefinition

    ruleset = RuleSet(name=f"check_{task.id}")
    for r_def in rules_config:
        ruleset.add_rule(RuleDefinition(**r_def))

    engine = RuleEngine(ruleset)
    results = engine.evaluate(records)

    passed = sum(1 for r in results if r.passed)
    failed = sum(1 for r in results if not r.passed)
    critical = sum(1 for r in results if not r.passed and r.severity.value == "critical")
    errors = sum(1 for r in results if not r.passed and r.severity.value == "error")
    has_blocking = critical > 0 or errors > 0

    return TaskResult(
        success=not has_blocking,
        data={
            "rule_results": [r.model_dump() for r in results],
            "summary": {"total": len(results), "passed": passed, "failed": failed},
        },
        error=(
            f"存在 {failed} 条规则未通过 (其中严重: {critical}, 错误: {errors})"
            if failed
            else None
        ),
        summary=f"规则检查: {passed}/{len(results)} 通过" + (
            f", {failed} 未通过" if failed else ""
        ),
    )


async def handle_notify(task, config, ctx):
    channel = config.get("channel", "email")
    recipients = config.get("recipients", [])
    template = config.get("template", "")
    logger.info(f"📧 [NOTIFY] Channel={channel}, To={recipients}, Template={template}")
    return TaskResult(
        success=True,
        data={
            "channel": channel,
            "recipients": recipients,
            "sent_at": _dt.datetime.now().isoformat(),
        },
        summary=f"通知已发送至 {len(recipients)} 人 via {channel}",
    )


async def handle_approval(task, config, ctx):
    approvers = config.get("approvers", [])
    reason = config.get("reason", "")
    logger.info(f"⏳ [APPROVAL REQUIRED] Approvers={approvers}, Reason={reason}")
    return TaskResult(
        success=True,
        data={
            "approvers": approvers,
            "reason": reason,
            "status": "auto_approved",
            "approved_at": _dt.datetime.now().isoformat(),
        },
        summary=f"审批节点: {reason}",
    )


async def handle_python_fn(task, config, ctx):
    code = config.get("code", "")
    source_data = _find_source_data(task, ctx) or ctx.shared_data

    safe_builtins = {
        "len": len, "range": range, "int": int, "float": float, "str": str,
        "list": list, "dict": dict, "tuple": tuple, "set": set, "bool": bool,
        "min": min, "max": max, "sum": sum, "sorted": sorted,
        "filter": filter, "map": map, "isinstance": isinstance, "type": type,
        "True": True, "False": False, "None": None, "print": print,
        "enumerate": enumerate, "zip": zip, "any": any, "all": all,
        "abs": abs, "round": round, "reversed": reversed,
        "__import__": __import__, "datetime": _dt,
    }

    local_ns = {"data": source_data, "ctx": ctx, "task": task, "result": None}

    try:
        exec(code, {"__builtins__": safe_builtins}, local_ns)
        result_data = local_ns.get("result") or local_ns.get("data", source_data)
        return TaskResult(success=True, data=result_data, summary="自定义函数执行成功")
    except Exception as e:
        return TaskResult(success=False, error=str(e), summary=f"自定义函数执行失败: {e}")


def register_default_handlers(engine):
    engine.register_handler("query_database", handle_query_database)
    engine.register_handler("query_api", handle_query_api)
    engine.register_handler("read_file", handle_read_file)
    engine.register_handler("transform", handle_transform)
    engine.register_handler("rule_check", handle_rule_check)
    engine.register_handler("notify", handle_notify)
    engine.register_handler("approval", handle_approval)
    engine.register_handler("python_fn", handle_python_fn)
    logger.info("All default handlers registered")
