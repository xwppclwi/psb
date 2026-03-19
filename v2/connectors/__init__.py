"""
PSB Framework V2 - Agent Connectors

Agent连接器模块：
- base_connector: 连接器基类
- plan_connector: 军师连接器
- backend_connector: 逻辑鬼才连接器
- frontend_connector: 画界宗师连接器
- reviewer_connector: 代码判官连接器
"""

from .base_connector import BaseConnector, AgentTask, AgentResult
from .plan_connector import PlanConnector
from .backend_connector import BackendConnector
from .frontend_connector import FrontendConnector
from .reviewer_connector import ReviewerConnector

__all__ = [
    'BaseConnector',
    'AgentTask',
    'AgentResult',
    'PlanConnector',
    'BackendConnector',
    'FrontendConnector',
    'ReviewerConnector',
]
