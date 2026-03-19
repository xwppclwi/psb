"""
PSB Framework V2

多Agent项目开发框架 - 全新实现

核心特性:
- git worktree + subprocess 多Agent并行
- 项目注册中心
- 任务调度器
- 状态管理
- GitHub集成

使用方式:
    from psb.v2.core import Orchestrator

    orchestrator = Orchestrator()
    project = orchestrator.create_project("电商网站")
    orchestrator.start_planning(project.project_id)
"""

__version__ = '2.0.0'
__author__ = 'PSB Framework Team'

from .core import (
    Orchestrator,
    ProjectRegistry,
    TaskScheduler,
    StateManager,
    WorktreeManager,
)

__all__ = [
    'Orchestrator',
    'ProjectRegistry',
    'TaskScheduler',
    'StateManager',
    'WorktreeManager',
]
