"""
PSB Framework V2 - Core Module

核心模块包含：
- orchestrator: 总舵主核心
- project_registry: 项目注册中心
- task_scheduler: 任务调度器
- worktree_manager: git worktree管理
- state_manager: 状态管理
"""

from .state_manager import StateManager, ModuleState
from .project_registry import ProjectRegistry, Project
from .worktree_manager import WorktreeManager
from .task_scheduler import TaskScheduler
from .orchestrator import Orchestrator

__all__ = [
    'StateManager',
    'ModuleState',
    'ProjectRegistry',
    'Project',
    'WorktreeManager',
    'TaskScheduler',
    'Orchestrator',
]

__version__ = '2.0.0'
