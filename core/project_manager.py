"""
项目管理器

管理多项目生命周期
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime


@dataclass
class Project:
    """项目实体"""
    id: str
    name: str
    description: str = ""
    path: str = ""
    status: str = "created"  # created/planning/ready/building/completed
    created_at: str = ""
    updated_at: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if not self.updated_at:
            self.updated_at = datetime.now().isoformat()


class ProjectManager:
    """项目管理器"""
    
    PSB_DIR = Path.home() / ".psb"
    PROJECTS_DIR = PSB_DIR / "projects"
    
    def __init__(self):
        self.PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
        self._projects: Dict[str, Project] = {}
        self._load_all()
    
    def _get_project_file(self, project_id: str) -> Path:
        """获取项目状态文件路径"""
        return self.PROJECTS_DIR / f"{project_id}.json"
    
    def _load_all(self):
        """加载所有项目"""
        for f in self.PROJECTS_DIR.glob("*.json"):
            project_id = f.stem
            try:
                with open(f, 'r', encoding='utf-8') as fp:
                    data = json.load(fp)
                    self._projects[project_id] = Project(**data)
            except Exception as e:
                print(f"⚠️ 加载项目 {project_id} 失败: {e}")
    
    def create(self, name: str, description: str = "") -> Project:
        """创建新项目"""
        # 生成项目ID
        project_id = f"{name.lower().replace(' ', '_')}_{datetime.now().strftime('%m%d%H%M')}"
        
        # 项目路径
        project_path = Path.home() / "projects" / project_id
        project_path.mkdir(parents=True, exist_ok=True)
        
        # 创建项目
        project = Project(
            id=project_id,
            name=name,
            description=description,
            path=str(project_path),
            status="created"
        )
        
        # 保存
        self._projects[project_id] = project
        self._save(project)
        
        print(f"✅ 项目创建成功: {name}")
        print(f"   ID: {project_id}")
        print(f"   路径: {project_path}")
        
        return project
    
    def _save(self, project: Project):
        """保存项目"""
        project.updated_at = datetime.now().isoformat()
        project_file = self._get_project_file(project.id)
        with open(project_file, 'w', encoding='utf-8') as f:
            json.dump(asdict(project), f, indent=2, ensure_ascii=False)
    
    def get(self, project_id: str) -> Optional[Project]:
        """获取项目"""
        return self._projects.get(project_id)
    
    def list_all(self) -> List[Project]:
        """列出所有项目"""
        return sorted(
            self._projects.values(),
            key=lambda p: p.updated_at,
            reverse=True
        )
    
    def update_status(self, project_id: str, status: str):
        """更新项目状态"""
        project = self.get(project_id)
        if project:
            project.status = status
            self._save(project)
            print(f"[Project] {project_id} 状态更新为: {status}")
    
    def delete(self, project_id: str) -> bool:
        """删除项目"""
        project = self.get(project_id)
        if not project:
            return False
        
        # 删除状态文件
        project_file = self._get_project_file(project_id)
        if project_file.exists():
            project_file.unlink()
        
        # 从内存移除
        del self._projects[project_id]
        
        print(f"✅ 项目已删除: {project_id}")
        return True
