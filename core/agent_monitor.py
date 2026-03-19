#!/usr/bin/env python3
"""
Agent Monitor - Agent 完成检测模块

功能:
- 检测 .done 文件
- 验证预期输出文件
- 检查 Git 提交
- 支持超时机制
"""

import os
import re
import time
import json
import subprocess
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any, Callable
from dataclasses import dataclass, field
from enum import Enum


class AgentStatus(Enum):
    """Agent 状态枚举"""
    PENDING = "pending"           # 等待中
    RUNNING = "running"           # 运行中
    COMPLETED = "completed"       # 已完成
    FAILED = "failed"             # 失败
    TIMEOUT = "timeout"           # 超时
    CANCELLED = "cancelled"       # 已取消


@dataclass
class AgentResult:
    """Agent 执行结果"""
    agent_name: str
    status: AgentStatus
    worktree_path: Path
    done_file_path: Path
    message: str = ""
    output_files: Dict[str, bool] = field(default_factory=dict)
    git_commit: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    retry_count: int = 0
    
    @property
    def duration(self) -> Optional[timedelta]:
        """计算执行时长"""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "agent_name": self.agent_name,
            "status": self.status.value,
            "worktree_path": str(self.worktree_path),
            "done_file_path": str(self.done_file_path),
            "message": self.message,
            "output_files": self.output_files,
            "git_commit": self.git_commit,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration.total_seconds() if self.duration else None,
            "retry_count": self.retry_count
        }


