#!/usr/bin/env python3
"""
Agent Launcher - Agent 启动器

功能:
- 创建 git worktree
- 复制 Agent 配置
- 构建启动命令
- 启动 Ghostty 窗口
"""

import os
import re
import json
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Dict, List, Any, Tuple
from dataclasses import dataclass


@dataclass
class AgentConfig:
    """Agent 配置"""
    name: str                           # Agent 名称
    emoji: str                          # 表情符号
    role: str                           # 角色描述
    identity_file: Optional[str] = None  # 身份文件路径
    system_prompt: Optional[str] = None  # 系统提示词
    worktree_branch: Optional[str] = None  # worktree 分支名
    expected_outputs: List[str] = None   # 预期输出文件
    env_vars: Dict[str, str] = None      # 环境变量
    
    def __post_init__(self):
        if self.expected_outputs is None:
            self.expected_outputs = []
        if self.env_vars is None:
            self.env_vars = {}


class AgentLauncher:
    """
    Agent 启动器
    
    使用示例:
        launcher = AgentLauncher("/path/to/repo", "/path/to/worktrees")
        
        config = AgentConfig(
            name="军师",
            emoji="🧠",
            role="架构规划",
            identity_file="/path/to/identity.md"
        )
        
        worktree_path = launcher.launch(config, project_name="myproject")
    """
    
    def __init__(
        self,
        repo_path: str,
        worktree_base: str,
        psb_root: Optional[str] = None,
        ghostty_cmd: str = "ghostty",
        claude_cmd: str = "claude"
    ):
        """
        初始化启动器
        
        Args:
            repo_path: Git 仓库路径
            worktree_base: worktree 基础目录
            psb_root: PSB 框架根目录
            ghostty_cmd: Ghostty 命令
            claude_cmd: Claude CLI 命令
        """
        self.repo_path = Path(repo_path).resolve()
        self.worktree_base = Path(worktree_base)
        self.psb_root = Path(psb_root) if psb_root else Path(__file__).parent.parent.parent
        self.ghostty_cmd = ghostty_cmd
        self.claude_cmd = claude_cmd
        
        # 确保目录存在
        self.worktree_base.mkdir(parents=True, exist_ok=True)
    
    def _sanitize_name(self, name: str) -> str:
        """标准化名称（用于文件路径）"""
        # 移除表情符号和特殊字符
        clean = re.sub(r'[^\w\s-]', '', name).strip()
        # 替换空格为连字符
        return clean.replace(' ', '-')
    
    def _get_worktree_path(self, project_name: str, agent_name: str) -> Path:
        """获取 worktree 路径"""
        clean_agent = self._sanitize_name(agent_name)
        return self.worktree_base / project_name / clean_agent
    
    def _get_branch_name(self, agent_name: str, project_name: str) -> str:
        """获取分支名称"""
        clean_agent = self._sanitize_name(agent_name)
        return f"agent/{project_name}/{clean_agent}"
    
    def create_worktree(
        self,
        project_name: str,
        agent_name: str,
        base_branch: str = "main"
    ) -> Tuple[Path, str]:
        """
        创建 git worktree
        
        Args:
            project_name: 项目名称
            agent_name: Agent 名称
            base_branch: 基础分支
            
        Returns:
            (worktree_path, branch_name) 元组
        """
        worktree_path = self._get_worktree_path(project_name, agent_name)
        branch_name = self._get_branch_name(agent_name, project_name)
        
        print(f"📁 创建 worktree: {worktree_path}")
        print(f"🌿 分支: {branch_name}")
        
        # 检查 worktree 是否已存在
        if worktree_path.exists():
            print(f"⚠️ Worktree 已存在，跳过创建")
            return (worktree_path, branch_name)
        
        # 确保基础分支存在
        try:
            subprocess.run(
                ["git", "rev-parse", "--verify", base_branch],
                cwd=self.repo_path,
                check=True,
                capture_output=True
            )
        except subprocess.CalledProcessError:
            # 尝试 master
            base_branch = "master"
        
        # 创建分支（如果不存在）
        try:
            subprocess.run(
                ["git", "branch", "-f", branch_name, base_branch],
                cwd=self.repo_path,
                check=True,
                capture_output=True
            )
            print(f"✅ 创建分支: {branch_name}")
        except subprocess.CalledProcessError as e:
            print(f"⚠️ 分支可能已存在: {e}")
        
        # 创建 worktree
        try:
            subprocess.run(
                ["git", "worktree", "add", "-B", branch_name, str(worktree_path), base_branch],
                cwd=self.repo_path,
                check=True,
                capture_output=True,
                text=True
            )
            print(f"✅ Worktree 创建成功")
        except subprocess.CalledProcessError as e:
            print(f"❌ 创建 worktree 失败: {e}")
            print(f"   stderr: {e.stderr}")
            raise
        
        return (worktree_path, branch_name)
    
    def setup_agent_identity(
        self,
        worktree_path: Path,
        config: AgentConfig
    ) -> Path:
        """
        设置 Agent 身份配置
        
        Args:
            worktree_path: worktree 路径
            config: Agent 配置
            
        Returns:
            身份文件路径
        """
        # 创建 .claude 目录
        claude_dir = worktree_path / ".claude"
        claude_dir.mkdir(exist_ok=True)
        
        # 复制或创建身份文件
        if config.identity_file and Path(config.identity_file).exists():
            # 复制现有身份文件
            src = Path(config.identity_file)
            dst = claude_dir / "IDENTITY.md"
            shutil.copy2(src, dst)
            print(f"📋 复制身份文件: {dst}")
        else:
            # 创建默认身份文件
            identity_content = self._generate_identity_file(config)
            identity_path = claude_dir / "IDENTITY.md"
            identity_path.write_text(identity_content, encoding='utf-8')
            print(f"📋 创建身份文件: {identity_path}")
        
        # 创建 SYSTEM.md（系统提示词）
        if config.system_prompt:
            system_path = claude_dir / "SYSTEM.md"
            system_path.write_text(config.system_prompt, encoding='utf-8')
            print(f"📝 创建系统提示词: {system_path}")
        
        # 创建 agent-info.json
        agent_info = {
            "name": config.name,
            "emoji": config.emoji,
            "role": config.role,
            "expected_outputs": config.expected_outputs,
            "env_vars": config.env_vars
        }
        info_path = claude_dir / "agent-info.json"
        info_path.write_text(json.dumps(agent_info, indent=2, ensure_ascii=False), encoding='utf-8')
        
        return claude_dir / "IDENTITY.md"
    
    def _generate_identity_file(self, config: AgentConfig) -> str:
        """生成默认身份文件内容"""
        return f"""# {config.emoji} {config.name}

## 角色
{config.role}

## 任务
执行分配给你的开发任务，完成后写入 `.done` 文件。

## 工作流
1. 读取项目配置和上下文
2. 分析任务需求
3. 执行任务
4. 验证输出
5. 写入 `.done` 文件标记完成

## 完成标准
- 所有预期输出文件已生成
- 代码通过基本验证
- `.done` 文件已创建，内容为 "completed"

## 预期输出
{chr(10).join(f"- {f}" for f in config.expected_outputs) or "无特定要求"}
"""
    
    def build_ghostty_command(
        self,
        worktree_path: Path,
        config: AgentConfig,
        project_name: str
    ) -> List[str]:
        """
        构建 Ghostty 启动命令
        
        使用 claude --system-prompt 加载 Agent 身份
        
        Args:
            worktree_path: worktree 路径
            config: Agent 配置
            project_name: 项目名称
            
        Returns:
            Ghostty 命令列表
        """
        # 窗口标题
        window_title = f"{config.emoji} {config.name} - {project_name}"
        
        # 读取 Agent 的 CLAUDE.md 文件
        agent_claude_md = self._get_agent_claude_md(config)
        
        # 构建完整的系统提示词
        system_prompt = f"""{agent_claude_md}

{'='*60}
🎯 当前任务
{'='*60}

项目: {project_name}
Agent: {config.emoji} {config.name}
角色: {config.role}
工作目录: {worktree_path}

{'='*60}
📋 任务要求
{'='*60}

1. 当前目录即为你的工作目录，直接在此开发
2. 预期输出文件:
{chr(10).join(f"   - {f}" for f in config.expected_outputs) or "   - 按项目要求完成"}

3. 完成后必须执行:
   echo "completed" > .done

4. 如果失败则执行:
   echo "failed: 失败原因" > .done

5. 使用 git 提交你的工作:
   git add .
   git commit -m "type: 描述 ({config.name})"

{'='*60}
⚠️  重要提醒
{'='*60}

- 必须实际写入文件，不能只输出到终端
- 使用 Read/Write/Edit/Bash 等工具操作文件
- 完成后创建 .done 文件，否则总舵主不知道你已完成

{'='*60}
"""
        
        # 构建启动命令 - 使用 --system-prompt 加载 Agent 身份
        # 将提示词写入临时文件，避免命令行过长
        prompt_file = worktree_path / ".claude" / "system_prompt.txt"
        prompt_file.write_text(system_prompt, encoding='utf-8')
        
        # Ghostty 命令 - 使用 zsh -c 执行 claude 并加载 system prompt
        init_script = f"""
cd "{worktree_path}"
echo "🚀 启动 {config.name}..."
echo "📁 Worktree: {worktree_path}"
echo "🎯 任务: {config.role}"
echo ""
echo "提示: 完成后执行: echo 'completed' > .done"
echo ""
{self.claude_cmd} --system-prompt "$(cat {prompt_file})"
""".strip()
        
        # Ghostty 命令
        cmd = [
            self.ghostty_cmd,
            "--title", window_title,
            "--working-directory", str(worktree_path),
            "-e", "zsh", "-c", init_script
        ]
        
        return cmd
    
    def _get_agent_claude_md(self, config: AgentConfig) -> str:
        """获取 Agent 的 CLAUDE.md 内容"""
        # 尝试从 PSB agents 目录读取
        agent_type_map = {
            "军师": "plan-agent",
            "基建狂魔": "setup-agent", 
            "逻辑鬼才": "backend-agent",
            "画界宗师": "frontend-agent",
            "数据管家": "admin-agent",
            "代码判官": "reviewer-agent",
            "测试专员": "gateway-agent"  # 暂时用 gateway 配置
        }
        
        # 尝试匹配 Agent 名称
        agent_type = None
        for name, type_key in agent_type_map.items():
            if name in config.name:
                agent_type = type_key
                break
        
        # 如果匹配不到，使用 role 或 name 推断
        if not agent_type:
            if "后端" in config.role or "API" in config.role:
                agent_type = "backend-agent"
            elif "前端" in config.role or "UI" in config.role:
                agent_type = "frontend-agent"
            elif "架构" in config.role or "规划" in config.role:
                agent_type = "plan-agent"
            elif "审查" in config.role:
                agent_type = "reviewer-agent"
            elif "初始化" in config.role:
                agent_type = "setup-agent"
            else:
                agent_type = "plan-agent"  # 默认
        
        # 读取 CLAUDE.md
        claude_md_path = self.psb_root / "psb" / "agents" / agent_type / "CLAUDE.md"
        
        if claude_md_path.exists():
            return claude_md_path.read_text(encoding='utf-8')
        else:
            # 返回默认提示词
            return f"""# {config.emoji} {config.name}

你是 {config.name}，{config.role}。

请使用 Claude Code 工具完成分配的任务。
"""

    def _build_system_prompt(self, config: AgentConfig, project_name: str) -> str:
        """构建系统提示词"""
        prompt_parts = [
            f"你是 {config.name} {config.emoji}，{config.role}",
            f"",
            f"当前项目: {project_name}",
            f"",
            f"你的任务:",
            f"1. 分析项目需求",
            f"2. 执行分配给你的工作",
            f"3. 完成后创建 `.done` 文件标记完成",
            f"",
            f"预期输出:",
        ]
        
        if config.expected_outputs:
            for output in config.expected_outputs:
                prompt_parts.append(f"- {output}")
        else:
            prompt_parts.append("- 按项目要求完成相应任务")
        
        prompt_parts.extend([
            "",
            "完成后执行: echo 'completed' > .done",
            "",
            "如遇失败执行: echo 'failed: 原因' > .done"
        ])
        
        return "\\n".join(prompt_parts)
    
    def launch(
        self,
        config: AgentConfig,
        project_name: str,
        base_branch: str = "main",
        auto_start: bool = True
    ) -> Dict[str, Any]:
        """
        启动 Agent
        
        Args:
            config: Agent 配置
            project_name: 项目名称
            base_branch: 基础分支
            auto_start: 是否自动启动 Ghostty 窗口
            
        Returns:
            启动结果字典
        """
        result = {
            "agent_name": config.name,
            "project_name": project_name,
            "success": False,
            "worktree_path": None,
            "branch_name": None,
            "process": None,
            "error": None
        }
        
        try:
            # 1. 创建 worktree
            worktree_path, branch_name = self.create_worktree(
                project_name, config.name, base_branch
            )
            result["worktree_path"] = str(worktree_path)
            result["branch_name"] = branch_name
            
            # 2. 设置 Agent 身份
            self.setup_agent_identity(worktree_path, config)
            
            # 3. 写入环境变量
            env_file = worktree_path / ".claude" / "env.sh"
            env_content = f"""# Agent 环境变量
export PSB_AGENT_NAME="{config.name}"
export PSB_AGENT_EMOJI="{config.emoji}"
export PSB_PROJECT_NAME="{project_name}"
export PSB_WORKTREE_PATH="{worktree_path}"
export PSB_BRANCH="{branch_name}"
"""
            for key, value in config.env_vars.items():
                env_content += f'export {key}="{value}"\\n'
            env_file.write_text(env_content, encoding='utf-8')
            
            # 4. 启动 Ghostty（如果需要）
            if auto_start:
                cmd = self.build_ghostty_command(worktree_path, config, project_name)
                
                print(f"🚀 启动 Ghostty: {' '.join(cmd[:5])}...")
                
                # 在后台启动 Ghostty
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True
                )
                
                result["process"] = process
                result["pid"] = process.pid
                print(f"✅ Ghostty 已启动 (PID: {process.pid})")
            
            result["success"] = True
            
        except Exception as e:
            result["error"] = str(e)
            print(f"❌ 启动 Agent 失败: {e}")
        
        return result
    
    def launch_multiple(
        self,
        configs: List[AgentConfig],
        project_name: str,
        base_branch: str = "main",
        auto_start: bool = True
    ) -> List[Dict[str, Any]]:
        """
        批量启动多个 Agent
        
        Args:
            configs: Agent 配置列表
            project_name: 项目名称
            base_branch: 基础分支
            auto_start: 是否自动启动
            
        Returns:
            启动结果列表
        """
        results = []
        
        for config in configs:
            print(f"\n{'='*60}")
            print(f"🚀 启动 Agent: {config.emoji} {config.name}")
            print(f"{'='*60}")
            
            result = self.launch(config, project_name, base_branch, auto_start)
            results.append(result)
            
            if result["success"]:
                print(f"✅ {config.name} 启动成功")
            else:
                print(f"❌ {config.name} 启动失败: {result.get('error')}")
        
        return results
    
    def remove_worktree(self, project_name: str, agent_name: str) -> bool:
        """
        移除 worktree
        
        Args:
            project_name: 项目名称
            agent_name: Agent 名称
            
        Returns:
            是否成功移除
        """
        worktree_path = self._get_worktree_path(project_name, agent_name)
        branch_name = self._get_branch_name(agent_name, project_name)
        
        try:
            # 移除 worktree
            if worktree_path.exists():
                subprocess.run(
                    ["git", "worktree", "remove", "-f", str(worktree_path)],
                    cwd=self.repo_path,
                    check=True,
                    capture_output=True
                )
                print(f"✅ 移除 worktree: {worktree_path}")
            
            # 删除分支
            try:
                subprocess.run(
                    ["git", "branch", "-D", branch_name],
                    cwd=self.repo_path,
                    check=True,
                    capture_output=True
                )
                print(f"✅ 删除分支: {branch_name}")
            except subprocess.CalledProcessError:
                pass  # 分支可能不存在
            
            return True
            
        except subprocess.CalledProcessError as e:
            print(f"❌ 移除 worktree 失败: {e}")
            return False


