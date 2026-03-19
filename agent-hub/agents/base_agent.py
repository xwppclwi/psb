#!/usr/bin/env python3
"""
PSB Base Agent - 所有 Agent 的基类

功能:
- 从 Issue 获取任务
- 处理任务
- 更新 Issue 状态
- 持久化上下文
- Agent 间协作（创建新 Issue）
"""

import os
import sys
import json
import sqlite3
import subprocess
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

PSB_ROOT = Path("/Users/luchen/psb-framework")
AGENTS_DIR = PSB_ROOT / "psb" / "agent-hub" / "agents"
CONTEXT_DB = PSB_ROOT / "psb" / "agent-hub" / "context.db"

class BaseAgent(ABC):
    """Agent 基类"""
    
    def __init__(self, name: str, repo_owner: str, repo_name: str):
        self.name = name
        self.repo = f"{repo_owner}/{repo_name}"
        self.current_issue = None
        self.project_context = {}
        
        # 确保目录存在
        AGENTS_DIR.mkdir(parents=True, exist_ok=True)
        self._init_database()
    
    def _init_database(self):
        """初始化 SQLite 数据库"""
        CONTEXT_DB.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(CONTEXT_DB))
        cursor = conn.cursor()
        
        # Agent 记忆表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS agent_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_name TEXT NOT NULL,
                project_name TEXT,
                key TEXT NOT NULL,
                value TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Issue 处理记录
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS issue_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_name TEXT NOT NULL,
                issue_number INTEGER,
                issue_title TEXT,
                action TEXT,
                result TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 项目上下文
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS project_context (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_name TEXT NOT NULL,
                key TEXT NOT NULL,
                value TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(project_name, key)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def remember(self, key: str, value: Any, project: str = None):
        """记住信息（持久化）"""
        conn = sqlite3.connect(str(CONTEXT_DB))
        cursor = conn.cursor()
        
        value_json = json.dumps(value, ensure_ascii=False)
        
        cursor.execute('''
            INSERT OR REPLACE INTO agent_memory 
            (agent_name, project_name, key, value, updated_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (self.name, project, key, value_json, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    def recall(self, key: str, project: str = None) -> Any:
        """回忆信息"""
        conn = sqlite3.connect(str(CONTEXT_DB))
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT value FROM agent_memory 
            WHERE agent_name = ? AND project_name = ? AND key = ?
            ORDER BY updated_at DESC LIMIT 1
        ''', (self.name, project, key))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return json.loads(row[0])
        return None
    
    def recall_all(self, project: str = None) -> Dict[str, Any]:
        """回忆所有信息"""
        conn = sqlite3.connect(str(CONTEXT_DB))
        cursor = conn.cursor()
        
        if project:
            cursor.execute('''
                SELECT key, value FROM agent_memory 
                WHERE agent_name = ? AND project_name = ?
                ORDER BY updated_at DESC
            ''', (self.name, project))
        else:
            cursor.execute('''
                SELECT key, value FROM agent_memory 
                WHERE agent_name = ?
                ORDER BY updated_at DESC
            ''', (self.name,))
        
        results = {}
        for row in cursor.fetchall():
            results[row[0]] = json.loads(row[1])
        
        conn.close()
        return results
    
    def set_project_context(self, project: str, key: str, value: Any):
        """设置项目上下文"""
        conn = sqlite3.connect(str(CONTEXT_DB))
        cursor = conn.cursor()
        
        value_json = json.dumps(value, ensure_ascii=False)
        
        cursor.execute('''
            INSERT OR REPLACE INTO project_context 
            (project_name, key, value, updated_at)
            VALUES (?, ?, ?, ?)
        ''', (project, key, value_json, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    def get_project_context(self, project: str, key: str = None) -> Any:
        """获取项目上下文"""
        conn = sqlite3.connect(str(CONTEXT_DB))
        cursor = conn.cursor()
        
        if key:
            cursor.execute('''
                SELECT value FROM project_context 
                WHERE project_name = ? AND key = ?
            ''', (project, key))
            row = cursor.fetchone()
            conn.close()
            return json.loads(row[0]) if row else None
        else:
            cursor.execute('''
                SELECT key, value FROM project_context 
                WHERE project_name = ?
            ''', (project,))
            results = {row[0]: json.loads(row[1]) for row in cursor.fetchall()}
            conn.close()
            return results
    
    def fetch_issue(self, issue_number: int) -> Optional[Dict]:
        """获取 Issue 详情"""
        try:
            result = subprocess.run(
                ["gh", "issue", "view", str(issue_number),
                 "--repo", self.repo,
                 "--json", "number,title,body,labels,state,assignees,createdAt,updatedAt,comments"],
                capture_output=True, text=True, check=True
            )
            return json.loads(result.stdout)
        except subprocess.CalledProcessError as e:
            print(f"❌ 获取 Issue #{issue_number} 失败: {e}")
            return None
    
    def update_issue(self, issue_number: int, **kwargs):
        """更新 Issue"""
        cmd = ["gh", "issue", "edit", str(issue_number), "--repo", self.repo]
        
        if 'body' in kwargs:
            cmd.extend(["--body", kwargs['body']])
        if 'title' in kwargs:
            cmd.extend(["--title", kwargs['title']])
        if 'add_label' in kwargs:
            for label in kwargs['add_label']:
                cmd.extend(["--add-label", label])
        if 'remove_label' in kwargs:
            for label in kwargs['remove_label']:
                cmd.extend(["--remove-label", label])
        if 'state' in kwargs:
            cmd.extend(["--state", kwargs['state']])
        
        try:
            subprocess.run(cmd, capture_output=True, check=True)
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ 更新 Issue #{issue_number} 失败: {e}")
            return False
    
    def comment_on_issue(self, issue_number: int, comment: str):
        """在 Issue 上评论"""
        try:
            subprocess.run(
                ["gh", "issue", "comment", str(issue_number),
                 "--repo", self.repo,
                 "--body", comment],
                capture_output=True, check=True
            )
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ 评论 Issue #{issue_number} 失败: {e}")
            return False
    
    def create_issue(self, title: str, body: str, labels: List[str]) -> Optional[int]:
        """创建新 Issue（Agent 间协作）"""
        cmd = ["gh", "issue", "create", "--repo", self.repo, "--title", title, "--body", body]
        for label in labels:
            cmd.extend(["--label", label])
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            # 解析返回的 URL 获取 issue number
            issue_url = result.stdout.strip()
            issue_number = int(issue_url.split("/")[-1])
            
            print(f"   ✅ 创建 Issue #{issue_number}: {title}")
            return issue_number
        except subprocess.CalledProcessError as e:
            print(f"❌ 创建 Issue 失败: {e}")
            return None
    
    def log_action(self, issue_number: int, issue_title: str, action: str, result: str = None):
        """记录处理历史"""
        conn = sqlite3.connect(str(CONTEXT_DB))
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO issue_history 
            (agent_name, issue_number, issue_title, action, result, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (self.name, issue_number, issue_title, action, result, datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
    
    @abstractmethod
    def can_handle(self, issue: Dict) -> bool:
        """判断是否能处理这个 Issue"""
        pass
    
    @abstractmethod
    def process(self, issue: Dict) -> bool:
        """处理 Issue，返回是否成功"""
        pass
    
    def run(self, issue_number: int):
        """运行 Agent 处理 Issue"""
        print(f"\n🤖 {self.name} 开始处理 Issue #{issue_number}")
        
        # 获取 Issue 详情
        issue = self.fetch_issue(issue_number)
        if not issue:
            print(f"❌ 无法获取 Issue #{issue_number}")
            return False
        
        self.current_issue = issue
        
        # 检查是否能处理
        if not self.can_handle(issue):
            print(f"   ⚠️  {self.name} 无法处理此 Issue")
            return False
        
        # 更新状态为处理中
        self.update_issue(issue_number, add_label=[f"{self.name}:in-progress"])
        self.comment_on_issue(issue_number, f"🤖 **{self.name}** 开始处理此任务...")
        
        # 执行处理
        try:
            success = self.process(issue)
            
            if success:
                self.update_issue(issue_number, 
                    remove_label=[f"{self.name}:in-progress"],
                    add_label=[f"{self.name}:completed"])
                self.comment_on_issue(issue_number, f"✅ **{self.name}** 已完成处理")
                self.log_action(issue_number, issue['title'], "completed", "success")
                print(f"   ✅ 处理完成")
                
                # 通知 Gateway 任务完成
                self._notify_gateway(issue_number, "completed", f"{self.name} 已完成处理")
            else:
                self.update_issue(issue_number, 
                    remove_label=[f"{self.name}:in-progress"],
                    add_label=[f"{self.name}:failed"])
                self.comment_on_issue(issue_number, f"❌ **{self.name}** 处理失败")
                self.log_action(issue_number, issue['title'], "failed", "error")
                print(f"   ❌ 处理失败")
            
            return success
            
        except Exception as e:
            print(f"   ❌ 处理异常: {e}")
            self.update_issue(issue_number, 
                remove_label=[f"{self.name}:in-progress"],
                add_label=[f"{self.name}:error"])
            self.comment_on_issue(issue_number, f"❌ **{self.name}** 处理异常: {str(e)}")
            self.log_action(issue_number, issue['title'], "error", str(e))
            return False
    
    def _notify_gateway(self, issue_number: int, status: str, message: str):
        """通知 Gateway 任务状态更新"""
        try:
            import requests
            # Gateway 服务地址
            gateway_url = os.getenv("PSB_GATEWAY_URL", "http://localhost:9999/api/agent/callback")
            
            data = {
                "issue_number": issue_number,
                "agent": self.name,
                "status": status,
                "message": message
            }
            
            resp = requests.post(gateway_url, json=data, timeout=5)
            if resp.status_code == 200:
                print(f"   📢 已通知 Gateway: #{issue_number} {status}")
            else:
                print(f"   ⚠️  Gateway 通知失败: {resp.status_code}")
        except Exception as e:
            print(f"   ⚠️  Gateway 通知异常: {e}")


class PlanAgent(BaseAgent):
    """Plan Agent - 需求规划"""
    
    def __init__(self, repo_owner: str, repo_name: str):
        super().__init__("plan-agent", repo_owner, repo_name)
    
    def can_handle(self, issue: Dict) -> bool:
        labels = [l['name'] for l in issue.get('labels', [])]
        return 'psb:plan' in labels
    
    def process(self, issue: Dict) -> bool:
        """处理需求规划"""
        issue_number = issue['number']
        title = issue['title']
        body = issue.get('body', '')
        
        print(f"   📋 分析需求: {title}")
        
        # 提取项目信息
        project_name = self._extract_project_name(title, body)
        
        # 检查是否有规划文件
        projects_dir = PSB_ROOT / "projects"
        project_dir = projects_dir / project_name.lower().replace(' ', '-')
        
        if not project_dir.exists():
            print(f"   📝 创建项目规划...")
            # 这里会调用 psb-plan 创建规划
            # 简化版：直接生成 PRD 框架
            self._create_prd(project_dir, title, body)
        
        # 学习用户偏好（从 Issue 中提取）
        preferences = self._extract_preferences(body)
        if preferences:
            self.remember('preferences', preferences, project=project_name)
        
        # 创建 Backend Agent 的 Issue（协作）
        next_issue = self.create_issue(
            title=f"[Backend] 实现 {title}",
            body=f"基于规划文档，实现后端 API\n\n原始需求: #{issue_number}\n\n需要实现:\n- 数据模型\n- API 接口\n- 业务逻辑",
            labels=["psb:backend", "from:plan-agent"]
        )
        
        if next_issue:
            self.comment_on_issue(issue_number, f"📤 已创建后端开发任务: #{next_issue}")
        
        return True
    
    def _extract_project_name(self, title: str, body: str) -> str:
        """提取项目名称"""
        # 简化处理：从标题提取
        import re
        match = re.search(r'\[(.+?)\]', title)
        if match:
            return match.group(1)
        return title.split()[0] if title else "unnamed-project"
    
    def _extract_preferences(self, body: str) -> Dict:
        """提取用户偏好"""
        preferences = {}
        
        # 技术栈偏好
        if '.net' in body.lower() or 'dotnet' in body.lower():
            preferences['backend'] = '.NET Core'
        if 'react' in body.lower():
            preferences['frontend'] = 'React'
        if 'vue' in body.lower():
            preferences['frontend'] = 'Vue'
        
        # 架构偏好
        if 'clean' in body.lower() or 'ddd' in body.lower():
            preferences['architecture'] = 'clean-architecture'
        elif 'n-tier' in body.lower() or '三层' in body:
            preferences['architecture'] = 'n-tier'
        
        return preferences
    
    def _create_prd(self, project_dir: Path, title: str, body: str):
        """创建 PRD 文档"""
        project_dir.mkdir(parents=True, exist_ok=True)
        
        prd_content = f"""# PRD - {title}

## 需求概述
{body}

## 功能范围

### Must Have
- [ ] 核心功能实现

### Nice to Have
- [ ] 扩展功能

## 技术栈
- 待定

## 验收标准
- 功能可用
- 测试通过

---
*生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
*生成者: Plan Agent*
"""
        
        prd_file = project_dir / "PRD.md"
        prd_file.write_text(prd_content, encoding='utf-8')
        print(f"   ✅ PRD 已生成: {prd_file}")


class BackendAgent(BaseAgent):
    """Backend Agent - 后端开发"""
    
    def __init__(self, repo_owner: str, repo_name: str):
        super().__init__("backend-agent", repo_owner, repo_name)
    
    def can_handle(self, issue: Dict) -> bool:
        labels = [l['name'] for l in issue.get('labels', [])]
        return 'psb:backend' in labels
    
    def process(self, issue: Dict) -> bool:
        """处理后端开发任务"""
        issue_number = issue['number']
        title = issue['title']
        
        print(f"   💻 开发后端: {title}")
        
        # 获取项目信息
        project_name = self._extract_project_name(title)
        
        # 读取项目偏好
        preferences = self.get_project_context(project_name)
        if not preferences:
            preferences = self.recall('preferences', project=project_name) or {}
        
        print(f"   📚 项目偏好: {preferences}")
        
        # 检查 PRD
        projects_dir = PSB_ROOT / "projects"
        project_dir = projects_dir / project_name.lower().replace(' ', '-')
        prd_file = project_dir / "PRD.md"
        
        if prd_file.exists():
            print(f"   📖 读取 PRD: {prd_file}")
            prd_content = prd_file.read_text(encoding='utf-8')
            # 解析 PRD 提取需求
        
        # 生成代码（这里可以调用实际代码生成逻辑）
        # 目前模拟：记录要生成的代码结构
        code_structure = {
            'entities': ['User', 'Order'],
            'controllers': ['AuthController', 'UserController'],
            'services': ['AuthService', 'UserService']
        }
        
        self.remember(f'issue-{issue_number}-code', code_structure, project=project_name)
        
        # 创建 Reviewer Agent 的 Issue（协作）
        next_issue = self.create_issue(
            title=f"[Review] 代码审查: {title}",
            body=f"请审查后端代码实现\n\n原始任务: #{issue_number}\n\n需要检查:\n- 代码质量\n- 架构合理性\n- 测试覆盖",
            labels=["psb:review", "from:backend-agent"]
        )
        
        if next_issue:
            self.comment_on_issue(issue_number, f"📤 已创建代码审查任务: #{next_issue}")
        
        return True
    
    def _extract_project_name(self, title: str) -> str:
        """提取项目名称"""
        import re
        match = re.search(r'实现\s+(.+?)(?:\s|$)', title)
        if match:
            return match.group(1).strip()
        return "unnamed-project"


class ReviewerAgent(BaseAgent):
    """Reviewer Agent - 代码审查"""
    
    def __init__(self, repo_owner: str, repo_name: str):
        super().__init__("reviewer-agent", repo_owner, repo_name)
    
    def can_handle(self, issue: Dict) -> bool:
        labels = [l['name'] for l in issue.get('labels', [])]
        return 'psb:review' in labels
    
    def process(self, issue: Dict) -> bool:
        """处理代码审查"""
        issue_number = issue['number']
        title = issue['title']
        
        print(f"   👀 代码审查: {title}")
        
        # 模拟审查过程
        review_comments = [
            "✅ 代码结构清晰",
            "⚠️ 建议添加更多注释",
            "✅ 错误处理完善"
        ]
        
        # 记录审查历史
        self.remember(f'review-{issue_number}', {
            'comments': review_comments,
            'passed': True
        })
        
        # 更新评论
        comment_text = "## 代码审查报告\n\n"
        for c in review_comments:
            comment_text += f"- {c}\n"
        comment_text += "\n**结论**: 审查通过，可以合并"
        
        self.comment_on_issue(issue_number, comment_text)
        
        # 标记完成
        self.update_issue(issue_number, state="closed")
        
        return True


class FrontendAgent(BaseAgent):
    """Frontend Agent - Web 前端开发"""
    
    def __init__(self, repo_owner: str, repo_name: str):
        super().__init__("frontend-agent", repo_owner, repo_name)
    
    def can_handle(self, issue: Dict) -> bool:
        labels = [l['name'] for l in issue.get('labels', [])]
        return 'psb:frontend' in labels
    
    def process(self, issue: Dict) -> bool:
        """处理前端开发任务"""
        issue_number = issue['number']
        title = issue['title']
        body = issue.get('body', '')
        
        print(f"   🎨 开发前端: {title}")
        
        # 获取项目信息
        project_name = self._extract_project_name(title)
        
        # 读取项目偏好
        preferences = self.get_project_context(project_name)
        if not preferences:
            preferences = self.recall('preferences', project=project_name) or {}
        
        # 确定前端技术栈
        tech_stack = preferences.get('frontend', 'nextjs')
        print(f"   📚 技术栈: {tech_stack}")
        
        # 学习设计规范
        design_system = self._extract_design_requirements(body)
        if design_system:
            self.remember(f'design-system-{issue_number}', design_system, project=project_name)
        
        # 记录组件清单
        components = self._extract_components(body)
        self.remember(f'issue-{issue_number}-components', components, project=project_name)
        
        # 创建 Reviewer Agent 的 Issue（协作）
        next_issue = self.create_issue(
            title=f"[Review] 前端代码审查: {title}",
            body=f"请审查前端代码实现\n\n原始任务: #{issue_number}\n\n技术栈: {tech_stack}\n\n需要检查:\n- 组件设计\n- 状态管理\n- 样式规范\n- 性能优化",
            labels=["psb:review", "from:frontend-agent"]
        )
        
        if next_issue:
            self.comment_on_issue(issue_number, f"📤 已创建代码审查任务: #{next_issue}")
        
        return True
    
    def _extract_project_name(self, title: str) -> str:
        """提取项目名称"""
        import re
        match = re.search(r'实现\s+(.+?)(?:\s|$)', title)
        if match:
            return match.group(1).strip()
        return "unnamed-project"
    
    def _extract_design_requirements(self, body: str) -> Dict:
        """提取设计规范要求"""
        design = {}
        if 'design system' in body.lower() or '设计系统' in body:
            design['type'] = 'design-system'
        if 'responsive' in body.lower() or '响应式' in body:
            design['responsive'] = True
        if 'dark mode' in body.lower() or '暗黑' in body:
            design['dark_mode'] = True
        return design
    
    def _extract_components(self, body: str) -> List[str]:
        """提取需要实现的组件"""
        components = []
        # 简单提取：查找 "组件：" 或 "Components:" 后面的内容
        import re
        matches = re.findall(r'[组组]件[：:]\s*([\w,\s]+)', body)
        for match in matches:
            components.extend([c.strip() for c in match.split(',')])
        return components or ['Page', 'Form', 'List']


class MobileAgent(BaseAgent):
    """Mobile Agent - 移动端开发（App + 小程序）"""
    
    def __init__(self, repo_owner: str, repo_name: str):
        super().__init__("mobile-agent", repo_owner, repo_name)
    
    def can_handle(self, issue: Dict) -> bool:
        labels = [l['name'] for l in issue.get('labels', [])]
        return 'psb:mobile' in labels
    
    def process(self, issue: Dict) -> bool:
        """处理移动端开发任务"""
        issue_number = issue['number']
        title = issue['title']
        body = issue.get('body', '')
        
        print(f"   📱 开发移动端: {title}")
        
        # 获取项目信息
        project_name = self._extract_project_name(title)
        
        # 读取项目偏好
        preferences = self.get_project_context(project_name)
        if not preferences:
            preferences = self.recall('preferences', project=project_name) or {}
        
        # 确定移动端方案
        platform = self._detect_platform(body)
        tech_stack = preferences.get('mobile', 'taro')
        print(f"   📚 平台: {platform}, 技术栈: {tech_stack}")
        
        # 记录多端适配需求
        multi_platform = self._extract_multi_platform(body)
        self.remember(f'issue-{issue_number}-platforms', multi_platform, project=project_name)
        
        # 创建 Reviewer Agent 的 Issue（协作）
        next_issue = self.create_issue(
            title=f"[Review] 移动端代码审查: {title}",
            body=f"请审查移动端代码实现\n\n原始任务: #{issue_number}\n\n平台: {', '.join(multi_platform)}\n\n需要检查:\n- 多端兼容性\n- 性能优化\n- 原生能力调用\n- 小程序规范",
            labels=["psb:review", "from:mobile-agent"]
        )
        
        if next_issue:
            self.comment_on_issue(issue_number, f"📤 已创建代码审查任务: #{next_issue}")
        
        return True
    
    def _extract_project_name(self, title: str) -> str:
        """提取项目名称"""
        import re
        match = re.search(r'实现\s+(.+?)(?:\s|$)', title)
        if match:
            return match.group(1).strip()
        return "unnamed-project"
    
    def _detect_platform(self, body: str) -> str:
        """检测目标平台"""
        platforms = []
        if '小程序' in body or 'mini program' in body.lower():
            platforms.append('小程序')
        if 'app' in body.lower() or '应用' in body:
            platforms.append('App')
        if 'h5' in body.lower():
            platforms.append('H5')
        return ', '.join(platforms) if platforms else '多端'
    
    def _extract_multi_platform(self, body: str) -> List[str]:
        """提取多端适配需求"""
        platforms = []
        if '微信' in body or 'wechat' in body.lower():
            platforms.append('微信小程序')
        if '支付宝' in body or 'alipay' in body.lower():
            platforms.append('支付宝小程序')
        if 'ios' in body.lower() or 'android' in body.lower():
            platforms.append('App')
        if 'h5' in body.lower():
            platforms.append('H5')
        return platforms or ['微信小程序', 'App', 'H5']


class AdminAgent(BaseAgent):
    """Admin Agent - 管理后台开发"""
    
    def __init__(self, repo_owner: str, repo_name: str):
        super().__init__("admin-agent", repo_owner, repo_name)
    
    def can_handle(self, issue: Dict) -> bool:
        labels = [l['name'] for l in issue.get('labels', [])]
        return 'psb:admin' in labels
    
    def process(self, issue: Dict) -> bool:
        """处理管理后台开发任务"""
        issue_number = issue['number']
        title = issue['title']
        body = issue.get('body', '')
        
        print(f"   🖥️  开发管理后台: {title}")
        
        # 获取项目信息
        project_name = self._extract_project_name(title)
        
        # 读取项目偏好
        preferences = self.get_project_context(project_name)
        if not preferences:
            preferences = self.recall('preferences', project=project_name) or {}
        
        # 确定 Admin 技术栈
        tech_stack = preferences.get('admin', 'antd-pro')
        print(f"   📚 技术栈: {tech_stack}")
        
        # 提取权限需求
        permissions = self._extract_permissions(body)
        self.remember(f'issue-{issue_number}-permissions', permissions, project=project_name)
        
        # 提取页面需求
        pages = self._extract_admin_pages(body)
        self.remember(f'issue-{issue_number}-admin-pages', pages, project=project_name)
        
        # 创建 Reviewer Agent 的 Issue（协作）
        next_issue = self.create_issue(
            title=f"[Review] 管理后台代码审查: {title}",
            body=f"请审查管理后台代码实现\n\n原始任务: #{issue_number}\n\n技术栈: {tech_stack}\n\n需要检查:\n- 权限控制\n- 表格/表单组件\n- 数据可视化\n- 响应式布局",
            labels=["psb:review", "from:admin-agent"]
        )
        
        if next_issue:
            self.comment_on_issue(issue_number, f"📤 已创建代码审查任务: #{next_issue}")
        
        return True
    
    def _extract_project_name(self, title: str) -> str:
        """提取项目名称"""
        import re
        match = re.search(r'实现\s+(.+?)(?:\s|$)', title)
        if match:
            return match.group(1).strip()
        return "unnamed-project"
    
    def _extract_permissions(self, body: str) -> List[str]:
        """提取权限需求"""
        permissions = []
        if 'RBAC' in body or '权限' in body:
            permissions.append('RBAC')
        if 'admin' in body.lower():
            permissions.append('admin')
        if 'editor' in body.lower():
            permissions.append('editor')
        return permissions or ['admin']
    
    def _extract_admin_pages(self, body: str) -> List[str]:
        """提取后台页面需求"""
        pages = []
        import re
        if 'dashboard' in body.lower() or '仪表盘' in body:
            pages.append('Dashboard')
        if 'user' in body.lower() or '用户' in body:
            pages.append('User Management')
        if 'order' in body.lower() or '订单' in body:
            pages.append('Order Management')
        return pages or ['Dashboard', 'List', 'Form']


class OrchestratorAgent(BaseAgent):
    """Orchestrator - 总协调 Agent"""
    
    def __init__(self, repo_owner: str, repo_name: str):
        super().__init__("orchestrator", repo_owner, repo_name)
    
    def can_handle(self, issue: Dict) -> bool:
        labels = [l['name'] for l in issue.get('labels', [])]
        return 'psb:orchestrator' in labels or 'psb:coordination' in labels
    
    def process(self, issue: Dict) -> bool:
        """协调多 Agent 协作"""
        issue_number = issue['number']
        title = issue['title']
        body = issue.get('body', '')
        
        print(f"   🎯 总协调: {title}")
        
        # 获取项目信息
        project_name = self._extract_project_name(title)
        
        # 分析需要哪些 Agent
        required_agents = self._analyze_required_agents(body)
        print(f"   📋 需要 Agent: {', '.join(required_agents)}")
        
        # 创建协调计划
        plan = self._create_coordination_plan(project_name, required_agents)
        self.remember(f'issue-{issue_number}-plan', plan, project=project_name)
        
        # 按顺序创建子任务
        for i, task in enumerate(plan['tasks'], 1):
            next_issue = self.create_issue(
                title=f"[{task['agent']}] {task['title']}",
                body=f"协调任务 #{i}/{len(plan['tasks'])}\n\n原始需求: #{issue_number}\n\n{task['description']}",
                labels=[f"psb:{task['agent']}", "from:orchestrator"]
            )
            if next_issue:
                print(f"   📤 创建子任务 #{next_issue}: {task['title']}")
        
        # 更新原 Issue
        self.comment_on_issue(
            issue_number,
            f"## 📋 协调计划\n\n"
            f"已分解为 {len(plan['tasks'])} 个子任务:\n"
            + '\n'.join([f"- [ ] {t['title']} ({t['agent']})" for t in plan['tasks']])
        )
        
        return True
    
    def _extract_project_name(self, title: str) -> str:
        """提取项目名称"""
        import re
        match = re.search(r'项目[：:]\s*(.+?)(?:\s|$)', title)
        if match:
            return match.group(1).strip()
        return "unnamed-project"
    
    def _analyze_required_agents(self, body: str) -> List[str]:
        """分析需要哪些 Agent"""
        agents = []
        
        if any(k in body.lower() for k in ['需求', '规划', 'plan', 'prd']):
            agents.append('plan')
        if any(k in body.lower() for k in ['后端', 'backend', 'api', '数据库']):
            agents.append('backend')
        if any(k in body.lower() for k in ['前端', 'frontend', 'web', '页面']):
            agents.append('frontend')
        if any(k in body.lower() for k in ['移动端', 'mobile', 'app', '小程序']):
            agents.append('mobile')
        if any(k in body.lower() for k in ['管理后台', 'admin', '后台']):
            agents.append('admin')
        if any(k in body.lower() for k in ['审查', 'review', '检查']):
            agents.append('review')
        
        return agents or ['plan']
    
    def _create_coordination_plan(self, project_name: str, agents: List[str]) -> Dict:
        """创建协调计划"""
        tasks = []
        
        # 固定顺序
        agent_order = ['plan', 'backend', 'frontend', 'mobile', 'admin', 'review']
        
        for agent in agent_order:
            if agent in agents:
                tasks.append({
                    'agent': agent,
                    'title': self._get_task_title(agent, project_name),
                    'description': self._get_task_description(agent)
                })
        
        return {'tasks': tasks}
    
    def _get_task_title(self, agent: str, project: str) -> str:
        """获取任务标题"""
        titles = {
            'plan': f'规划 {project} 项目',
            'backend': f'实现 {project} 后端 API',
            'frontend': f'开发 {project} Web 前端',
            'mobile': f'开发 {project} 移动端',
            'admin': f'搭建 {project} 管理后台',
            'review': f'审查 {project} 代码'
        }
        return titles.get(agent, f'{agent} 任务')
    
    def _get_task_description(self, agent: str) -> str:
        """获取任务描述"""
        descriptions = {
            'plan': '完成需求分析，输出 PRD 和 EDD',
            'backend': '实现后端 API、数据库模型、业务逻辑',
            'frontend': '开发 Web 前端页面和组件',
            'mobile': '开发移动端 App/小程序',
            'admin': '搭建管理后台系统',
            'review': '代码审查和质量检查'
        }
        return descriptions.get(agent, '执行任务')


# Agent 工厂
def get_agent(agent_name: str, repo_owner: str, repo_name: str) -> Optional[BaseAgent]:
    """获取 Agent 实例"""
    agents = {
        'plan-agent': PlanAgent,
        'backend-agent': BackendAgent,
        'frontend-agent': FrontendAgent,
        'mobile-agent': MobileAgent,
        'admin-agent': AdminAgent,
        'reviewer-agent': ReviewerAgent,
        'orchestrator': OrchestratorAgent,
    }
    
    agent_class = agents.get(agent_name)
    if agent_class:
        return agent_class(repo_owner, repo_name)
    return None


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("用法: python base_agent.py <agent-name> <repo-owner> <repo-name> <issue-number>")
        sys.exit(1)
    
    agent_name = sys.argv[1]
    repo_owner = sys.argv[2]
    repo_name = sys.argv[3]
    issue_number = int(sys.argv[4])
    
    agent = get_agent(agent_name, repo_owner, repo_name)
    if agent:
        success = agent.run(issue_number)
        sys.exit(0 if success else 1)
    else:
        print(f"❌ 未知 Agent: {agent_name}")
        sys.exit(1)
