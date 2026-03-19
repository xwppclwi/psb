"""
任务调度器

- 解析module_list.json
- 识别可并行模块（依赖已满足）
- 分配任务给Agent
- 跟踪执行状态
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
import threading
import time


class TaskPriority(Enum):
    """任务优先级"""
    P0 = "P0"  # 最高优先级
    P1 = "P1"  # 高优先级
    P2 = "P2"  # 中优先级
    P3 = "P3"  # 低优先级


@dataclass
class Task:
    """任务实体"""
    task_id: str
    module_id: str
    name: str
    agent_type: str
    priority: str = TaskPriority.P1.value
    project_id: str = ""
    description: str = ""
    dependencies: List[str] = field(default_factory=list)
    inputs: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    status: str = "pending"  # pending/running/completed/failed
    created_at: str = ""
    started_at: str = ""
    completed_at: str = ""
    error_message: str = ""
    retry_count: int = 0
    max_retries: int = 3

    def __post_init__(self):
        if not self.created_at:
            from datetime import datetime
            self.created_at = datetime.now().isoformat()

    def to_dict(self) -> Dict:
        return {
            'task_id': self.task_id,
            'module_id': self.module_id,
            'name': self.name,
            'agent_type': self.agent_type,
            'priority': self.priority,
            'project_id': self.project_id,
            'description': self.description,
            'dependencies': self.dependencies,
            'inputs': self.inputs,
            'outputs': self.outputs,
            'status': self.status,
            'created_at': self.created_at,
            'started_at': self.started_at,
            'completed_at': self.completed_at,
            'error_message': self.error_message,
            'retry_count': self.retry_count,
            'max_retries': self.max_retries,
        }


class TaskScheduler:
    """任务调度器"""

    def __init__(self, state_manager=None):
        self.state_manager = state_manager
        self.tasks: Dict[str, Task] = {}
        self.running_tasks: Dict[str, Task] = {}
        self.completed_tasks: Dict[str, Task] = {}
        self.failed_tasks: Dict[str, Task] = {}
        self._lock = threading.Lock()
        self._callbacks: Dict[str, List[Callable]] = {
            'task_started': [],
            'task_completed': [],
            'task_failed': [],
        }

    def load_module_list(self, project_id: str, module_list_path: str) -> List[Task]:
        """
        从module_list.json加载任务

        Args:
            project_id: 项目ID
            module_list_path: module_list.json路径

        Returns:
            任务列表
        """
        with open(module_list_path, 'r', encoding='utf-8') as f:
            modules = json.load(f)

        tasks = []
        for i, mod in enumerate(modules):
            task = Task(
                task_id=f"{project_id}_{mod['id']}",
                module_id=mod['id'],
                name=mod['name'],
                agent_type=mod.get('type', 'backend'),
                priority=mod.get('priority', TaskPriority.P1.value),
                project_id=project_id,
                description=mod.get('description', ''),
                dependencies=mod.get('dependencies', []),
                inputs={
                    'files': mod.get('files', []),
                    'apis': mod.get('apis', []),
                    'entities': mod.get('entities', []),
                }
            )
            tasks.append(task)
            self.tasks[task.task_id] = task

            # 添加到状态管理器
            if self.state_manager:
                self.state_manager.add_module(
                    project_id=project_id,
                    module_id=mod['id'],
                    name=mod['name'],
                    agent_type=mod.get('type', 'backend'),
                    dependencies=mod.get('dependencies', [])
                )

        print(f"✅ 已加载 {len(tasks)} 个模块任务")
        return tasks

    def get_ready_tasks(self, project_id: str) -> List[Task]:
        """
        获取可以执行的任务（依赖已满足）

        Args:
            project_id: 项目ID

        Returns:
            可执行的任务列表
        """
        ready_tasks = []

        for task in self.tasks.values():
            if task.project_id != project_id:
                continue
            if task.status != "pending":
                continue

            # 检查依赖是否全部完成
            deps_satisfied = all(
                self._is_dependency_completed(task.project_id, dep_id)
                for dep_id in task.dependencies
            )

            if deps_satisfied:
                ready_tasks.append(task)

        # 按优先级排序
        priority_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        ready_tasks.sort(key=lambda t: priority_order.get(t.priority, 99))

        return ready_tasks

    def _is_dependency_completed(self, project_id: str, module_id: str) -> bool:
        """检查依赖模块是否已完成"""
        if self.state_manager:
            from .state_manager import ModuleState
            project = self.state_manager.load_project(project_id)
            if project and module_id in project.modules:
                return project.modules[module_id].state == ModuleState.COMPLETED.value
        return False

    def start_task(self, task_id: str) -> bool:
        """开始执行任务"""
        with self._lock:
            if task_id not in self.tasks:
                return False

            task = self.tasks[task_id]
            if task.status != "pending":
                return False

            task.status = "running"
            from datetime import datetime
            task.started_at = datetime.now().isoformat()
            self.running_tasks[task_id] = task

            # 更新状态管理器
            if self.state_manager:
                from .state_manager import ModuleState
                self.state_manager.update_module_state(
                    task.project_id,
                    task.module_id,
                    ModuleState.DEVELOPING
                )

            # 触发回调
            for callback in self._callbacks['task_started']:
                try:
                    callback(task)
                except Exception as e:
                    print(f"Callback error: {e}")

            print(f"▶️ 任务开始: {task.name} ({task.module_id})")
            return True

    def complete_task(self, task_id: str, outputs: Dict[str, Any] = None) -> bool:
        """完成任务"""
        with self._lock:
            if task_id not in self.running_tasks:
                return False

            task = self.running_tasks.pop(task_id)
            task.status = "completed"
            from datetime import datetime
            task.completed_at = datetime.now().isoformat()

            if outputs:
                task.outputs.update(outputs)

            self.completed_tasks[task_id] = task

            # 更新状态管理器
            if self.state_manager:
                from .state_manager import ModuleState
                self.state_manager.update_module_state(
                    task.project_id,
                    task.module_id,
                    ModuleState.COMPLETED
                )

            # 触发回调
            for callback in self._callbacks['task_completed']:
                try:
                    callback(task)
                except Exception as e:
                    print(f"Callback error: {e}")

            print(f"✅ 任务完成: {task.name} ({task.module_id})")
            return True

    def fail_task(self, task_id: str, error_message: str) -> bool:
        """标记任务失败"""
        with self._lock:
            if task_id not in self.running_tasks:
                return False

            task = self.running_tasks.pop(task_id)
            task.status = "failed"
            task.error_message = error_message
            task.retry_count += 1
            from datetime import datetime
            task.completed_at = datetime.now().isoformat()

            # 检查是否需要重试
            if task.retry_count < task.max_retries:
                task.status = "pending"
                print(f"⚠️ 任务失败，将重试 ({task.retry_count}/{task.max_retries}): {task.name}")
            else:
                self.failed_tasks[task_id] = task
                # 更新状态管理器
                if self.state_manager:
                    from .state_manager import ModuleState
                    self.state_manager.update_module_state(
                        task.project_id,
                        task.module_id,
                        ModuleState.FAILED,
                        error_message
                    )

            # 触发回调
            for callback in self._callbacks['task_failed']:
                try:
                    callback(task)
                except Exception as e:
                    print(f"Callback error: {e}")

            print(f"❌ 任务失败: {task.name} - {error_message}")
            return True

    def get_task(self, task_id: str) -> Optional[Task]:
        """获取任务"""
        return self.tasks.get(task_id)

    def get_project_tasks(self, project_id: str) -> List[Task]:
        """获取项目的所有任务"""
        return [t for t in self.tasks.values() if t.project_id == project_id]

    def get_running_tasks(self, project_id: str = None) -> List[Task]:
        """获取正在运行的任务"""
        tasks = list(self.running_tasks.values())
        if project_id:
            tasks = [t for t in tasks if t.project_id == project_id]
        return tasks

    def get_task_summary(self, project_id: str) -> Dict:
        """获取任务摘要"""
        project_tasks = self.get_project_tasks(project_id)

        total = len(project_tasks)
        completed = sum(1 for t in project_tasks if t.status == "completed")
        failed = sum(1 for t in project_tasks if t.status == "failed")
        running = sum(1 for t in project_tasks if t.status == "running")
        pending = sum(1 for t in project_tasks if t.status == "pending")

        return {
            "total": total,
            "completed": completed,
            "failed": failed,
            "running": running,
            "pending": pending,
            "progress_percent": round(completed / total * 100, 1) if total > 0 else 0
        }

    def on(self, event: str, callback: Callable):
        """注册事件回调"""
        if event in self._callbacks:
            self._callbacks[event].append(callback)

    def wait_for_all(self, project_id: str, timeout: int = None) -> bool:
        """等待所有任务完成"""
        start_time = time.time()

        while True:
            summary = self.get_task_summary(project_id)

            if summary["running"] == 0 and summary["pending"] == 0:
                return summary["failed"] == 0

            if timeout and (time.time() - start_time) > timeout:
                print(f"⏱️ 等待超时")
                return False

            time.sleep(1)

    def generate_module_list_template(self, project_name: str, features: List[str]) -> List[Dict]:
        """生成模块列表示例模板"""
        modules = []

        # 基础模块
        modules.append({
            "id": "mod-1",
            "name": "用户认证模块",
            "type": "backend",
            "priority": "P0",
            "description": "用户注册、登录、JWT认证",
            "dependencies": [],
            "files": [
                "Controllers/AuthController.cs",
                "Services/AuthService.cs",
                "Models/User.cs"
            ],
            "apis": [
                "POST /api/auth/register",
                "POST /api/auth/login"
            ],
            "entities": ["User"]
        })

        # 根据功能生成其他模块
        for i, feature in enumerate(features, 2):
            modules.append({
                "id": f"mod-{i}",
                "name": feature,
                "type": "backend",
                "priority": "P1",
                "description": f"{feature}功能",
                "dependencies": ["mod-1"],
                "files": [],
                "apis": [],
                "entities": []
            })

        return modules
