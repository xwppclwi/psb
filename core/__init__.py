"""
PSB Core - 核心模块

提供项目管理、状态管理、工作流引擎
"""

from .project_manager import ProjectManager, Project
from .state_manager import StateManager, ModuleState, ProjectState
from .workflow_engine import WorkflowEngine

__all__ = [
    'ProjectManager',
    'Project',
    'StateManager',
    'ModuleState',
    'ProjectState',
    'WorkflowEngine',
]

__version__ = '1.0.0'