class AgentMonitor:
    """
    Agent 监控器
    
    使用示例:
        monitor = AgentMonitor("/path/to/worktree")
        result = monitor.wait_for_completion("军师", timeout=1800)
        
        if result.status == AgentStatus.COMPLETED:
            print(f"Agent 成功完成! 耗时: {result.duration}")
        else:
            print(f"Agent 失败: {result.message}")
    """
    
    def __init__(
        self,
        worktree_base_path: str,
        poll_interval: float = 5.0,
        on_status_change: Optional[Callable[[str, AgentStatus, str], None]] = None
    ):
        """
        初始化监控器
        
        Args:
            worktree_base_path: worktree 基础路径
            poll_interval: 轮询间隔（秒）
            on_status_change: 状态变化回调函数 (agent_name, status, message)
        """
        self.worktree_base = Path(worktree_base_path)
        self.poll_interval = poll_interval
        self.on_status_change = on_status_change
        self._stop_flag = False
        
    def _notify_status_change(self, agent_name: str, status: AgentStatus, message: str = ""):
        """通知状态变化"""
        if self.on_status_change:
            try:
                self.on_status_change(agent_name, status, message)
            except Exception as e:
                print(f"⚠️ 状态回调错误: {e}")
    
    def get_done_file_path(self, agent_name: str) -> Path:
        """
        获取 .done 文件路径
        
        Args:
            agent_name: Agent 名称
            
        Returns:
            .done 文件路径
        """
        # 标准化 agent 名称（移除表情符号和空格）
        clean_name = re.sub(r'[^\w\s-]', '', agent_name).strip().replace(' ', '-')
        return self.worktree_base / clean_name / ".done"
    
    def read_done_file(self, done_file_path: Path) -> Optional[tuple]:
        """
        读取 .done 文件内容
        
        Args:
            done_file_path: .done 文件路径
            
        Returns:
            (status, message) 元组，如果文件不存在返回 None
        """
        if not done_file_path.exists():
            return None
        
        try:
            content = done_file_path.read_text(encoding='utf-8').strip()
            
            # 解析状态
            if content.startswith("completed"):
                return (AgentStatus.COMPLETED, content[len("completed"):].strip() or "Agent 成功完成")
            elif content.startswith("failed:"):
                return (AgentStatus.FAILED, content[len("failed:"):].strip() or "Agent 执行失败")
            elif content.startswith("failed"):
                return (AgentStatus.FAILED, content[len("failed"):].strip() or "Agent 执行失败")
            else:
                # 兼容旧格式：只写状态
                if content == "completed":
                    return (AgentStatus.COMPLETED, "Agent 成功完成")
                elif content == "failed":
                    return (AgentStatus.FAILED, "Agent 执行失败")
                else:
                    return (AgentStatus.COMPLETED, content)
        
        except Exception as e:
            return (AgentStatus.FAILED, f"读取 .done 文件失败: {e}")
    
    def check_output_files(
        self,
        agent_name: str,
        expected_files: List[str]
    ) -> Dict[str, bool]:
        """
        验证预期输出文件是否存在
        
        Args:
            agent_name: Agent 名称
            expected_files: 预期文件列表（相对路径）
            
        Returns:
            文件存在状态字典
        """
        clean_name = re.sub(r'[^\w\s-]', '', agent_name).strip().replace(' ', '-')
        worktree_path = self.worktree_base / clean_name
        
        result = {}
        for file_path in expected_files:
            full_path = worktree_path / file_path
            exists = full_path.exists()
            
            # 如果是目录，检查是否非空
            if exists and full_path.is_dir():
                exists = any(full_path.iterdir())
            # 如果是文件，检查是否非空
            elif exists and full_path.is_file():
                exists = full_path.stat().st_size > 0
            
            result[file_path] = exists
        
        return result
    
    def check_git_commit(self, agent_name: str) -> Optional[str]:
        """
        检查 Agent worktree 的最新 Git 提交
        
        Args:
            agent_name: Agent 名称
            
        Returns:
            最新的 commit hash，如果失败返回 None
        """
        clean_name = re.sub(r'[^\w\s-]', '', agent_name).strip().replace(' ', '-')
        worktree_path = self.worktree_base / clean_name
        
        if not worktree_path.exists():
            return None
        
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=worktree_path,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        
        return None
    
    def wait_for_completion(
        self,
        agent_name: str,
        expected_files: Optional[List[str]] = None,
        timeout: int = 1800,
        check_git: bool = True
    ) -> AgentResult:
        """
        等待 Agent 完成
        
        Args:
            agent_name: Agent 名称
            expected_files: 预期输出文件列表（可选）
            timeout: 超时时间（秒），默认 30 分钟
            check_git: 是否检查 Git 提交
            
        Returns:
            AgentResult 对象
        """
        clean_name = re.sub(r'[^\w\s-]', '', agent_name).strip().replace(' ', '-')
        worktree_path = self.worktree_base / clean_name
        done_file_path = worktree_path / ".done"
        
        result = AgentResult(
            agent_name=agent_name,
            status=AgentStatus.PENDING,
            worktree_path=worktree_path,
            done_file_path=done_file_path,
            start_time=datetime.now()
        )
        
        self._notify_status_change(agent_name, AgentStatus.RUNNING, "开始监控...")
        
        start_time = time.time()
        last_log = ""
        
        while not self._stop_flag:
            elapsed = time.time() - start_time
            
            # 检查超时
            if elapsed > timeout:
                result.status = AgentStatus.TIMEOUT
                result.end_time = datetime.now()
                result.message = f"监控超时（{timeout}秒）"
                self._notify_status_change(agent_name, AgentStatus.TIMEOUT, result.message)
                return result
            
            # 读取 .done 文件
            done_content = self.read_done_file(done_file_path)
            
            if done_content:
                status, message = done_content
                result.status = status
                result.message = message
                result.end_time = datetime.now()
                
                # 验证输出文件
                if expected_files and status == AgentStatus.COMPLETED:
                    result.output_files = self.check_output_files(agent_name, expected_files)
                    
                    # 检查是否所有文件都存在
                    missing_files = [f for f, exists in result.output_files.items() if not exists]
                    if missing_files:
                        result.status = AgentStatus.FAILED
                        result.message = f"缺少预期输出文件: {', '.join(missing_files)}"
                
                # 检查 Git 提交
                if check_git:
                    result.git_commit = self.check_git_commit(agent_name)
                
                self._notify_status_change(agent_name, status, result.message)
                return result
            
            # 显示进度（每 60 秒）
            current_log = f"⏳ 等待 {agent_name}... ({int(elapsed)}秒)"
            if current_log != last_log and int(elapsed) % 60 == 0:
                print(current_log)
                last_log = current_log
            
            time.sleep(self.poll_interval)
        
        # 被停止
        result.status = AgentStatus.CANCELLED
        result.end_time = datetime.now()
        result.message = "监控被取消"
        self._notify_status_change(agent_name, AgentStatus.CANCELLED, result.message)
        return result
    
    def wait_for_multiple(
        self,
        agent_configs: List[Dict[str, Any]],
        global_timeout: int = 3600
    ) -> Dict[str, AgentResult]:
        """
        等待多个 Agent 完成（并行监控）
        
        Args:
            agent_configs: Agent 配置列表，每项包含:
                - name: Agent 名称
                - expected_files: 预期文件列表（可选）
                - timeout: 单独超时时间（可选）
            global_timeout: 全局超时时间
            
        Returns:
            Agent 名称到 AgentResult 的映射
        """
        import concurrent.futures
        
        results = {}
        start_time = time.time()
        
        def monitor_single(config: Dict[str, Any]) -> tuple:
            name = config["name"]
            timeout = config.get("timeout", 1800)
            expected_files = config.get("expected_files")
            check_git = config.get("check_git", True)
            
            # 计算剩余时间
            elapsed = time.time() - start_time
            remaining = global_timeout - elapsed
            
            if remaining <= 0:
                result = AgentResult(
                    agent_name=name,
                    status=AgentStatus.TIMEOUT,
                    worktree_path=self.worktree_base / name,
                    done_file_path=self.get_done_file_path(name),
                    message="全局超时"
                )
                return (name, result)
            
            # 使用较小的超时时间
            actual_timeout = min(timeout, int(remaining))
            
            result = self.wait_for_completion(
                agent_name=name,
                expected_files=expected_files,
                timeout=actual_timeout,
                check_git=check_git
            )
            return (name, result)
        
        # 使用线程池并行监控
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(agent_configs)) as executor:
            futures = {executor.submit(monitor_single, config): config["name"] 
                      for config in agent_configs}
            
            for future in concurrent.futures.as_completed(futures):
                name = futures[future]
                try:
                    _, result = future.result()
                    results[name] = result
                    print(f"✅ {name} 完成: {result.status.value}")
                except Exception as e:
                    print(f"❌ 监控 {name} 时出错: {e}")
                    results[name] = AgentResult(
                        agent_name=name,
                        status=AgentStatus.FAILED,
                        worktree_path=self.worktree_base / name,
                        done_file_path=self.get_done_file_path(name),
                        message=f"监控异常: {e}"
                    )
        
        return results
    
    def stop(self):
        """停止监控"""
        self._stop_flag = True
    
    def reset(self):
        """重置监控器"""
        self._stop_flag = False
    
    def cleanup_done_file(self, agent_name: str) -> bool:
        """
        清理 .done 文件
        
        Args:
            agent_name: Agent 名称
            
        Returns:
            是否成功删除
        """
        done_file_path = self.get_done_file_path(agent_name)
        
        try:
            if done_file_path.exists():
                done_file_path.unlink()
                return True
        except Exception as e:
            print(f"⚠️ 清理 .done 文件失败: {e}")
        
        return False
    
    def write_done_file(
        self,
        agent_name: str,
        status: AgentStatus,
        message: str = ""
    ) -> bool:
        """
        写入 .done 文件（供 Agent 使用）
        
        Args:
            agent_name: Agent 名称
            status: 状态
            message: 附加消息
            
        Returns:
            是否成功写入
        """
        clean_name = re.sub(r'[^\w\s-]', '', agent_name).strip().replace(' ', '-')
        worktree_path = self.worktree_base / clean_name
        done_file_path = worktree_path / ".done"
        
        try:
            worktree_path.mkdir(parents=True, exist_ok=True)
            
            if status == AgentStatus.COMPLETED:
                content = f"completed {message}".strip()
            elif status == AgentStatus.FAILED:
                content = f"failed: {message}".strip()
            else:
                content = f"{status.value}: {message}".strip()
            
            done_file_path.write_text(content, encoding='utf-8')
            return True
        
        except Exception as e:
            print(f"❌ 写入 .done 文件失败: {e}")
            return False


