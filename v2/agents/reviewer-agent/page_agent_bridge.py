#!/usr/bin/env python3
"""
代码判官 - Page Agent 测试桥接模块
将浏览器自动化测试集成到代码审查流程
"""

import os
import sys
import json
import time
import subprocess
from pathlib import Path
from typing import List, Dict, Optional

# 添加V2测试模块路径
sys.path.insert(0, '/Users/luchen/psb-framework/psb/v2/agents/reviewer-agent')

try:
    from page_agent_runner import PageAgentRunner
except ImportError:
    print("⚠️  Page Agent 未安装，跳过浏览器测试")
    PageAgentRunner = None


class PageAgentBridge:
    """
    Page Agent 测试桥接器
    代码判官通过此类调用浏览器自动化测试
    """

    def __init__(self, project_dir: str, prd_content: str = ""):
        self.project_dir = Path(project_dir)
        self.prd_content = prd_content
        self.test_results = []
        self.screenshots_dir = self.project_dir / "test_screenshots"

    def detect_frontend_url(self) -> Optional[str]:
        """检测前端项目启动 URL"""
        # 检查 package.json 中的 scripts
        package_json = self.project_dir / "package.json"
        if package_json.exists():
            import json
            with open(package_json) as f:
                pkg = json.load(f)
                scripts = pkg.get("scripts", {})
                # 常见开发服务器端口
                if "dev" in scripts or "start" in scripts:
                    return "http://localhost:3000"  # Next.js/Vite 默认

        # 检查其他框架
        if (self.project_dir / "vue.config.js").exists():
            return "http://localhost:8080"
        if (self.project_dir / "angular.json").exists():
            return "http://localhost:4200"

        return None

    def generate_test_cases_from_prd(self) -> List[str]:
        """从 PRD 生成测试用例"""
        # 默认测试用例
        default_cases = [
            "检查页面标题是否正确",
            "验证导航菜单可以点击",
            "测试表单输入功能",
            "检查响应式布局"
        ]

        # 如果 PRD 中有页面描述，解析生成更具体的测试
        if self.prd_content:
            # 提取 PRD 中的页面功能点
            # 简化版：根据关键词生成
            if "登录" in self.prd_content:
                default_cases.insert(0, "测试登录功能：输入用户名和密码，点击登录")
            if "表单" in self.prd_content:
                default_cases.insert(0, "测试表单验证：提交空表单查看错误提示")
            if "列表" in self.prd_content:
                default_cases.insert(0, "测试列表分页功能")

        return default_cases

    def run_browser_tests(
        self,
        url: Optional[str] = None,
        test_cases: Optional[List[str]] = None,
        headless: bool = False
    ) -> Dict:
        """
        运行浏览器自动化测试

        Args:
            url: 测试页面 URL，自动检测或手动指定
            test_cases: 测试用例列表，自动生成或手动指定
            headless: 是否无头模式

        Returns:
            测试结果报告
        """
        if PageAgentRunner is None:
            return {
                "status": "skipped",
                "reason": "Page Agent not installed",
                "message": "请安装依赖: pip3 install playwright && playwright install chromium"
            }

        # 自动检测 URL
        if url is None:
            url = self.detect_frontend_url()
            if url is None:
                return {
                    "status": "error",
                    "reason": "无法检测前端项目 URL",
                    "message": "请手动指定测试 URL"
                }

        # 自动生成测试用例
        if test_cases is None:
            test_cases = self.generate_test_cases_from_prd()

        print("\n" + "="*60)
        print("🌐 Page Agent 浏览器测试")
        print("="*60)
        print(f"📄 测试 URL: {url}")
        print(f"🧪 测试用例数: {len(test_cases)}")
        print("="*60 + "\n")

        # 创建截图目录
        self.screenshots_dir.mkdir(exist_ok=True)

        results = []

        try:
            with PageAgentRunner(headless=headless) as runner:
                # 启动浏览器并打开页面
                runner.start_browser(url)

                # 等待页面加载
                time.sleep(3)

                # 执行测试序列
                for i, test_case in enumerate(test_cases, 1):
                    print(f"\n📋 测试 {i}/{len(test_cases)}: {test_case}")

                    try:
                        # 截图（测试前）
                        screenshot_before = self.screenshots_dir / f"test_{i}_before.png"
                        runner.take_screenshot(str(screenshot_before))

                        # 执行指令
                        result = runner.execute_command(test_case, wait_time=5)

                        # 截图（测试后）
                        screenshot_after = self.screenshots_dir / f"test_{i}_after.png"
                        runner.take_screenshot(str(screenshot_after))

                        results.append({
                            "test_case": test_case,
                            "status": result["status"],
                            "duration": result.get("duration", 0),
                            "screenshots": {
                                "before": str(screenshot_before),
                                "after": str(screenshot_after)
                            }
                        })

                    except Exception as e:
                        results.append({
                            "test_case": test_case,
                            "status": "error",
                            "error": str(e)
                        })

                # 最终截图
                final_screenshot = self.screenshots_dir / "final_state.png"
                runner.take_screenshot(str(final_screenshot))

        except Exception as e:
            return {
                "status": "error",
                "reason": "浏览器测试执行失败",
                "error": str(e)
            }

        # 生成汇总
        success_count = sum(1 for r in results if r["status"] == "success")
        failed_count = len(results) - success_count

        report = {
            "status": "completed",
            "url": url,
            "total_tests": len(test_cases),
            "success": success_count,
            "failed": failed_count,
            "success_rate": f"{(success_count/len(test_cases)*100):.1f}%" if test_cases else "0%",
            "screenshots_dir": str(self.screenshots_dir),
            "results": results
        }

        # 保存报告
        report_file = self.project_dir / "page_agent_report.json"
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

        return report

    def generate_markdown_report(self, report: Dict) -> str:
        """生成 Markdown 格式的测试报告"""
        md = """# Page Agent 浏览器测试报告

## 测试概览

| 指标 | 数值 |
|------|------|
| 测试 URL | {url} |
| 总测试数 | {total} |
| 通过 | {success} |
| 失败 | {failed} |
| 成功率 | {rate} |

## 详细结果

""".format(
            url=report.get("url", "N/A"),
            total=report.get("total_tests", 0),
            success=report.get("success", 0),
            failed=report.get("failed", 0),
            rate=report.get("success_rate", "0%")
        )

        for i, result in enumerate(report.get("results", []), 1):
            status_emoji = "✅" if result["status"] == "success" else "❌"
            md += f"### {status_emoji} 测试 {i}: {result['test_case']}\n\n"
            md += f"- 状态: {result['status']}\n"
            md += f"- 耗时: {result.get('duration', 0):.1f}s\n"

            if "screenshots" in result:
                md += f"- 截图: [测试前]({result['screenshots']['before']}) | [测试后]({result['screenshots']['after']})\n"

            if "error" in result:
                md += f"- 错误: `{result['error']}`\n"

            md += "\n"

        md += f"\n## 截图目录\n\n所有截图保存在: `{report.get('screenshots_dir', 'N/A')}`\n"

        return md


# 便捷函数
def run_page_agent_tests(
    project_dir: str,
    prd_content: str = "",
    url: Optional[str] = None,
    headless: bool = False
) -> Dict:
    """
    便捷函数：快速运行 Page Agent 测试

    用法:
        from page_agent_bridge import run_page_agent_tests

        results = run_page_agent_tests(
            project_dir="/path/to/frontend",
            prd_content="PRD文档内容",
            url="http://localhost:3000"  # 可选，自动检测
        )
    """
    bridge = PageAgentBridge(project_dir, prd_content)
    return bridge.run_browser_tests(url=url, headless=headless)


if __name__ == "__main__":
    # 测试用法
    if len(sys.argv) < 2:
        print("用法: python3 page_agent_bridge.py <项目目录> [测试URL]")
        sys.exit(1)

    project = sys.argv[1]
    test_url = sys.argv[2] if len(sys.argv) > 2 else None

    results = run_page_agent_tests(project, url=test_url, headless=False)
    print("\n" + "="*60)
    print(json.dumps(results, indent=2, ensure_ascii=False))
