"""
Banking Workflow - 银行后台 Agentic Workflow 系统

一个可扩展的工作流引擎，用于自动化跨系统查询、数据处理和业务规则判断。

核心概念:
- WorkflowSpec: 工作流定义（YAML/JSON/Python Builder）
- WorkflowEngine: 执行引擎，按依赖拓扑编排任务
- Connectors: 数据连接器（数据库、API、文件）
- Processors: 数据处理（转换、合并、校验）
- RuleEngine: 业务规则引擎
"""

from .core import WorkflowEngine, WorkflowBuilder, register_default_handlers
from .models.workflow import WorkflowSpec
from .models.rules import RuleDefinition, RuleSet
from .rules import RuleEngine
from .connectors import DatabaseConnector, APIConnector, FileConnector
from .processors import DataTransformer, DataMerger, DataValidator
from .storage import LocalStorage
from .config import ConfigLoader

__version__ = "0.1.0"
