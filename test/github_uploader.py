#!/usr/bin/env python3
"""
GitHub Issue 上传器
上传测试报告和 GIF 到 GitHub Issue
"""

import os
import json
import base64
import subprocess
from pathlib import Path
from typing import Optional, Dict, List


class GitHubUploader:
    """GitHub Issue 上传器"""
    
    def __init__(self, repo: Optional[str] = None, token: Optional[str] = None):
        """
        初始化上传器
        
        Args:
            repo: GitHub 仓库名，如 "xwppclwi/psb-framework"
            token: GitHub Personal Access Token
        """
        self.repo = repo or self._detect_repo()
        self.token = token or os.environ.get("GITHUB_TOKEN")
    
    def _detect_repo(self) -> Optional[str]:
        """从 git remote 自动检测仓库"""
        try:
            result = subprocess.run(
                ["git", "remote", "get-url", "origin"],
                capture_output=True,
                text=True,
                cwd=os.getcwd()
            )
            if result.returncode == 0:
                url = result.stdout.strip()
                # 处理 HTTPS 和 SSH 格式
                if "github.com" in url:
                    if url.startswith("https://"):
                        # https://github.com/user/repo.git
                        parts = url.split("github.com/")[1].replace(".git", "")
                        return parts
                    elif url.startswith("git@"):
                        # git@github.com:user/repo.git
                        parts = url.split(":")[1].replace(".git", "")
                        return parts
        except:
            pass
        return None
    
    def upload_gif_to_issue(
        self,
        issue_number: int,
        gif_path: str,
        comment: Optional[str] = None
    ) -> bool:
        """
        上传 GIF 到 GitHub Issue
        
        Args:
            issue_number: Issue 编号
            gif_path: GIF 文件路径
            comment: 附加评论
        
        Returns:
            是否成功
        """
        if not self.repo:
            print("❌ 无法确定 GitHub 仓库")
            return False
        
        gif_path = Path(gif_path)
        if not gif_path.exists():
            print(f"❌ GIF 文件不存在: {gif_path}")
            return False
        
        print(f"\n📤 上传到 GitHub Issue #{issue_number}...")
        
        # 构建评论内容
        body = self._build_comment_body(gif_path, comment)
        
        # 使用 gh CLI 添加评论
        cmd = [
            "gh", "issue", "comment", str(issue_number),
            "--body", body,
            "--repo", self.repo
        ]
        
        env = os.environ.copy()
        if self.token:
            env["GITHUB_TOKEN"] = self.token
        
        result = subprocess.run(cmd, capture_output=True, text=True, env=env)
        
        if result.returncode == 0:
            print(f"   ✓ 已上传到 Issue #{issue_number}")
            return True
        else:
            print(f"   ❌ 上传失败: {result.stderr}")
            return False
    
    def _build_comment_body(
        self,
        gif_path: Path,
        comment: Optional[str] = None
    ) -> str:
        """构建评论内容"""
        # 读取 GIF 并转为 base64（GitHub 不支持直接上传文件到评论）
        # 实际应该先上传到 GitHub Assets 或其他图床
        # 这里简化处理，只添加文件路径引用
        
        body_parts = ["## 🎬 自动化测试报告"]
        
        if comment:
            body_parts.append(f"\n{comment}")
        
        body_parts.extend([
            "\n**测试过程记录：**",
            f"📁 GIF 文件: `{gif_path}`",
            f"📦 文件大小: {gif_path.stat().st_size / 1024:.1f} KB",
            "\n---",
            f"*由 PSB Reviewer Agent 自动生成*"
        ])
        
        return "\n".join(body_parts)
    
    def update_issue_with_test_report(
        self,
        issue_number: int,
        test_report: Dict,
        gif_path: Optional[str] = None
    ) -> bool:
        """
        更新 Issue 添加完整测试报告
        
        Args:
            issue_number: Issue 编号
            test_report: 测试报告字典
            gif_path: GIF 文件路径（可选）
        """
        body = self._build_test_report_body(test_report, gif_path)
        
        cmd = [
            "gh", "issue", "comment", str(issue_number),
            "--body", body,
            "--repo", self.repo
        ]
        
        env = os.environ.copy()
        if self.token:
            env["GITHUB_TOKEN"] = self.token
        
        result = subprocess.run(cmd, capture_output=True, text=True, env=env)
        
        if result.returncode == 0:
            print(f"   ✓ 测试报告已添加到 Issue #{issue_number}")
            return True
        else:
            print(f"   ❌ 更新失败: {result.stderr}")
            return False
    
    def _build_test_report_body(
        self,
        report: Dict,
        gif_path: Optional[str] = None
    ) -> str:
        """构建测试报告内容"""
        lines = [
            "## 🧪 自动化测试报告",
            "",
            f"**测试结果概览**",
            f"- ✅ 成功: {report.get('success', 0)}",
            f"- ❌ 失败: {report.get('failed', 0)}",
            f"- 📊 成功率: {report.get('success_rate', 'N/A')}",
            "",
            "**详细结果：**",
            "| # | 指令 | 状态 | 耗时 |",
            "|---|------|------|------|"
        ]
        
        for i, result in enumerate(report.get('results', []), 1):
            cmd = result.get('command', 'N/A')[:30]
            status = "✅ 成功" if result.get('status') == 'success' else "❌ 失败"
            duration = f"{result.get('duration', 0):.1f}s"
            lines.append(f"| {i} | {cmd}... | {status} | {duration} |")
        
        if gif_path:
            lines.extend([
                "",
                "**测试过程记录：**",
                f"📁 GIF: `{gif_path}`"
            ])
        
        lines.extend([
            "",
            "---",
            "*由 PSB Reviewer Agent 自动生成*"
        ])
        
        return "\n".join(lines)
    
    @staticmethod
    def check_gh_cli() -> bool:
        """检查 gh CLI 是否安装"""
        result = subprocess.run(
            ["which", "gh"],
            capture_output=True
        )
        return result.returncode == 0
