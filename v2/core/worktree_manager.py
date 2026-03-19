"""
Git Worktree 管理模块

管理Agent的工作目录：
- 创建worktree
- 删除worktree
- 合并变更
- 清理环境
"""

import os
import subprocess
import shutil
from pathlib import Path
from typing import Optional, List, Dict
from dataclasses import dataclass


@dataclass
class WorktreeInfo:
    """Worktree信息"""
    path: str
    branch: str
    commit: str
    is_detached: bool = False


class WorktreeManager:
    """Git Worktree管理器"""

    # Worktree根目录
    WORKTREE_BASE_DIR = "/Users/luchen/psb-framework/worktrees"

    def __init__(self, project_id: str):
        self.project_id = project_id
        self.project_worktree_dir = Path(self.WORKTREE_BASE_DIR) / project_id
        self.project_worktree_dir.mkdir(parents=True, exist_ok=True)

        # 获取项目主仓库路径
        self.project_registry = ProjectRegistry()
        self.project_path = self.project_registry.get_project_path(project_id)

    def _run_git_command(self, args: List[str], cwd: str = None) -> tuple:
        """运行git命令"""
        try:
            result = subprocess.run(
                ["git"] + args,
                cwd=cwd or str(self.project_path),
                capture_output=True,
                text=True,
                check=True
            )
            return True, result.stdout
        except subprocess.CalledProcessError as e:
            return False, e.stderr

    def create_worktree(self, module_id: str, agent_type: str) -> Optional[Path]:
        """
        为模块创建worktree

        Args:
            module_id: 模块ID
            agent_type: Agent类型 (plan/backend/frontend/reviewer)

        Returns:
            worktree路径
        """
        worktree_name = f"{agent_type}-{module_id}"
        worktree_path = self.project_worktree_dir / worktree_name
        branch_name = f"agent/{agent_type}/{module_id}"

        # 检查worktree是否已存在
        if worktree_path.exists():
            print(f"⚠️ Worktree已存在: {worktree_path}")
            return worktree_path

        # 检查主仓库是否是git仓库
        git_dir = self.project_path / ".git"
        if not git_dir.exists():
            print(f"⚠️ 项目不是git仓库，初始化...")
            success, output = self._run_git_command(["init"])
            if not success:
                print(f"❌ Git初始化失败: {output}")
                return None

        # 创建分支（如果不存在）
        success, _ = self._run_git_command(["branch", branch_name])
        if not success:
            # 分支可能已存在，忽略错误
            pass

        # 创建worktree
        success, output = self._run_git_command([
            "worktree", "add", "-b", branch_name,
            str(worktree_path), "HEAD"
        ])

        if not success:
            # 尝试不使用-b（分支已存在的情况）
            success, output = self._run_git_command([
                "worktree", "add",
                str(worktree_path), branch_name
            ])

        if success:
            print(f"✅ Worktree创建成功: {worktree_path}")
            return worktree_path
        else:
            print(f"❌ Worktree创建失败: {output}")
            return None

    def remove_worktree(self, module_id: str, agent_type: str, force: bool = False) -> bool:
        """
        删除worktree

        Args:
            module_id: 模块ID
            agent_type: Agent类型
            force: 是否强制删除
        """
        worktree_name = f"{agent_type}-{module_id}"
        worktree_path = self.project_worktree_dir / worktree_name

        if not worktree_path.exists():
            print(f"⚠️ Worktree不存在: {worktree_path}")
            return True

        # 使用git worktree remove
        args = ["worktree", "remove"]
        if force:
            args.append("--force")
        args.append(str(worktree_path))

        success, output = self._run_git_command(args)

        if success:
            print(f"✅ Worktree已删除: {worktree_path}")
            return True
        else:
            print(f"❌ Worktree删除失败: {output}")
            # 尝试手动删除
            try:
                shutil.rmtree(worktree_path)
                print(f"✅ Worktree手动删除成功")
                return True
            except Exception as e:
                print(f"❌ 手动删除失败: {e}")
                return False

    def list_worktrees(self) -> List[WorktreeInfo]:
        """列出所有worktree"""
        success, output = self._run_git_command(["worktree", "list", "--porcelain"])

        worktrees = []
        if success:
            current = {}
            for line in output.strip().split('\n'):
                if line.startswith('worktree '):
                    if current:
                        worktrees.append(WorktreeInfo(**current))
                    current = {'path': line[9:]}
                elif line.startswith('HEAD '):
                    current['commit'] = line[5:]
                elif line.startswith('branch '):
                    current['branch'] = line[7:].replace('refs/heads/', '')
                elif line == 'detached':
                    current['is_detached'] = True

            if current:
                worktrees.append(WorktreeInfo(**current))

        return worktrees

    def get_worktree_path(self, module_id: str, agent_type: str) -> Optional[Path]:
        """获取worktree路径"""
        worktree_name = f"{agent_type}-{module_id}"
        worktree_path = self.project_worktree_dir / worktree_name

        if worktree_path.exists():
            return worktree_path
        return None

    def merge_worktree(self, module_id: str, agent_type: str, message: str = None) -> bool:
        """
        合并worktree到主分支

        Args:
            module_id: 模块ID
            agent_type: Agent类型
            message: 合并提交信息
        """
        worktree_name = f"{agent_type}-{module_id}"
        branch_name = f"agent/{agent_type}/{module_id}"

        # 检查worktree是否有变更
        worktree_path = self.project_worktree_dir / worktree_name
        if not worktree_path.exists():
            print(f"❌ Worktree不存在: {worktree_path}")
            return False

        # 切换到worktree并提交变更
        success, output = self._run_git_command(["status", "--porcelain"], cwd=str(worktree_path))
        if success and output.strip():
            # 有变更，提交
            self._run_git_command(["add", "."], cwd=str(worktree_path))
            commit_msg = message or f"feat: {agent_type}完成{module_id}模块"
            success, output = self._run_git_command(
                ["commit", "-m", commit_msg],
                cwd=str(worktree_path)
            )
            if not success:
                print(f"⚠️ 提交失败（可能无变更）: {output}")

        # 切换回主分支并合并
        success, output = self._run_git_command(["checkout", "main"])
        if not success:
            # 尝试master
            success, output = self._run_git_command(["checkout", "master"])
        if not success:
            print(f"❌ 无法切换到主分支: {output}")
            return False

        # 合并分支
        success, output = self._run_git_command(["merge", branch_name, "--no-ff", "-m", f"merge: {agent_type}/{module_id}"])
        if success:
            print(f"✅ 合并成功: {branch_name} -> main")
            return True
        else:
            print(f"❌ 合并失败: {output}")
            return False

    def cleanup_all(self, force: bool = False) -> None:
        """清理所有worktree"""
        worktrees = self.list_worktrees()

        for wt in worktrees:
            wt_path = Path(wt.path)
            if str(wt_path).startswith(str(self.project_worktree_dir)):
                self._run_git_command(["worktree", "remove", "--force" if force else "", str(wt_path)])

        # 清理目录
        if self.project_worktree_dir.exists():
            shutil.rmtree(self.project_worktree_dir)
            print(f"✅ 已清理所有worktree: {self.project_worktree_dir}")

    def is_worktree_clean(self, module_id: str, agent_type: str) -> bool:
        """检查worktree是否干净（无未提交变更）"""
        worktree_path = self.get_worktree_path(module_id, agent_type)
        if not worktree_path:
            return False

        success, output = self._run_git_command(
            ["status", "--porcelain"],
            cwd=str(worktree_path)
        )

        return success and not output.strip()

    def get_worktree_branch(self, module_id: str, agent_type: str) -> Optional[str]:
        """获取worktree所在分支"""
        worktree_path = self.get_worktree_path(module_id, agent_type)
        if not worktree_path:
            return None

        success, output = self._run_git_command(
            ["rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(worktree_path)
        )

        if success:
            return output.strip()
        return None


# 避免循环导入
from .project_registry import ProjectRegistry
