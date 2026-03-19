"""
Agent连接器基类

所有Agent连接器的抽象基类
"""

import os
import json
import subprocess
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


@dataclass
class AgentTask:
    """Agent任务"""
    task_id: str
    agent_type: str
    project_id: str
    module_id: str = ""
    inputs: Dict[str, Any] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)
    status: str = TaskStatus.PENDING.value
    worktree_path: str = ""
    started_at: str = ""
    completed_at: str = ""
    error_message: str = ""

    def to_dict(self) -> Dict:
        return {
            'task_id': self.task_id,
            'agent_type': self.agent_type,
            'project_id': self.project_id,
            'module_id': self.module_id,
            'inputs': self.inputs,
            'outputs': self.outputs,
            'status': self.status,
            'worktree_path': self.worktree_path,
            'started_at': self.started_at,
            'completed_at': self.completed_at,
            'error_message': self.error_message,
        }


@dataclass
class AgentResult:
    """Agent执行结果"""
    success: bool
    outputs: Dict[str, Any] = field(default_factory=dict)
    error_message: str = ""
    review_score: float = 0.0
    issues: List[str] = field(default_factory=list)


class BaseConnector(ABC):
    """Agent连接器基类"""

    # Agent CLAUDE.md路径映射 (V2本地版本)
    AGENT_MD_PATHS = {
        "plan": "/Users/luchen/psb-framework/psb/v2/agents/plan-agent/CLAUDE.md",
        "backend": "/Users/luchen/psb-framework/psb/v2/agents/backend-agent/CLAUDE.md",
        "frontend": "/Users/luchen/psb-framework/psb/v2/agents/frontend-agent/CLAUDE.md",
        "reviewer": "/Users/luchen/psb-framework/psb/v2/agents/reviewer-agent/CLAUDE.md",
    }

    # Agent名称映射
    AGENT_NAMES = {
        "plan": "军师",
        "backend": "逻辑鬼才",
        "frontend": "画界宗师",
        "reviewer": "代码判官",
    }

    def __init__(self, agent_type: str):
        self.agent_type = agent_type
        self.agent_name = self.AGENT_NAMES.get(agent_type, agent_type)
        self.claude_md_path = self.AGENT_MD_PATHS.get(agent_type)
        self._process: Optional[subprocess.Popen] = None

    def get_claude_md_content(self) -> str:
        """获取Agent的CLAUDE.md内容"""
        if not self.claude_md_path or not os.path.exists(self.claude_md_path):
            raise FileNotFoundError(f"Agent配置不存在: {self.claude_md_path}")

        with open(self.claude_md_path, 'r', encoding='utf-8') as f:
            return f.read()

    def create_task_context_file(self, worktree_path: Path, task: AgentTask) -> Path:
        """创建任务上下文文件"""
        context_file = worktree_path / ".task_context.json"
        with open(context_file, 'w', encoding='utf-8') as f:
            json.dump(task.to_dict(), f, indent=2, ensure_ascii=False)
        return context_file

    def launch_in_ghostty(self, worktree_path: Path, window_title: str = None) -> bool:
        """在Ghostty中启动Agent"""
        if not window_title:
            window_title = f"{self.agent_name} - {self.agent_type}"

        # 创建启动脚本
        start_script = worktree_path / "_start_agent.sh"
        script_content = f'''#!/bin/bash
cd "{worktree_path}"
echo "🚀 启动 {self.agent_name}"
echo ""
echo "任务上下文:"
cat .task_context.json 2>/dev/null || echo "无上下文文件"
echo ""
echo "执行命令:"
echo "  claude --system-prompt '{self.claude_md_path}'"
echo ""
echo "完成后执行: echo completed > .done"
'''
        with open(start_script, 'w', encoding='utf-8') as f:
            f.write(script_content)
        os.chmod(start_script, 0o755)

        try:
            subprocess.Popen([
                "/Applications/Ghostty.app/Contents/MacOS/ghostty",
                "--title", window_title,
                "--working-directory", str(worktree_path),
                "-e", f"zsh -c 'cat _start_agent.sh; zsh'"
            ])
            return True
        except Exception as e:
            print(f"❌ 启动Ghostty失败: {e}")
            return False

    def check_completion(self, worktree_path: Path) -> bool:
        """检查任务是否完成"""
        done_file = worktree_path / ".done"
        return done_file.exists()

    def wait_for_completion(
        self,
        worktree_path: Path,
        timeout: int = 3600,
        poll_interval: int = 5
    ) -> bool:
        """等待任务完成"""
        start_time = time.time()

        while time.time() - start_time < timeout:
            if self.check_completion(worktree_path):
                return True
            time.sleep(poll_interval)

        return False

    def read_outputs(self, worktree_path: Path) -> Dict[str, Any]:
        """读取任务输出"""
        outputs = {}

        # 读取输出文件
        output_file = worktree_path / ".task_outputs.json"
        if output_file.exists():
            with open(output_file, 'r', encoding='utf-8') as f:
                outputs = json.load(f)

        return outputs

    @abstractmethod
    def prepare_task(self, task: AgentTask) -> AgentTask:
        """
        准备任务

        子类应该实现此方法，根据Agent类型准备特定的任务上下文
        """
        pass

    @abstractmethod
    def process_result(self, task: AgentTask) -> AgentResult:
        """
        处理执行结果

        子类应该实现此方法，根据Agent类型处理执行结果
        """
        pass

    def execute(self, task: AgentTask, worktree_path: Path, wait: bool = False) -> Optional[AgentResult]:
        """
        执行任务

        Args:
            task: 任务对象
            worktree_path: worktree路径
            wait: 是否等待完成

        Returns:
            如果wait=True，返回执行结果；否则返回None
        """
        # 准备任务
        task = self.prepare_task(task)
        task.worktree_path = str(worktree_path)

        # 创建上下文文件
        self.create_task_context_file(worktree_path, task)

        # 启动Agent
        window_title = f"{self.agent_name} - {task.project_id}/{task.module_id or 'plan'}"
        if not self.launch_in_ghostty(worktree_path, window_title):
            return None

        task.status = TaskStatus.RUNNING.value

        if wait:
            if self.wait_for_completion(worktree_path):
                task.status = TaskStatus.COMPLETED.value
                return self.process_result(task)
            else:
                task.status = TaskStatus.TIMEOUT.value
                return AgentResult(success=False, error_message="执行超时")

        return None

    def get_task_instructions(self) -> str:
        """获取任务指令说明"""
        return f"""
【{self.agent_name}任务指令】

1. 读取任务上下文: cat .task_context.json
2. 根据上下文执行工作
3. 完成后执行: echo completed > .done

可选：将输出写入 .task_outputs.json
"""
