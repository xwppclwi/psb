"""
总舵主核心 (Orchestrator)

中央调度器：
- 协调各Agent工作
- 管理项目生命周期
- 处理任务依赖
- 监控执行状态
"""

import os
import sys
import json
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass

# 添加父目录到路径
sys.path.insert(0, "/Users/luchen/psb-framework")

from .state_manager import StateManager, ModuleState
from .project_registry import ProjectRegistry, Project
from .worktree_manager import WorktreeManager
from .task_scheduler import TaskScheduler, Task


@dataclass
class AgentConfig:
    """Agent配置"""
    name: str
    claude_md_path: str
    worktree_prefix: str


class Orchestrator:
    """总舵主 - 中央调度器"""

    # Agent配置映射
    AGENT_CONFIGS = {
        "plan": AgentConfig(
            name="军师",
            claude_md_path="/Users/luchen/psb-framework/psb/agents/plan-agent/CLAUDE.md",
            worktree_prefix="plan"
        ),
        "backend": AgentConfig(
            name="逻辑鬼才",
            claude_md_path="/Users/luchen/psb-framework/psb/agents/backend-agent/CLAUDE.md",
            worktree_prefix="backend"
        ),
        "frontend": AgentConfig(
            name="画界宗师",
            claude_md_path="/Users/luchen/psb-framework/psb/agents/frontend-agent/CLAUDE.md",
            worktree_prefix="frontend"
        ),
        "reviewer": AgentConfig(
            name="代码判官",
            claude_md_path="/Users/luchen/psb-framework/psb/agents/reviewer-agent/CLAUDE.md",
            worktree_prefix="reviewer"
        ),
    }

    def __init__(self):
        self.state_manager = StateManager()
        self.project_registry = ProjectRegistry(self.state_manager)
        self.task_scheduler = TaskScheduler(self.state_manager)
        self._worktree_managers: Dict[str, WorktreeManager] = {}
        self._running_agents: Dict[str, subprocess.Popen] = {}
        self._callbacks: Dict[str, List[Callable]] = {
            'agent_completed': [],
            'review_completed': [],
        }

    def _get_worktree_manager(self, project_id: str) -> WorktreeManager:
        """获取worktree管理器"""
        if project_id not in self._worktree_managers:
            self._worktree_managers[project_id] = WorktreeManager(project_id)
        return self._worktree_managers[project_id]

    def create_project(self, name: str, description: str = "") -> Project:
        """
        创建新项目

        Args:
            name: 项目名称
            description: 项目描述

        Returns:
            项目实体
        """
        print(f"\n{'='*50}")
        print(f"🚀 创建新项目: {name}")
        print(f"{'='*50}")

        project = self.project_registry.create_project(name, description)

        # 初始化Git仓库
        project_path = Path(project.base_path)
        self._init_git_repo(project_path)

        return project

    def _init_git_repo(self, path: Path) -> bool:
        """初始化Git仓库"""
        try:
            subprocess.run(
                ["git", "init"],
                cwd=str(path),
                capture_output=True,
                check=True
            )
            subprocess.run(
                ["git", "commit", "--allow-empty", "-m", "Initial commit"],
                cwd=str(path),
                capture_output=True,
                check=True
            )
            print(f"✅ Git仓库已初始化")
            return True
        except subprocess.CalledProcessError as e:
            print(f"⚠️ Git初始化失败: {e}")
            return False

    def start_planning(self, project_id: str, requirements: str = None) -> bool:
        """
        开始需求规划阶段（调用军师）

        Args:
            project_id: 项目ID
            requirements: 需求描述（可选）

        Returns:
            是否成功启动
        """
        project = self.project_registry.get_project(project_id)
        if not project:
            print(f"❌ 项目不存在: {project_id}")
            return False

        print(f"\n{'='*50}")
        print(f"🧠 启动军师进行需求规划")
        print(f"{'='*50}")

        # 更新项目状态
        self.state_manager.update_project_state(project_id, "planning")

        # 创建worktree
        wt_manager = self._get_worktree_manager(project_id)
        worktree_path = wt_manager.create_worktree("planning", "plan")

        if not worktree_path:
            print("❌ 创建worktree失败")
            return False

        # 准备任务上下文
        docs_path = Path(project.base_path) / "docs"
        task_context = {
            "project_name": project.name,
            "project_path": project.base_path,
            "requirements": requirements or "请根据项目类型进行需求分析",
            "output_dir": str(docs_path),
        }

        # 启动军师Agent
        return self._launch_agent(
            project_id=project_id,
            agent_type="plan",
            task_context=task_context,
            worktree_path=worktree_path
        )

    def process_module(self, project_id: str, module_id: str) -> bool:
        """
        处理单个模块

        Args:
            project_id: 项目ID
            module_id: 模块ID

        Returns:
            是否成功启动
        """
        project = self.project_registry.get_project(project_id)
        if not project:
            print(f"❌ 项目不存在: {project_id}")
            return False

        # 获取模块信息
        state = self.state_manager.load_project(project_id)
        if not state or module_id not in state.modules:
            print(f"❌ 模块不存在: {module_id}")
            return False

        module = state.modules[module_id]
        agent_type = module.agent_type

        print(f"\n{'='*50}")
        print(f"🔧 处理模块: {module.name} ({module_id})")
        print(f"   Agent: {self.AGENT_CONFIGS.get(agent_type, AgentConfig(agent_type, '', '')).name}")
        print(f"{'='*50}")

        # 创建worktree
        wt_manager = self._get_worktree_manager(project_id)
        worktree_path = wt_manager.create_worktree(module_id, agent_type)

        if not worktree_path:
            print("❌ 创建worktree失败")
            return False

        # 准备任务上下文
        prd_path = Path(project.base_path) / "docs" / "PRD.md"
        module_list_path = Path(project.base_path) / "docs" / "module_list.json"

        output_dir = Path(project.base_path)
        if agent_type == "backend":
            output_dir = output_dir / "backend"
        elif agent_type == "frontend":
            output_dir = output_dir / "frontend"

        task_context = {
            "module_id": module_id,
            "module_name": module.name,
            "project_name": project.name,
            "project_path": project.base_path,
            "prd_path": str(prd_path),
            "module_list_path": str(module_list_path),
            "output_dir": str(output_dir),
            "github_issue": module.github_issue,
        }

        # 启动Agent
        return self._launch_agent(
            project_id=project_id,
            agent_type=agent_type,
            task_context=task_context,
            worktree_path=worktree_path,
            module_id=module_id
        )

    def start_review(self, project_id: str, module_id: str) -> bool:
        """
        开始代码审查

        Args:
            project_id: 项目ID
            module_id: 模块ID

        Returns:
            是否成功启动
        """
        project = self.project_registry.get_project(project_id)
        if not project:
            print(f"❌ 项目不存在: {project_id}")
            return False

        print(f"\n{'='*50}")
        print(f"⚖️ 启动代码判官进行审查: {module_id}")
        print(f"{'='*50}")

        # 更新模块状态
        self.state_manager.update_module_state(
            project_id, module_id, ModuleState.REVIEWING
        )

        # 创建worktree
        wt_manager = self._get_worktree_manager(project_id)
        worktree_path = wt_manager.create_worktree(module_id, "reviewer")

        if not worktree_path:
            print("❌ 创建worktree失败")
            return False

        # 准备审查上下文
        backend_path = Path(project.base_path) / "backend"
        frontend_path = Path(project.base_path) / "frontend"

        task_context = {
            "module_id": module_id,
            "project_name": project.name,
            "project_path": project.base_path,
            "backend_path": str(backend_path) if backend_path.exists() else "",
            "frontend_path": str(frontend_path) if frontend_path.exists() else "",
        }

        # 启动代码判官
        return self._launch_agent(
            project_id=project_id,
            agent_type="reviewer",
            task_context=task_context,
            worktree_path=worktree_path,
            module_id=module_id
        )

    def _launch_agent(
        self,
        project_id: str,
        agent_type: str,
        task_context: Dict[str, Any],
        worktree_path: Path,
        module_id: str = None
    ) -> bool:
        """
        启动Agent进程

        Args:
            project_id: 项目ID
            agent_type: Agent类型
            task_context: 任务上下文
            worktree_path: worktree路径
            module_id: 模块ID（可选）

        Returns:
            是否成功启动
        """
        config = self.AGENT_CONFIGS.get(agent_type)
        if not config:
            print(f"❌ 未知的Agent类型: {agent_type}")
            return False

        # 读取CLAUDE.md
        claude_md_path = Path(config.claude_md_path)
        if not claude_md_path.exists():
            print(f"❌ Agent配置不存在: {claude_md_path}")
            return False

        with open(claude_md_path, 'r', encoding='utf-8') as f:
            claude_md_content = f.read()

        # 创建任务上下文文件
        context_file = worktree_path / ".task_context.json"
        with open(context_file, 'w', encoding='utf-8') as f:
            json.dump(task_context, f, indent=2, ensure_ascii=False)

        # 创建Agent启动脚本
        start_script = worktree_path / "_start_agent.sh"
        script_content = f'''#!/bin/bash
cd "{worktree_path}"
echo "🚀 Agent启动中..."
echo "【任务上下文】"
cat .task_context.json
echo ""
echo "【执行命令】"
echo "claude --system-prompt '{config.claude_md_path}'"
echo ""
echo "完成后请执行: echo completed > .done"
'''
        with open(start_script, 'w', encoding='utf-8') as f:
            f.write(script_content)
        os.chmod(start_script, 0o755)

        # 启动Ghostty窗口运行Agent
        agent_name = config.name
        window_title = f"{agent_name} - {project_id}"

        try:
            subprocess.Popen([
                "/Applications/Ghostty.app/Contents/MacOS/ghostty",
                "--title", window_title,
                "--working-directory", str(worktree_path),
                "-e", f"zsh -c 'echo \"🚀 启动{agent_name}...\"; cat _start_agent.sh; zsh'"
            ])

            print(f"✅ {agent_name}窗口已打开")
            print(f"   Worktree: {worktree_path}")
            print(f"   请在窗口中执行: claude --system-prompt '{config.claude_md_path}'")

            return True
        except Exception as e:
            print(f"❌ 启动Agent失败: {e}")
            return False

    def check_agent_completion(self, project_id: str, agent_type: str, module_id: str = None) -> bool:
        """
        检查Agent是否完成

        Args:
            project_id: 项目ID
            agent_type: Agent类型
            module_id: 模块ID

        Returns:
            是否完成
        """
        wt_manager = self._get_worktree_manager(project_id)
        worktree_path = wt_manager.get_worktree_path(
            module_id or "planning",
            agent_type
        )

        if not worktree_path:
            return False

        done_file = worktree_path / ".done"
        return done_file.exists()

    def merge_module(self, project_id: str, module_id: str, agent_type: str) -> bool:
        """
        合并模块代码

        Args:
            project_id: 项目ID
            module_id: 模块ID
            agent_type: Agent类型

        Returns:
            是否成功
        """
        wt_manager = self._get_worktree_manager(project_id)

        print(f"\n🔄 合并模块: {module_id}")
        return wt_manager.merge_worktree(
            module_id,
            agent_type,
            f"feat: {agent_type}完成{module_id}模块"
        )

    def get_project_status(self, project_id: str) -> Dict:
        """获取项目状态"""
        return self.state_manager.get_project_summary(project_id)

    def list_projects(self) -> List[Dict]:
        """列出所有项目"""
        return self.project_registry.list_projects()

    def wait_for_completion(
        self,
        project_id: str,
        agent_type: str,
        module_id: str = None,
        timeout: int = 3600,
        poll_interval: int = 5
    ) -> bool:
        """
        等待Agent完成

        Args:
            project_id: 项目ID
            agent_type: Agent类型
            module_id: 模块ID
            timeout: 超时时间（秒）
            poll_interval: 轮询间隔（秒）

        Returns:
            是否成功完成
        """
        start_time = time.time()

        while time.time() - start_time < timeout:
            if self.check_agent_completion(project_id, agent_type, module_id):
                print(f"✅ Agent完成: {agent_type}/{module_id or 'planning'}")
                return True

            time.sleep(poll_interval)

        print(f"⏱️ 等待超时: {agent_type}/{module_id or 'planning'}")
        return False
