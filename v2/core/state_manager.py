"""
状态管理模块

管理项目、模块、Agent的状态流转
"""

import json
import os
from enum import Enum
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any
from pathlib import Path


class ModuleState(Enum):
    """模块状态枚举"""
    PENDING = "pending"          # 等待开发
    DEVELOPING = "developing"    # 开发中
    REVIEWING = "reviewing"      # 审查中
    FIXING = "fixing"            # 修复中
    COMPLETED = "completed"      # 已完成
    FAILED = "failed"            # 失败


class AgentState(Enum):
    """Agent状态枚举"""
    IDLE = "idle"                # 空闲
    WORKING = "working"          # 工作中
    COMPLETED = "completed"      # 完成
    ERROR = "error"              # 错误


@dataclass
class ModuleStatus:
    """模块状态记录"""
    module_id: str
    name: str
    state: str = ModuleState.PENDING.value
    agent_type: str = ""         # plan/backend/frontend/reviewer
    assigned_agent: str = ""     # 分配的Agent标识
    worktree_path: str = ""      # worktree路径
    github_issue: int = 0        # GitHub Issue编号
    start_time: str = ""
    end_time: str = ""
    error_message: str = ""
    attempts: int = 0            # 尝试次数
    dependencies: List[str] = field(default_factory=list)
    outputs: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> 'ModuleStatus':
        return cls(**data)


@dataclass
class ProjectStatus:
    """项目状态记录"""
    project_id: str
    name: str
    created_at: str = ""
    updated_at: str = ""
    state: str = "created"       # created/planning/developing/reviewing/completed
    modules: Dict[str, ModuleStatus] = field(default_factory=dict)
    github_repo: str = ""
    prd_path: str = ""
    module_list_path: str = ""

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()

    def to_dict(self) -> Dict:
        result = asdict(self)
        result['modules'] = {
            k: v.to_dict() for k, v in self.modules.items()
        }
        return result

    @classmethod
    def from_dict(cls, data: Dict) -> 'ProjectStatus':
        modules_data = data.pop('modules', {})
        project = cls(**data)
        project.modules = {
            k: ModuleStatus.from_dict(v) for k, v in modules_data.items()
        }
        return project


class StateManager:
    """状态管理器"""

    def __init__(self, state_dir: str = None):
        if state_dir is None:
            state_dir = os.path.expanduser("~/.psb/v2/state")
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._cache: Dict[str, ProjectStatus] = {}

    def _get_state_file(self, project_id: str) -> Path:
        """获取项目状态文件路径"""
        return self.state_dir / f"{project_id}.json"

    def save_project(self, project: ProjectStatus) -> None:
        """保存项目状态"""
        project.updated_at = datetime.now().isoformat()
        state_file = self._get_state_file(project.project_id)

        with open(state_file, 'w', encoding='utf-8') as f:
            json.dump(project.to_dict(), f, indent=2, ensure_ascii=False)

        self._cache[project.project_id] = project

    def load_project(self, project_id: str) -> Optional[ProjectStatus]:
        """加载项目状态"""
        # 先检查缓存
        if project_id in self._cache:
            return self._cache[project_id]

        state_file = self._get_state_file(project_id)
        if not state_file.exists():
            return None

        with open(state_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        project = ProjectStatus.from_dict(data)
        self._cache[project_id] = project
        return project

    def create_project(self, project_id: str, name: str) -> ProjectStatus:
        """创建新项目"""
        project = ProjectStatus(
            project_id=project_id,
            name=name,
            created_at=datetime.now().isoformat(),
            state="created"
        )
        self.save_project(project)
        return project

    def update_module_state(
        self,
        project_id: str,
        module_id: str,
        state: ModuleState,
        error_message: str = ""
    ) -> ModuleStatus:
        """更新模块状态"""
        project = self.load_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        if module_id not in project.modules:
            raise ValueError(f"Module {module_id} not found in project {project_id}")

        module = project.modules[module_id]
        old_state = module.state
        module.state = state.value

        if state == ModuleState.DEVELOPING and not module.start_time:
            module.start_time = datetime.now().isoformat()
        elif state in [ModuleState.COMPLETED, ModuleState.FAILED]:
            module.end_time = datetime.now().isoformat()

        if error_message:
            module.error_message = error_message

        if state == ModuleState.DEVELOPING:
            module.attempts += 1

        self.save_project(project)

        print(f"[State] {project_id}/{module_id}: {old_state} -> {state.value}")
        return module

    def add_module(
        self,
        project_id: str,
        module_id: str,
        name: str,
        agent_type: str,
        dependencies: List[str] = None
    ) -> ModuleStatus:
        """添加模块"""
        project = self.load_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        module = ModuleStatus(
            module_id=module_id,
            name=name,
            agent_type=agent_type,
            dependencies=dependencies or []
        )
        project.modules[module_id] = module
        self.save_project(project)
        return module

    def get_ready_modules(self, project_id: str) -> List[ModuleStatus]:
        """获取可以开始开发的模块（依赖已满足）"""
        project = self.load_project(project_id)
        if not project:
            return []

        ready_modules = []
        for module in project.modules.values():
            if module.state != ModuleState.PENDING.value:
                continue

            # 检查依赖是否全部完成
            deps_satisfied = all(
                project.modules.get(dep, ModuleStatus(dep, "")).state == ModuleState.COMPLETED.value
                for dep in module.dependencies
            )

            if deps_satisfied:
                ready_modules.append(module)

        return ready_modules

    def get_project_summary(self, project_id: str) -> Dict:
        """获取项目摘要"""
        project = self.load_project(project_id)
        if not project:
            return {}

        total = len(project.modules)
        completed = sum(1 for m in project.modules.values() if m.state == ModuleState.COMPLETED.value)
        failed = sum(1 for m in project.modules.values() if m.state == ModuleState.FAILED.value)
        in_progress = sum(1 for m in project.modules.values() if m.state in [
            ModuleState.DEVELOPING.value,
            ModuleState.REVIEWING.value,
            ModuleState.FIXING.value
        ])

        return {
            "project_id": project_id,
            "name": project.name,
            "state": project.state,
            "total_modules": total,
            "completed": completed,
            "in_progress": in_progress,
            "failed": failed,
            "pending": total - completed - in_progress - failed,
            "progress_percent": round(completed / total * 100, 1) if total > 0 else 0
        }

    def list_projects(self) -> List[Dict]:
        """列出所有项目"""
        projects = []
        for state_file in self.state_dir.glob("*.json"):
            project_id = state_file.stem
            project = self.load_project(project_id)
            if project:
                projects.append(self.get_project_summary(project_id))
        return projects

    def update_project_state(self, project_id: str, state: str) -> None:
        """更新项目状态"""
        project = self.load_project(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        project.state = state
        self.save_project(project)
        print(f"[State] Project {project_id}: state -> {state}")