def create_done_file(
    worktree_path: str,
    status: str = "completed",
    message: str = ""
) -> bool:
    """
    便捷函数：创建 .done 文件
    
    供 Agent 调用，标记任务完成状态。
    
    Args:
        worktree_path: worktree 路径
        status: 状态（completed/failed）
        message: 状态消息
        
    Returns:
        是否成功创建
        
    Example:
        >>> from psb.core.agent_monitor import create_done_file
        >>> create_done_file("/path/to/worktree", "completed", "任务完成！")
        >>> create_done_file("/path/to/worktree", "failed", "构建错误")
    """
    try:
        done_file = Path(worktree_path) / ".done"
        done_file.parent.mkdir(parents=True, exist_ok=True)
        
        if status == "completed":
            content = f"completed {message}".strip()
        elif status == "failed":
            content = f"failed: {message}".strip()
        else:
            content = f"{status}: {message}".strip()
        
        done_file.write_text(content, encoding='utf-8')
        print(f"✅ 已创建 .done 文件: {done_file}")
        return True
    
    except Exception as e:
        print(f"❌ 创建 .done 文件失败: {e}")
        return False


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Agent Monitor CLI")
    parser.add_argument("worktree", help="Worktree 路径")
    parser.add_argument("--agent", "-a", required=True, help="Agent 名称")
    parser.add_argument("--timeout", "-t", type=int, default=1800, help="超时时间（秒）")
    parser.add_argument("--files", "-f", nargs="+", help="预期输出文件")
    parser.add_argument("--write-done", choices=["completed", "failed"], help="写入 .done 文件")
    parser.add_argument("--message", "-m", default="", help="状态消息")
    
    args = parser.parse_args()
    
    if args.write_done:
        # 写入模式
        success = create_done_file(
            args.worktree,
            args.write_done,
            args.message
        )
        sys.exit(0 if success else 1)
    else:
        # 监控模式
        monitor = AgentMonitor(args.worktree)
        result = monitor.wait_for_completion(
            agent_name=args.agent,
            expected_files=args.files,
            timeout=args.timeout
        )
        
        print("\n" + "=" * 60)
        print(f"监控结果: {result.agent_name}")
        print("=" * 60)
        print(f"状态: {result.status.value}")
        print(f"消息: {result.message}")
        
        if result.duration:
            print(f"耗时: {result.duration}")
        
        if result.output_files:
            print("\n输出文件检查:")
            for file, exists in result.output_files.items():
                status = "✅" if exists else "❌"
                print(f"  {status} {file}")
        
        if result.git_commit:
            print(f"\nGit Commit: {result.git_commit[:8]}")
        
        # 保存结果
        result_file = Path(args.worktree) / f"{args.agent}-result.json"
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(result.to_dict(), f, indent=2, ensure_ascii=False)
        print(f"\n结果已保存: {result_file}")
        
        sys.exit(0 if result.status == AgentStatus.COMPLETED else 1)
