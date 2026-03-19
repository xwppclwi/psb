#!/usr/bin/env python3
"""
Page Agent 测试运行器
使用 Alibaba Page Agent + Ollama 驱动浏览器自动化测试
"""

import os
import time
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Optional, Callable

try:
    from playwright.sync_api import sync_playwright, Page, Browser
except ImportError:
    raise ImportError("需要安装 playwright: pip3 install playwright")


class PageAgentRunner:
    """Page Agent 测试运行器"""
    
    def __init__(
        self,
        model: str = "qwen2.5:14b",
        base_url: str = "http://localhost:11434/v1",
        screen_width: int = 1280,
        screen_height: int = 800,
        headless: bool = False
    ):
        self.model = model
        self.base_url = base_url
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.headless = headless
        
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.test_results: List[Dict] = []
        
    def ensure_ollama(self) -> bool:
        """确保 Ollama 服务运行"""
        try:
            result = subprocess.run(
                ["curl", "-s", "http://localhost:11434/api/tags"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                return True
        except:
            pass
        
        # 尝试启动 Ollama
        print("🔄 启动 Ollama 服务...")
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(3)
        return True
    
    def start_browser(self, initial_url: str = "about:blank"):
        """启动浏览器"""
        print("🌐 启动浏览器...")
        
        playwright = sync_playwright().start()
        self.browser = playwright.chromium.launch(
            headless=self.headless,
            args=[
                f"--window-size={self.screen_width},{self.screen_height}",
                "--window-position=100,50",
                "--disable-blink-features=AutomationControlled"  # 隐藏自动化标记
            ]
        )
        
        context = self.browser.new_context(
            viewport={"width": self.screen_width, "height": self.screen_height}
        )
        self.page = context.new_page()
        
        if initial_url != "about:blank":
            self.page.goto(initial_url, wait_until="networkidle")
            time.sleep(2)
        
        print("   ✓ 浏览器启动完成")
    
    def wait_for_page_agent(self, timeout: int = 10) -> bool:
        """等待 Page Agent UI 加载"""
        print("⏳ 等待 Page Agent 初始化...")
        try:
            # 等待 Page Agent 输入框出现
            self.page.wait_for_selector(
                "._taskInput_gtdpc_573",
                timeout=timeout * 1000
            )
            print("   ✓ Page Agent 已就绪")
            return True
        except:
            print("   ⚠️ Page Agent 未加载，页面可能不包含 Page Agent")
            return False
    
    def execute_command(
        self,
        command: str,
        wait_time: int = 8,
        on_step: Optional[Callable] = None
    ) -> Dict:
        """
        执行单个 Page Agent 指令
        
        Args:
            command: 自然语言指令，如"填写用户名为 admin"
            wait_time: 等待执行完成的时间（秒）
            on_step: 回调函数，接收执行状态
        
        Returns:
            执行结果字典
        """
        result = {
            "command": command,
            "status": "pending",
            "start_time": time.time()
        }
        
        print(f"\n🤖 Page Agent 指令: \"{command}\"")
        
        try:
            # 找到 Page Agent 输入框
            agent_input = self.page.locator("._taskInput_gtdpc_573")
            
            # 点击并输入指令
            agent_input.click()
            time.sleep(0.3)
            agent_input.fill("")
            time.sleep(0.2)
            agent_input.fill(command)
            time.sleep(0.5)
            
            if on_step:
                on_step("input_filled", {"command": command})
            
            # 提交指令
            print(f"   ⏳ 提交给 AI 执行...")
            agent_input.press("Enter")
            
            if on_step:
                on_step("submitted", {})
            
            # 等待 AI 执行
            time.sleep(wait_time)
            
            result["status"] = "success"
            result["end_time"] = time.time()
            result["duration"] = result["end_time"] - result["start_time"]
            
            print(f"   ✓ 执行完成")
            
        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)
            print(f"   ❌ 执行失败: {e}")
        
        self.test_results.append(result)
        return result
    
    def run_test_sequence(
        self,
        url: str,
        commands: List[str],
        wait_between: int = 3,
        on_progress: Optional[Callable] = None
    ) -> List[Dict]:
        """
        运行测试指令序列
        
        Args:
            url: 测试页面 URL
            commands: 指令列表
            wait_between: 指令间等待时间
            on_progress: 进度回调 (current, total, result)
        
        Returns:
            所有执行结果
        """
        self.test_results = []
        
        # 打开页面
        print(f"\n📄 打开测试页面: {url}")
        self.page.goto(url, wait_until="networkidle")
        time.sleep(3)
        
        # 等待 Page Agent
        if not self.wait_for_page_agent():
            print("⚠️ 警告: Page Agent 未就绪，可能无法正常执行")
        
        print(f"\n{'='*60}")
        print(f"🧠 开始执行 {len(commands)} 个测试指令")
        print(f"{'='*60}")
        
        # 执行指令序列
        for i, command in enumerate(commands, 1):
            if on_progress:
                on_progress(i, len(commands), None)
            
            result = self.execute_command(command)
            
            if on_progress:
                on_progress(i, len(commands), result)
            
            # 指令间等待
            if i < len(commands):
                time.sleep(wait_between)
        
        # 最终等待
        print(f"\n⏳ 等待观察最终结果...")
        time.sleep(5)
        
        return self.test_results
    
    def take_screenshot(self, path: str) -> str:
        """截图保存"""
        self.page.screenshot(path=path)
        return path
    
    def close(self):
        """关闭浏览器"""
        if self.browser:
            self.browser.close()
            print("\n🛑 浏览器已关闭")
    
    def generate_report(self) -> Dict:
        """生成测试报告"""
        total = len(self.test_results)
        success = sum(1 for r in self.test_results if r["status"] == "success")
        failed = total - success
        
        return {
            "total": total,
            "success": success,
            "failed": failed,
            "success_rate": f"{(success/total*100):.1f}%" if total > 0 else "0%",
            "results": self.test_results
        }
    
    def __enter__(self):
        """上下文管理器入口"""
        self.ensure_ollama()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()