def load_agent_config(config_path: str) -> AgentConfig:
    """
    从 JSON 文件加载 Agent 配置
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        AgentConfig 对象
    """
    with open(config_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    return AgentConfig(**data)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Agent Launcher CLI")
    parser.add_argument("--repo", "-r", required=True, help="Git 仓库路径")
    parser.add_argument("--worktrees", "-w", required=True, help="Worktree 基础目录")
    parser.add_argument("--project", "-p", required=True, help="项目名称")
    parser.add_argument("--agent", "-a", required=True, help="Agent 名称")
    parser.add_argument("--emoji", "-e", default="🤖", help="Agent 表情符号")
    parser.add_argument("--role", help="Agent 角色描述")
    parser.add_argument("--identity", "-i", help="身份文件路径")
    parser.add_argument("--config", "-c", help="Agent 配置文件（JSON）")
    parser.add_argument("--base-branch", "-b", default="main", help="基础分支")
    parser.add_argument("--no-start", action="store_true", help="不启动 Ghostty")
    
    args = parser.parse_args()
    
    # 加载配置
    if args.config:
        config = load_agent_config(args.config)
    else:
        config = AgentConfig(
            name=args.agent,
            emoji=args.emoji,
            role=args.role or f"{args.agent} Agent",
            identity_file=args.identity
        )
    
    # 创建启动器
    launcher = AgentLauncher(args.repo, args.worktrees)
    
    # 启动 Agent
    result = launcher.launch(
        config=config,
        project_name=args.project,
        base_branch=args.base_branch,
        auto_start=not args.no_start
    )
    
    # 输出结果
    print("\n" + "="*60)
    print("启动结果")
    print("="*60)
    print(json.dumps(result, indent=2, default=str))
    
    sys.exit(0 if result["success"] else 1)
