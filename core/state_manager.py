"""
状态管理器

管理项目和模块状态流转
"""

import json
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime


class ProjectState(Enum):
    """项目状态"""
    CREATED = "created"
    PLANNING = "planning"
    PLANNED = "planned"
    SETUP = "setup"
    BUILDING = "building"
    COMPLETED = "completed"
    FAILED = "failed"


class ModuleState(Enum):
    """模块状态"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SPEC_REVIEW = "spec_review"
    QUALITY_REVIEW = "quality_review"
    TESTING = "testing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ModuleStatus:
    """模块状态"""
    id: str
    name: str
    type: str  # backend/frontend
    state: str = ModuleState.PENDING.value
    priority: str = "P1"
    dependencies: List[str] = field(default_factory=list)
    start_time: str = ""
    end_time: str = ""
    error_message: str = ""
    review_score: float = 0.0
    test_pass_rate: float = 0.0
    attempts: int = 0


@dataclass
class ProjectStatus:
    """项目状态"""
    project_id: str
    state: str = ProjectState.CREATED.value
    modules: Dict[str, ModuleStatus] = field(default_factory=dict)
    current_batch: int = 0
    total_batches: int = 0
    created_at: str = ""
    updated_at: str = ""
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()


class StateManager:
    """状态管理器"""
    
    PSB_DIR = Path.home() / ".psb"
    STATUS_DIR = PSB_DIR / "status"
    
    def __init__(self):
        self.STATUS_DIR.mkdir(parents=True, exist_ok=True)
    
    def _get_status_file(self, project_id: str) -> Path:
        """获取状态文件路径"""
        return self.STATUS_DIR / f"{project_id}.json"
    
    def create_project_status(self, project_id: str) -> ProjectStatus:
        """创建项目状态"""
        status = ProjectStatus(project_id=project_id)
        self.save_project_status(status)
        return status
    
    def save_project_status(self, status: ProjectStatus):
        """保存项目状态"""
        status.updated_at = datetime.now().isoformat()
        status_file = self._get_status_file(status.project_id)
        
        # 转换dataclass为dict
        data = asdict(status)
        
        with open(status_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def load_project_status(self, project_id: str) -> Optional[ProjectStatus]:
        """加载项目状态"""
        status_file = self._get_status_file(project_id)
        if not status_file.exists():
            return None
        
        with open(status_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            # 转换modules为ModuleStatus对象
            modules_data = data.pop('modules', {})
            modules = {
                k: ModuleStatus(**v) for k, v in modules_data.items()
            }
            status = ProjectStatus(**data)
            status.modules = modules
            return status
    
    def add_module(self, project_id: str, module: ModuleStatus):
        """添加模块"""
        status = self.load_project_status(project_id)
        if not status:
            status = self.create_project_status(project_id)
        
        status.modules[module.id] = module
        self.save_project_status(status)
    
    def update_module_state(
        self,
        project_id: str,
        module_id: str,
        state: ModuleState,
        **kwargs
    ):
        """更新模块状态"""
        status = self.load_project_status(project_id)
        if not status or module_id not in status.modules:
            return
        
        module = status.modules[module_id]
        old_state = module.state
        module.state = state.value
        
        # 更新时间
        if state == ModuleState.IN_PROGRESS and not module.start_time:
            module.start_time = datetime.now().isoformat()
        elif state in [ModuleState.COMPLETED, ModuleState.FAILED]:
            module.end_time = datetime.now().isoformat()
        
        # 更新其他字段
        for key, value in kwargs.items():
            if hasattr(module, key):
                setattr(module, key, value)
        
        if state == ModuleState.IN_PROGRESS:
            module.attempts += 1
        
        self.save_project_status(status)
        print(f"[State] {project_id}/{module_id}: {old_state} -> {state.value}")
    
    def get_ready_modules(self, project_id: str) -> List[ModuleStatus]:
        """获取可以开始开发的模块（依赖已满足）"""
        status = self.load_project_status(project_id)
        if not status:
            return []
        
        ready = []
        for module in status.modules.values():
            if module.state != ModuleState.PENDING.value:
                continue
            
            # 检查依赖是否完成
            deps_satisfied = all(
                status.modules.get(dep, ModuleStatus(dep, "", "")).state == ModuleState.COMPLETED.value
                for dep in module.dependencies
            )
            
            if deps_satisfied:
                ready.append(module)
        
        return ready
    
    def get_project_summary(self, project_id: str) -> Dict[str, Any]:
        """获取项目摘要"""
        status = self.load_project_status(project_id)
        if not status:
            return {}
        
        total = len(status.modules)
        completed = sum(1 for m in status.modules.values() if m.state == ModuleState.COMPLETED.value)
        failed = sum(1 for m in status.modules.values() if m.state == ModuleState.FAILED.value)
        in_progress = sum(1 for m in status.modules.values() 
                         if m.state in [ModuleState.IN_PROGRESS.value, 
                                       ModuleState.SPEC_REVIEW.value,
                                       ModuleState.QUALITY_REVIEW.value,
                                       ModuleState.TESTING.value])
        
        return {
            "project_id": project_id,
            "state": status.state,
            "total_modules": total,
            "completed": completed,
            "failed": failed,
            "in_progress": in_progress,
            "pending": total - completed - failed - in_progress,
            "progress_percent": round(completed / total * 100, 1) if total > 0 else 0
        }
