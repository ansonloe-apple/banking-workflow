"""终端展示工具"""

from __future__ import annotations

from typing import Any, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree
from rich import box

console = Console()


def print_workflow_status(status: dict):
    """打印工作流状态"""
    table = Table(title=f"工作流状态: {status['name']}", box=box.ROUNDED)
    table.add_column("属性", style="cyan")
    table.add_column("值", style="green")

    table.add_row("ID", status["workflow_id"])
    table.add_row("状态", status["status"])
    table.add_row("进度", status["progress"])

    console.print(table)

    if status.get("tasks"):
        task_table = Table(title="任务详情", box=box.SIMPLE)
        task_table.add_column("任务", style="yellow")
        task_table.add_column("状态", style="magenta")
        task_table.add_column("结果")

        for name, info in status["tasks"].items():
            task_table.add_row(name, info["status"], info.get("result", ""))

        console.print(task_table)


def print_rule_results(results: list[dict]):
    """打印规则检查结果"""
    table = Table(title="规则检查结果", box=box.ROUNDED)
    table.add_column("规则名称", style="yellow")
    table.add_column("结果", style="bold")
    table.add_column("级别")
    table.add_column("说明")

    for r in results:
        status = "✅ 通过" if r["passed"] else "❌ 未通过"
        color = "green" if r["passed"] else ("red" if r["severity"] in ("error", "critical") else "yellow")
        table.add_row(r["rule_name"], f"[{color}]{status}[/{color}]", r["severity"], r["message"])

    console.print(table)


def print_data_preview(data: Any, max_rows: int = 10):
    """打印数据预览"""
    if isinstance(data, dict):
        rows = data.get("records", data.get("rows", []))
    elif isinstance(data, list):
        rows = data
    else:
        console.print(f"[dim]数据格式: {type(data).__name__}[/dim]")
        return

    if not rows:
        console.print("[yellow]无数据[/yellow]")
        return

    if not isinstance(rows, list):
        console.print(f"[dim]数据: {str(data)[:200]}[/dim]")
        return

    # 取列名
    headers = list(rows[0].keys()) if rows else []
    if not headers:
        return

    table = Table(box=box.SIMPLE)
    for h in headers[:10]:  # 最多10列
        table.add_column(str(h)[:20])

    for row in rows[:max_rows]:
        values = [str(row.get(h, ""))[:25] for h in headers[:10]]
        table.add_row(*values)

    if len(rows) > max_rows:
        console.print(f"[dim]... 还有 {len(rows) - max_rows} 行[/dim]")

    console.print(table)
    console.print(f"[dim]共 {len(rows)} 行 x {len(headers)} 列[/dim]")
