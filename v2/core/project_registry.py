"""
项目注册中心

管理项目生命周期：创建、注册、查询、删除
"""

import os
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime

from .state_manager import StateManager, ProjectStatus


@dataclass
class Project:
    """项目实体"""
    project_id: str
    name: str
    description: str = ""
    base_path: str = ""
    github_repo: str = ""
    created_at: str = ""
    updated_at: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> 'Project':
        return cls(**data)


class ProjectRegistry:
    """项目注册中心"""

    # 项目根目录
    PROJECTS_BASE_DIR = "/Users/luchen/psb-framework/projects"

    def __init__(self, state_manager: StateManager = None):
        self.state_manager = state_manager or StateManager()
        self.projects_dir = Path(self.PROJECTS_BASE_DIR)
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def _generate_project_id(self, name: str) -> str:
        """生成项目ID"""
        # 移除特殊字符，替换空格为下划线
        clean_name = re.sub(r'[^\w\s-]', '', name).strip()
        clean_name = re.sub(r'[-\s]+', '_', clean_name)
        # 添加时间戳确保唯一性
        timestamp = datetime.now().strftime("%m%d%H%M")
        return f"{clean_name.lower()}_{timestamp}"

    def _create_project_structure(self, project_path: Path) -> None:
        """创建项目目录结构"""
        dirs = [
            "docs",
            "backend/src",
            "frontend/src",
            ".claude",
        ]
        for d in dirs:
            (project_path / d).mkdir(parents=True, exist_ok=True)

        # 创建初始文件
        (project_path / ".claude" / "CLAUDE.md").touch()
        (project_path / "docs" / ".gitkeep").touch()
        (project_path / "backend" / ".gitkeep").touch()
        (project_path / "frontend" / ".gitkeep").touch()

    def create_project(
        self,
        name: str,
        description: str = "",
        custom_id: str = None
    ) -> Project:
        """创建新项目"""
        project_id = custom_id or self._generate_project_id(name)
        project_path = self.projects_dir / project_id

        if project_path.exists():
            raise ValueError(f"Project {project_id} already exists")

        # 创建目录结构
        self._create_project_structure(project_path)

        # 创建项目实体
        project = Project(
            project_id=project_id,
            name=name,
            description=description,
            base_path=str(project_path)
        )

        # 创建项目状态
        self.state_manager.create_project(project_id, name)

        # 保存项目信息
        self._save_project_info(project)

        print(f"✅ 项目创建成功: {name}")
        print(f"   项目ID: {project_id}")
        print(f"   路径: {project_path}")

        return project

    def _save_project_info(self, project: Project) -> None:
        """保存项目信息"""
        info_path = Path(project.base_path) / ".psb_info.json"
        with open(info_path, 'w', encoding='utf-8') as f:
            json.dump(project.to_dict(), f, indent=2, ensure_ascii=False)

    def _load_project_info(self, project_id: str) -> Optional[Project]:
        """加载项目信息"""
        project_path = self.projects_dir / project_id
        info_path = project_path / ".psb_info.json"

        if not info_path.exists():
            return None

        with open(info_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return Project.from_dict(data)

    def get_project(self, project_id: str) -> Optional[Project]:
        """获取项目"""
        project = self._load_project_info(project_id)
        if project:
            # 合并状态信息
            status = self.state_manager.get_project_summary(project_id)
            if status:
                project.metadata['status'] = status
        return project

    def find_project_by_name(self, name: str) -> Optional[Project]:
        """按名称查找项目"""
        for project_id in self.list_project_ids():
            project = self._load_project_info(project_id)
            if project and project.name == name:
                return project
        return None

    def list_project_ids(self) -> List[str]:
        """列出所有项目ID"""
        project_ids = []
        for item in self.projects_dir.iterdir():
            if item.is_dir() and (item / ".psb_info.json").exists():
                project_ids.append(item.name)
        return project_ids

    def list_projects(self) -> List[Dict]:
        """列出所有项目及其状态"""
        projects = []
        for project_id in self.list_project_ids():
            summary = self.state_manager.get_project_summary(project_id)
            if summary:
                projects.append(summary)
        return sorted(projects, key=lambda x: x.get('updated_at', ''), reverse=True)

    def update_project(self, project_id: str, **kwargs) -> Project:
        """更新项目信息"""
        project = self._load_project_info(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        for key, value in kwargs.items():
            if hasattr(project, key):
                setattr(project, key, value)

        project.updated_at = datetime.now().isoformat()
        self._save_project_info(project)

        return project

    def delete_project(self, project_id: str, force: bool = False) -> bool:
        """删除项目"""
        project_path = self.projects_dir / project_id

        if not project_path.exists():
            print(f"⚠️ 项目不存在: {project_id}")
            return False

        if not force:
            response = input(f"确认删除项目 {project_id}? (y/N): ")
            if response.lower() != 'y':
                print("取消删除")
                return False

        # 删除目录
        import shutil
        shutil.rmtree(project_path)

        # 删除状态文件
        state_file = self.state_manager._get_state_file(project_id)
        if state_file.exists():
            state_file.unlink()

        print(f"✅ 项目已删除: {project_id}")
        return True

    def get_project_path(self, project_id: str) -> Optional[Path]:
        """获取项目路径"""
        project = self._load_project_info(project_id)
        if project:
            return Path(project.base_path)
        return None

    def register_github_repo(self, project_id: str, repo_url: str) -> None:
        """注册GitHub仓库"""
        project = self._load_project_info(project_id)
        if not project:
            raise ValueError(f"Project {project_id} not found")

        project.github_repo = repo_url
        self._save_project_info(project)

        # 更新状态
        state = self.state_manager.load_project(project_id)
        if state:
            state.github_repo = repo_url
            self.state_manager.save_project(state)

        print(f"✅ GitHub仓库已注册: {repo_url}")

    def get_docs_path(self, project_id: str) -> Optional[Path]:
        """获取文档目录"""
        project_path = self.get_project_path(project_id)
        if project_path:
            return project_path / "docs"
        return None

    def get_backend_path(self, project_id: str) -> Optional[Path]:
        """获取后端代码目录"""
        project_path = self.get_project_path(project_id)
        if project_path:
            return project_path / "backend"
        return None

    def get_frontend_path(self, project_id: str) -> Optional[Path]:
        """获取前端代码目录"""
        project_path = self.get_project_path(project_id)
        if project_path:
            return project_path / "frontend"
        return None
