#!/usr/bin/env python3
"""
贷款审批核查工作流 - 演示示例

场景: 贷款审批环节的后台自动核查
1. 查询核心银行系统获取客户信息和贷款申请
2. 查询风控系统获取客户风险评级
3. 查询外部征信数据（模拟文件）
4. 数据合并和处理
5. 执行业务规则检查
6. 生成核查报告并通知审批人
"""

import asyncio
import csv
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from banking_workflow import (
    WorkflowBuilder,
    WorkflowEngine,
    ConfigLoader,
    register_default_handlers,
    RuleSet,
    RuleDefinition,
)
from banking_workflow.models.rules import RuleCondition, RuleAction, RuleActionType, RuleSeverity
from banking_workflow.storage import LocalStorage
from banking_workflow.utils.display import (
    print_workflow_status,
    print_rule_results,
)


async def main():
    print("=" * 60)
    print("\U0001f3e6 银行后台 Agentic Workflow 演示")
    print("   场景: 贷款申请自动核查")
    print("=" * 60)

    # ── 1. 定义业务规则 ──
    # 规则引擎语义: 条件描述的是"触发规则"的问题场景
    # 条件匹配 -> 规则触发 -> 不通过
    rules = RuleSet(name="loan_review")

    # 规则1: 信用评级差 -> 拒绝 (条件: 评级不在好名单中)
    rules.add_rule(
        RuleDefinition(
            id="rule_001",
            name="信用评级准入检查",
            description="客户信用评级低于 BBB 则拒绝",
            severity=RuleSeverity.CRITICAL,
            conditions=[
                RuleCondition(field="credit_rating", operator="not_in", value=["AAA", "AA", "A", "BBB"]),
            ],
            logic="any",
            actions=[
                RuleAction(action_type=RuleActionType.BLOCK, message="信用评级不达标，拒绝贷款申请"),
                RuleAction(action_type=RuleActionType.NOTIFY, notify_to=["credit_officer@bank.com"]),
            ],
        )
    )

    # 规则2: 无抵押贷款超 100 万 -> 需要高级审批
    rules.add_rule(
        RuleDefinition(
            id="rule_002",
            name="贷款金额上限检查",
            description="无抵押贷款金额不得超过 100 万",
            severity=RuleSeverity.ERROR,
            conditions=[
                RuleCondition(field="loan_type", operator="eq", value="unsecured"),
                RuleCondition(field="loan_amount", operator="gt", value=1000000),
            ],
            logic="all",
            actions=[
                RuleAction(action_type=RuleActionType.FLAG, message="无抵押贷款金额超限"),
                RuleAction(action_type=RuleActionType.REQUIRE_APPROVAL, message="需要高级审批人批准"),
            ],
        )
    )

    # 规则3: 负债收入比 > 50% -> 标记风险
    rules.add_rule(
        RuleDefinition(
            id="rule_003",
            name="负债收入比检查",
            description="DTI 比率超过 50% 需关注",
            severity=RuleSeverity.ERROR,
            conditions=[
                RuleCondition(field="dti_ratio", operator="gt", value=50),
            ],
            logic="any",
            actions=[
                RuleAction(action_type=RuleActionType.FLAG, message="负债收入比过高"),
                RuleAction(action_type=RuleActionType.NOTIFY, notify_to=["risk@bank.com"]),
            ],
        )
    )

    # 规则4: 年龄不在 18-70 范围 -> 拒绝
    rules.add_rule(
        RuleDefinition(
            id="rule_004",
            name="年龄合规检查",
            description="借款人年龄不在 18-70 岁之间则拒绝",
            severity=RuleSeverity.CRITICAL,
            conditions=[
                RuleCondition(field="age", operator="lt", value=18),
                RuleCondition(field="age", operator="gt", value=70),
            ],
            logic="any",  # 小于18 OR 大于70 都触发
            actions=[
                RuleAction(action_type=RuleActionType.BLOCK, message="借款人年龄不符合要求"),
            ],
        )
    )

    # 规则5: 在黑名单中 -> 拒绝
    rules.add_rule(
        RuleDefinition(
            id="rule_005",
            name="黑名单检查",
            description="客户在黑名单中则拒绝",
            severity=RuleSeverity.CRITICAL,
            conditions=[
                RuleCondition(field="blacklisted", operator="eq", value=True),
            ],
            logic="any",
            actions=[
                RuleAction(action_type=RuleActionType.BLOCK, message="客户在黑名单中"),
            ],
        )
    )

    print("\n\u2705 规则定义完成: 5 条业务规则")

    # ── 2. 构建工作流 ──
    CODE = """
import datetime
rule_results = data.get("rule_results", []) if isinstance(data, dict) else []
passed = sum(1 for r in rule_results if r.get("passed"))
failed = sum(1 for r in rule_results if not r.get("passed"))
critical_fails = sum(1 for r in rule_results if not r.get("passed") and r.get("severity") == "critical")
result = {
    "report_id": "RPT-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"),
    "generated_at": datetime.datetime.now().isoformat(),
    "workflow": "loan_review",
    "loan_id": "LN202407001",
    "rule_summary": {
        "total": len(rule_results),
        "passed": passed,
        "failed": failed,
        "critical_fails": critical_fails,
    },
    "verdict": "REJECTED" if critical_fails > 0 else ("REVIEW_NEEDED" if failed > 0 else "APPROVED"),
    "details": [r.get("message") for r in rule_results],
}
"""

    spec = (
        WorkflowBuilder("贷款申请自动核查")
        .describe("自动查询核心系统、风控系统、征信数据，执行多维度规则检查")
        .tag("贷款", "风控", "自动核查")
        .timeout(30)

        .query_database(
            name="查询核心系统客户信息",
            connection="core_bank",
            sql="SELECT * FROM customers WHERE customer_id = :cust_id",
            params={"cust_id": "CUST001"},
        )

        .query_api(
            name="查询风控评级",
            endpoint="/api/risk/rating/LN202407001",
            method="GET",
        )

        .read_file(
            name="查询征信数据",
            file_path="examples/sample_credit_data.csv",
            file_type="csv",
        )

        .transform(
            name="合并所有数据",
            depends_on=["查询核心系统客户信息", "查询风控评级", "查询征信数据"],
            operations=[
                {"type": "add_field", "field_name": "dti_ratio", "expression": "debt + 1000"},
            ],
        )

        .rule_check(
            name="贷款规则检查",
            rules=rules.rules,
            depends_on=["合并所有数据"],
        )

        .python_fn(
            name="生成核查报告",
            depends_on=["贷款规则检查"],
            code=CODE,
        )

        .notify(
            name="通知审批结果",
            depends_on=["生成核查报告"],
            channel="email",
            recipients=["loan_officer@bank.com", "manager@bank.com"],
            template="loan_review_result",
        )

        .build()
    )

    print("\n\u2705 工作流构建完成: 7 个任务节点")
    ConfigLoader.save_example("examples/workflow_loan_review.yaml")
    print("\u2705 示例 YAML 配置已保存")

    # ── 3. 准备模拟数据 ──
    sample_file = "examples/sample_credit_data.csv"
    if not os.path.exists(sample_file):
        with open(sample_file, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["customer_id", "credit_score", "credit_rating", "blacklisted", "debt", "income"])
            w.writerow(["CUST001", 720, "A", False, 30000, 80000])
            w.writerow(["CUST002", 650, "BBB", False, 45000, 75000])
            w.writerow(["CUST003", 580, "BB", False, 60000, 70000])
        print(f"\u2705 模拟征信数据已生成: {sample_file}")

    # ── 4. 执行工作流 ──
    print("\n" + "=" * 60)
    print("\U0001f680 开始执行工作流...")
    print("=" * 60 + "\n")

    engine = WorkflowEngine()
    register_default_handlers(engine)
    workflow_id = engine.load_spec(spec)

    # 注入模拟的跨系统查询数据
    engine._context.shared_data["查询风控评级"] = {
        "success": True, "source": "Risk Rating API",
        "rows": [{"cells": {"customer_id": "CUST001", "credit_rating": "A", "risk_score": 72, "blacklisted": False}}],
        "fields": [], "total_rows": 1,
    }

    engine._context.shared_data["查询核心系统客户信息"] = {
        "success": True, "source": "Core Banking DB",
        "rows": [{"cells": {
            "customer_id": "CUST001", "name": "\u5f20\u4e09",
            "id_number": "110101199001011234", "age": 34,
            "phone": "13800138000", "loan_id": "LN202407001",
            "loan_type": "unsecured", "loan_amount": 500000,
            "application_date": "2024-07-01",
        }}],
        "fields": [], "total_rows": 1,
    }

    # 执行
    ctx = await engine.run(workflow_id)

    # ── 5. 输出结果 ──
    print("\n" + "=" * 60)
    print("\U0001f4ca 工作流执行结果")
    print("=" * 60)

    print_workflow_status(engine.get_status())

    for task_id, task in ctx.tasks.items():
        if task.task_type == "rule_check" and task.result and task.result.data:
            rule_results = task.result.data.get("rule_results", [])
            if rule_results:
                print("\n\U0001f4cb 规则检查明细:")
                print_rule_results(rule_results)

        if task.task_type == "python_fn" and task.result and task.result.data:
            report = task.result.data if isinstance(task.result.data, dict) else {}
            print(f"\n\U0001f4c4 核查报告:")
            print(f"   报告ID: {report.get('report_id', 'N/A')}")
            print(f"   裁定结果: {report.get('verdict', 'N/A')}")
            s = report.get('rule_summary', {})
            print(f"   规则通过: {s.get('passed', 0)}/{s.get('total', 0)}")

    storage = LocalStorage()
    storage.save_workflow(ctx)
    print(f"\n\U0001f4be 工作流已保存: work/workflows/{ctx.workflow_id}.json")
    print("\n\u2728 演示完成")


if __name__ == "__main__":
    asyncio.run(main())
