#!/usr/bin/env python3
"""
Code Scanner - 代码项目扫描工具
用于分析现有代码项目，识别技术栈、功能模块和待办事项

支持:
- 本地文件夹路径
- Git 仓库地址 (自动克隆)
"""

import os
import re
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from collections import defaultdict
from typing import List, Dict, Any, Optional, Union
from urllib.parse import urlparse


class CodeScanner:
    """代码扫描器 - 分析项目结构和功能
    
    使用示例:
        # 本地路径
        scanner = CodeScanner("/path/to/project")
        report = scanner.scan()
        
        # Git 仓库
        scanner = CodeScanner.from_git("https://github.com/user/repo.git")
        report = scanner.scan()
    """
    
    # 项目类型定义 - 标准功能模块清单
    PROJECT_TYPES = {
        'ecommerce': {
            'name': '电商系统',
            'keywords': ['product', 'order', 'cart', 'payment', 'inventory', 'shop', 'store', '商品', '订单', '购物车', '支付'],
            'required_modules': [
                'user_auth', 'product_catalog', 'shopping_cart', 'order_management', 
                'payment_gateway', 'inventory_management', 'user_profile', 'admin_dashboard'
            ],
            'optional_modules': [
                'review_rating', 'coupon_discount', 'shipping_tracking', 'wishlist', 
                'recommendation', 'search_filter', 'notification', 'analytics'
            ]
        },
        'cms_blog': {
            'name': '内容管理系统/博客',
            'keywords': ['post', 'article', 'blog', 'content', 'category', 'tag', 'publish', '文章', '博客', '分类'],
            'required_modules': [
                'user_auth', 'content_management', 'category_tag', 'comment_system', 
                'media_upload', 'editor', 'publish_workflow'
            ],
            'optional_modules': [
                'seo_optimization', 'subscription', 'social_share', 'analytics', 
                'draft_autosave', 'version_control', 'theme_customization'
            ]
        },
        'social_network': {
            'name': '社交应用',
            'keywords': ['friend', 'follow', 'feed', 'post', 'like', 'comment', 'message', 'chat', '社交', '好友', '关注'],
            'required_modules': [
                'user_auth', 'user_profile', 'friend_follow', 'feed_timeline', 
                'post_creation', 'like_comment', 'messaging', 'notification'
            ],
            'optional_modules': [
                'group_community', 'live_streaming', 'story_feature', 'voice_call', 
                'video_call', 'content_moderation', 'search_discover'
            ]
        },
        'management_system': {
            'name': '管理系统',
            'keywords': ['admin', 'dashboard', 'report', 'manage', 'crud', '管理', '后台', '报表', '统计'],
            'required_modules': [
                'user_auth', 'role_permission', 'dashboard', 'data_crud', 
                'report_export', 'audit_log', 'system_config'
            ],
            'optional_modules': [
                'workflow_approval', 'data_import_export', 'api_integration', 
                'notification_center', 'backup_restore', 'multi_tenant'
            ]
        },
        'saas_platform': {
            'name': 'SaaS平台',
            'keywords': ['tenant', 'subscription', 'plan', 'billing', 'workspace', 'team', '租户', '订阅', '团队'],
            'required_modules': [
                'user_auth', 'tenant_isolation', 'subscription_plan', 'billing_payment', 
                'team_collaboration', 'api_management', 'webhook'
            ],
            'optional_modules': [
                'usage_analytics', 'custom_branding', 'integration_marketplace', 
                'data_migration', 'advanced_security', 'sla_monitoring'
            ]
        }
    }
    
    # 功能模块识别模式
    MODULE_PATTERNS = {
        # 用户认证
        'user_auth': {
            'patterns': [
                r'(?:login|signin|sign_in|authenticate|auth)',
                r'(?:register|signup|sign_up|create_user)',
                r'(?:logout|signout|sign_out)',
                r'(?:password|reset_password|forgot_password)',
                r'jwt|token|session|oauth|sso',
                r'登录|注册|认证|授权|密码'
            ],
            'file_patterns': ['auth', 'login', 'user', 'session', 'token', 'jwt', 'oauth'],
            'description': '用户认证系统（登录、注册、密码管理）'
        },
        # 用户管理
        'user_profile': {
            'patterns': [
                r'(?:profile|account|user_info|personal)',
                r'(?:avatar|upload_avatar|headshot)',
                r'(?:settings|preferences|config)',
                r'用户资料|个人信息|头像|设置'
            ],
            'file_patterns': ['profile', 'account', 'user', 'settings', 'avatar'],
            'description': '用户资料管理（个人信息、头像、设置）'
        },
        # 商品/内容目录
        'product_catalog': {
            'patterns': [
                r'(?:product|item|goods|merchandise)',
                r'(?:catalog|category|classification)',
                r'(?:list|grid|display|showcase)',
                r'商品|产品|分类|目录|列表'
            ],
            'file_patterns': ['product', 'item', 'catalog', 'category', 'goods', 'merchandise'],
            'description': '商品目录（商品展示、分类、列表）'
        },
        # 购物车
        'shopping_cart': {
            'patterns': [
                r'(?:cart|basket|shopping_cart)',
                r'(?:add_to_cart|remove_from_cart|update_cart)',
                r'(?:cart_item|cart_total)',
                r'购物车|加入购物车'
            ],
            'file_patterns': ['cart', 'basket', 'shopping'],
            'description': '购物车系统'
        },
        # 订单管理
        'order_management': {
            'patterns': [
                r'(?:order|purchase|transaction)',
                r'(?:place_order|create_order|submit_order)',
                r'(?:order_status|order_history|order_detail)',
                r'订单|下单|购买|交易'
            ],
            'file_patterns': ['order', 'purchase', 'transaction'],
            'description': '订单管理（下单、订单状态、历史）'
        },
        # 支付网关
        'payment_gateway': {
            'patterns': [
                r'(?:payment|pay|checkout|billing)',
                r'(?:stripe|paypal|alipay|wechat_pay|unionpay)',
                r'(?:invoice|receipt|billing)',
                r'支付|付款|结账|发票'
            ],
            'file_patterns': ['payment', 'pay', 'checkout', 'billing', 'stripe', 'alipay'],
            'description': '支付网关（在线支付、发票）'
        },
        # 库存管理
        'inventory_management': {
            'patterns': [
                r'(?:inventory|stock|warehouse|storage)',
                r'(?:stock_quantity|in_stock|out_of_stock)',
                r'(?:sku|specification|variant)',
                r'库存|仓储|SKU|规格'
            ],
            'file_patterns': ['inventory', 'stock', 'warehouse', 'sku'],
            'description': '库存管理（库存数量、SKU、仓储）'
        },
        # 内容管理
        'content_management': {
            'patterns': [
                r'(?:content|post|article|blog|page)',
                r'(?:create_content|edit_content|publish|draft)',
                r'(?:title|body|content_body|excerpt)',
                r'内容|文章|发布|草稿'
            ],
            'file_patterns': ['content', 'post', 'article', 'blog', 'page', 'editor'],
            'description': '内容管理（文章发布、编辑、草稿）'
        },
        # 评论系统
        'comment_system': {
            'patterns': [
                r'(?:comment|review|feedback|reply)',
                r'(?:add_comment|post_review|leave_feedback)',
                r'(?:rating|star|score|like)',
                r'评论|评价|回复|点赞'
            ],
            'file_patterns': ['comment', 'review', 'feedback', 'reply', 'rating'],
            'description': '评论系统（评论、评分、回复）'
        },
        # 消息通知
        'notification': {
            'patterns': [
                r'(?:notification|notice|alert|message)',
                r'(?:push_notification|email_notification|sms)',
                r'(?:inbox|notification_center|message_list)',
                r'通知|消息|推送|提醒'
            ],
            'file_patterns': ['notification', 'notice', 'message', 'push', 'alert', 'inbox'],
            'description': '消息通知（推送、站内信、邮件）'
        },
        # 搜索功能
        'search_filter': {
            'patterns': [
                r'(?:search|query|find|lookup)',
                r'(?:filter|sort|order_by|pagination)',
                r'(?:elasticsearch|solr|full_text_search)',
                r'搜索|筛选|排序|分页'
            ],
            'file_patterns': ['search', 'filter', 'query', 'elasticsearch', 'solr'],
            'description': '搜索和筛选（全文搜索、过滤、排序）'
        },
        # 后台管理
        'admin_dashboard': {
            'patterns': [
                r'(?:admin|dashboard|console|backend|management)',
                r'(?:admin_panel|control_panel|system_management)',
                r'(?:crud|data_management|content_management)',
                r'后台|管理|控制台|仪表盘'
            ],
            'file_patterns': ['admin', 'dashboard', 'backend', 'management', 'console'],
            'description': '后台管理系统（仪表盘、CRUD、数据管理）'
        },
        # 权限管理
        'role_permission': {
            'patterns': [
                r'(?:role|permission|authority|access_control)',
                r'(?:rbac|acl|policy|grant|revoke)',
                r'(?:admin_role|user_role|permission_check)',
                r'角色|权限|访问控制|授权'
            ],
            'file_patterns': ['role', 'permission', 'rbac', 'acl', 'access', 'authz'],
            'description': '权限管理（角色、权限控制、RBAC）'
        },
        # 文件上传
        'media_upload': {
            'patterns': [
                r'(?:upload|file_upload|image_upload|media)',
                r'(?:storage|s3|oss|cos|minio)',
                r'(?:attachment|file_manager|cdn)',
                r'上传|文件存储|附件|媒体'
            ],
            'file_patterns': ['upload', 'file', 'media', 'storage', 'attachment'],
            'description': '文件上传和存储（图片、附件、云存储）'
        },
        # 数据分析
        'analytics': {
            'patterns': [
                r'(?:analytics|statistics|metrics|report)',
                r'(?:dashboard_chart|data_visualization|graph)',
                r'(?:tracking|monitoring|logging|audit)',
                r'分析|统计|报表|图表|监控'
            ],
            'file_patterns': ['analytics', 'statistics', 'report', 'dashboard', 'metrics', 'chart'],
            'description': '数据分析和报表（统计、图表、监控）'
        },
        # API管理
        'api_management': {
            'patterns': [
                r'(?:api|rest|graphql|endpoint)',
                r'(?:swagger|openapi|api_doc|api_documentation)',
                r'(?:rate_limit|throttle|api_key|api_version)',
                r'API|接口|文档|限流|版本'
            ],
            'file_patterns': ['api', 'rest', 'graphql', 'swagger', 'openapi', 'endpoint'],
            'description': 'API管理（接口、文档、限流、版本）'
        }
    }
    
    # 技术栈检测模式
    TECH_PATTERNS = {
        'backend': {
            'dotnet': ['.csproj', '.sln', 'appsettings.json', 'Program.cs'],
            'node': ['package.json', 'node_modules'],
            'python': ['requirements.txt', 'setup.py', 'Pipfile', 'pyproject.toml'],
            'java': ['pom.xml', 'build.gradle'],
            'go': ['go.mod', 'go.sum'],
            'php': ['composer.json'],
            'ruby': ['Gemfile'],
        },
        'frontend': {
            'react': ['react', 'vite.config', 'next.config', 'src/App.jsx', 'src/App.tsx'],
            'vue': ['vue', 'nuxt.config', 'vite.config'],
            'angular': ['angular.json', '@angular'],
            'svelte': ['svelte'],
            'vanilla': ['index.html', 'script.js'],
        },
        'mobile': {
            'react_native': ['react-native'],
            'flutter': ['pubspec.yaml'],
            'ios': ['.xcodeproj', 'Info.plist'],
            'android': ['build.gradle', 'AndroidManifest.xml'],
            'taro': ['taro'],
        },
        'database': {
            'mysql': ['mysql', '.sql'],
            'postgresql': ['postgresql', 'pg'],
            'mongodb': ['mongoose', 'pymongo', 'mongo'],
            'redis': ['redis', 'stackexchange.redis'],
            'sqlite': ['sqlite'],
        },
        'devops': {
            'docker': ['Dockerfile', 'docker-compose'],
            'kubernetes': ['k8s', 'kubernetes', '.yaml'],
            'ci_cd': ['.github/workflows', '.gitlab-ci'],
        }
    }
    
    def __init__(self, project_path: str, temp_clone: bool = False):
        """
        初始化扫描器
        
        Args:
            project_path: 本地项目路径
            temp_clone: 是否为临时克隆的目录（扫描后自动清理）
        """
        self.project_path = Path(project_path).resolve()
        self.temp_clone = temp_clone
        self.findings = {
            'structure': {},
            'tech_stack': defaultdict(list),
            'completed_features': [],
            'todos': [],
            'apis': [],
            'models': [],
            'issues': []
        }
    
    @classmethod
    def from_git(cls, git_url: str, branch: str = None, depth: int = 1) -> 'CodeScanner':
        """
        从 Git 仓库克隆并创建扫描器
        
        Args:
            git_url: Git 仓库地址 (https://github.com/... 或 git@github.com:...)
            branch: 指定分支，默认 main/master
            depth: 克隆深度，默认1（只取最新提交，节省空间）
            
        Returns:
            CodeScanner 实例
            
        Raises:
            RuntimeError: 克隆失败
        """
        # 验证 Git URL
        if not cls._is_valid_git_url(git_url):
            raise ValueError(f"无效的 Git 地址: {git_url}")
        
        # 创建临时目录
        temp_dir = tempfile.mkdtemp(prefix="code_scan_")
        repo_name = cls._extract_repo_name(git_url)
        clone_path = os.path.join(temp_dir, repo_name)
        
        print(f"🔄 正在克隆仓库: {git_url}")
        print(f"📁 临时目录: {clone_path}")
        
        try:
            # 构建 git clone 命令
            cmd = ["git", "clone"]
            if depth:
                cmd.extend(["--depth", str(depth)])
            if branch:
                cmd.extend(["--branch", branch])
            cmd.extend(["--single-branch", git_url, clone_path])
            
            # 执行克隆
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120
            )
            
            if result.returncode != 0:
                raise RuntimeError(f"Git 克隆失败: {result.stderr}")
            
            print(f"✅ 克隆完成: {repo_name}")
            
            # 返回扫描器实例（标记为临时克隆）
            return cls(clone_path, temp_clone=True)
            
        except subprocess.TimeoutExpired:
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise RuntimeError("克隆超时，请检查网络或仓库大小")
        except Exception as e:
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise RuntimeError(f"克隆失败: {e}")
    
    @staticmethod
    def _is_valid_git_url(url: str) -> bool:
        """验证是否为有效的 Git URL"""
        # 支持 https:// 和 git@ 格式
        patterns = [
            r'^https?://github\.com/[^/]+/[^/]+',
            r'^https?://gitlab\.com/[^/]+/[^/]+',
            r'^https?://bitbucket\.org/[^/]+/[^/]+',
            r'^https?://gitee\.com/[^/]+/[^/]+',
            r'^git@github\.com:[^/]+/[^/]+',
            r'^git@gitlab\.com:[^/]+/[^/]+',
            r'^git@[^:]+:[^/]+/[^/]+\.git$'
        ]
        return any(re.match(p, url) for p in patterns)
    
    @staticmethod
    def _extract_repo_name(git_url: str) -> str:
        """从 Git URL 提取仓库名"""
        # 处理 https://github.com/user/repo.git 或 git@github.com:user/repo.git
        repo_part = git_url.rstrip('/').split('/')[-1]
        return repo_part.replace('.git', '')
    
    def __del__(self):
        """析构时清理临时克隆的目录"""
        if hasattr(self, 'temp_clone') and self.temp_clone:
            temp_dir = self.project_path.parent
            if temp_dir.exists() and 'code_scan_' in str(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)
                print(f"🧹 已清理临时目录: {temp_dir}")
    
    def scan(self) -> Dict[str, Any]:
        """执行完整扫描"""
        if not self.project_path.exists():
            return {'error': f'路径不存在: {self.project_path}'}
        
        self._scan_structure()
        self._detect_tech_stack()
        self._scan_source_files()
        self._analyze_dependencies()
        self._analyze_code_quality_and_completeness()
        self._analyze_project_knowledge()
        self._analyze_api_documentation()
        self._analyze_database_models()
        self._analyze_frontend_routes()
        
        return self._generate_report()
    
    def _scan_structure(self):
        """扫描目录结构"""
        structure = {
            'root_files': [],
            'directories': [],
            'depth': 0
        }
        
        try:
            for item in self.project_path.iterdir():
                if item.is_file():
                    structure['root_files'].append(item.name)
                elif item.is_dir() and item.name not in ['node_modules', '.git', '__pycache__', '.vs', 'bin', 'obj']:
                    structure['directories'].append(item.name)
            
            # 计算目录深度
            max_depth = 0
            for root, dirs, files in os.walk(self.project_path):
                if any(skip in root for skip in ['node_modules', '.git', '__pycache__', '.vs']):
                    continue
                depth = root.replace(str(self.project_path), '').count(os.sep)
                max_depth = max(max_depth, depth)
            structure['depth'] = max_depth
            
        except Exception as e:
            structure['error'] = str(e)
        
        self.findings['structure'] = structure
    
    def _detect_tech_stack(self):
        """检测技术栈"""
        root_files = set(self.findings['structure'].get('root_files', []))
        all_files = []
        
        # 收集所有文件路径
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git', '__pycache__', '.vs', 'bin', 'obj']):
                continue
            for f in files:
                all_files.append(os.path.join(root, f))
        
        file_content_sample = ''
        for f in all_files[:10]:
            try:
                with open(f, 'r', encoding='utf-8', errors='ignore') as fp:
                    file_content_sample += fp.read(5000)
            except:
                pass
        
        # 检测后端
        if any(f.endswith('.csproj') or f.endswith('.sln') for f in all_files):
            self.findings['tech_stack']['backend'].append('.NET Core/5+')
        if 'package.json' in root_files:
            self.findings['tech_stack']['backend'].append('Node.js')
        if any(f for f in all_files if 'requirements.txt' in f or 'Pipfile' in f):
            self.findings['tech_stack']['backend'].append('Python')
        if any(f.endswith('.java') for f in all_files):
            self.findings['tech_stack']['backend'].append('Java')
        if any(f for f in all_files if 'go.mod' in f):
            self.findings['tech_stack']['backend'].append('Go')
        
        # 检测前端
        if 'react' in file_content_sample.lower() or any('react' in f for f in all_files):
            self.findings['tech_stack']['frontend'].append('React')
        if 'vue' in file_content_sample.lower():
            self.findings['tech_stack']['frontend'].append('Vue.js')
        if any(f.endswith('.tsx') or f.endswith('.ts') for f in all_files):
            self.findings['tech_stack']['frontend'].append('TypeScript')
        
        # 检测数据库
        if any('mysql' in f.lower() or 'mysql' in file_content_sample.lower() for f in all_files):
            self.findings['tech_stack']['database'].append('MySQL')
        if any('mongodb' in f.lower() or 'mongoose' in file_content_sample.lower() for f in all_files):
            self.findings['tech_stack']['database'].append('MongoDB')
        if any('redis' in f.lower() for f in all_files):
            self.findings['tech_stack']['database'].append('Redis')
        
        # 检测 DevOps
        if any('dockerfile' in f.lower() for f in all_files):
            self.findings['tech_stack']['devops'].append('Docker')
        if any('.github/workflows' in f for f in all_files):
            self.findings['tech_stack']['devops'].append('GitHub Actions')
    
    def _scan_source_files(self):
        """扫描源代码文件"""
        todos = []
        apis = []
        models = []
        
        code_extensions = {'.cs', '.js', '.ts', '.jsx', '.tsx', '.py', '.java', '.go', '.php', '.rb', '.swift'}
        
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git', '__pycache__', '.vs', 'bin', 'obj', 'dist', 'build']):
                continue
            
            for file in files:
                ext = Path(file).suffix.lower()
                if ext not in code_extensions:
                    continue
                
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        lines = content.split('\n')
                        
                        # 检测 TODO / FIXME / HACK
                        for i, line in enumerate(lines, 1):
                            if re.search(r'\b(TODO|FIXME|HACK|XXX|BUG)\b', line, re.IGNORECASE):
                                todos.append({
                                    'file': os.path.relpath(file_path, self.project_path),
                                    'line': i,
                                    'content': line.strip()
                                })
                        
                        # 检测 API 端点 (.NET / Node / Python)
                        if ext == '.cs':
                            # .NET API 检测
                            route_matches = re.findall(r'\[Route\("([^"]+)"\)\]', content)
                            http_matches = re.findall(r'\[(HttpGet|HttpPost|HttpPut|HttpDelete)', content)
                            for route in route_matches:
                                apis.append({'type': '.NET API', 'route': route, 'file': file})
                        
                        elif ext in ['.js', '.ts']:
                            # Express/Nest API 检测
                            route_matches = re.findall(r'(app|router)\.(get|post|put|delete)\([\'"`]([^\'"`]+)', content)
                            for match in route_matches:
                                apis.append({'type': 'Express API', 'method': match[1].upper(), 'route': match[2], 'file': file})
                        
                        elif ext == '.py':
                            # Flask/FastAPI 检测
                            route_matches = re.findall(r'@app\.(route|get|post|put|delete)[\(]?\s*[\'"]([^\'"]+)', content)
                            for match in route_matches:
                                apis.append({'type': 'Python API', 'method': match[0], 'route': match[1], 'file': file})
                        
                        # 检测模型/实体
                        if ext == '.cs' and ('class' in content and any(x in content for x in ['Entity', 'Model', 'DbSet', 'Table'])):
                            model_matches = re.findall(r'public\s+class\s+(\w+)', content)
                            for m in model_matches[:5]:
                                models.append({'name': m, 'type': 'C# Entity', 'file': file})
                        
                except Exception as e:
                    pass
        
        self.findings['todos'] = todos[:20]  # 限制数量
        self.findings['apis'] = apis[:15]
        self.findings['models'] = models[:10]
    
    def _analyze_dependencies(self):
        """分析项目依赖和规模"""
        total_lines = 0
        file_count = 0
        
        code_extensions = {'.cs', '.js', '.ts', '.jsx', '.tsx', '.py', '.java', '.go', '.php', '.rb', '.swift', '.html', '.css', '.scss'}
        
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git', '__pycache__', '.vs', 'bin', 'obj', 'dist', 'build']):
                continue
            
            for file in files:
                ext = Path(file).suffix.lower()
                if ext in code_extensions:
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            lines = len(f.readlines())
                            total_lines += lines
                            file_count += 1
                    except:
                        pass
        
        self.findings['metrics'] = {
            'total_files': file_count,
            'total_lines': total_lines,
            'avg_lines_per_file': round(total_lines / file_count, 1) if file_count > 0 else 0
        }
    
    def _analyze_code_quality_and_completeness(self):
        """
        深度分析代码质量和功能完善度
        识别需要调整和完善的功能
        """
        code_extensions = {'.cs', '.js', '.ts', '.jsx', '.tsx', '.py', '.java', '.go', '.php', '.rb'}
        
        quality_issues = []
        incomplete_features = []
        needs_adjustment = []
        
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git', '__pycache__', '.vs', 'bin', 'obj', 'dist', 'build']):
                continue
            
            for file in files:
                ext = Path(file).suffix.lower()
                if ext not in code_extensions:
                    continue
                
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        lines = content.split('\n')
                        
                        # 检测需要完善的功能
                        self._check_incomplete_features(content, lines, file_path, ext, incomplete_features)
                        
                        # 检测需要调整的问题
                        self._check_adjustment_needed(content, lines, file_path, ext, needs_adjustment)
                        
                        # 检测代码质量问题
                        self._check_quality_issues(content, lines, file_path, ext, quality_issues)
                        
                except Exception as e:
                    pass
        
        self.findings['incomplete_features'] = incomplete_features[:15]
        self.findings['needs_adjustment'] = needs_adjustment[:15]
        self.findings['quality_issues'] = quality_issues[:15]
    
    def _check_incomplete_features(self, content, lines, file_path, ext, results):
        """检测功能不完善的地方"""
        rel_path = os.path.relpath(file_path, self.project_path)
        
        # 检测空实现
        empty_patterns = {
            '.py': [r'def \w+\([^)]*\):\s*\n\s*pass\s*(?:\n|$)', r'class \w+.*:\s*\n\s*pass'],
            '.cs': [r'(?:public|private|protected)\s+\w+\s+\w+\([^)]*\)\s*\{\s*\}'],
            '.js': [r'function\s+\w+\([^)]*\)\s*\{\s*\}'],
            '.ts': [r'(?:function|const\s+\w+\s*=\s*)\s*\([^)]*\)\s*(?::\s*\w+)?\s*=>?\s*\{\s*\}']
        }
        
        for pattern in empty_patterns.get(ext, []):
            matches = re.finditer(pattern, content, re.MULTILINE)
            for match in matches:
                line_num = content[:match.start()].count('\n') + 1
                func_name = re.search(r'(?:def|function|const)?\s+(\w+)', match.group())
                results.append({
                    'type': 'empty_implementation',
                    'severity': 'medium',
                    'file': rel_path,
                    'line': line_num,
                    'description': f"{'函数' if func_name else '方法'} 只有空实现，需要补充逻辑",
                    'function': func_name.group(1) if func_name else 'unknown',
                    'suggestion': '补充业务逻辑或标记为 TODO'
                })
        
        # 检测缺少异常处理
        if ext in ['.py', '.cs', '.java']:
            # 检查是否有 try-catch/finally
            has_try = 'try:' in content or 'try {' in content
            risky_ops = ['open(', 'File.', 'Connect', 'Query', 'Execute', 'Post(', 'Get(']
            
            if not has_try:
                for op in risky_ops:
                    if op in content:
                        results.append({
                            'type': 'missing_exception_handling',
                            'severity': 'high',
                            'file': rel_path,
                            'line': 1,
                            'description': f"文件包含 {op} 操作但缺少异常处理机制",
                            'suggestion': '添加 try-catch/finally 块处理异常情况'
                        })
                        break
        
        # 检测硬编码
        hardcoded_patterns = [
            r'(password|passwd|pwd|secret|key)\s*=\s*["\'][^"\']+["\']',
            r'http://[^\s"\']+',
            r'\.Execute\s*\(\s*["\'][^"\']*\$\w+',
        ]
        
        for pattern in hardcoded_patterns:
            matches = re.finditer(pattern, content, re.IGNORECASE)
            for match in list(matches)[:2]:  # 限制数量
                line_num = content[:match.start()].count('\n') + 1
                results.append({
                    'type': 'hardcoded_values',
                    'severity': 'medium',
                    'file': rel_path,
                    'line': line_num,
                    'description': f"发现硬编码值: {match.group()[:30]}...",
                    'suggestion': '使用配置文件或环境变量'
                })
        
        # 检测缺少输入验证
        if ext in ['.py', '.js', '.ts']:
            # 检查 API 端点是否有参数验证
            api_patterns = [r'@app\.(route|get|post)', r'router\.(get|post)', r'\[HttpGet|HttpPost\]']
            validation_patterns = ['validate', 'validator', 'schema', 'check', 'assert']
            
            has_api = any(p in content for p in api_patterns)
            has_validation = any(v in content.lower() for v in validation_patterns)
            
            if has_api and not has_validation:
                results.append({
                    'type': 'missing_validation',
                    'severity': 'high',
                    'file': rel_path,
                    'line': 1,
                    'description': 'API 端点缺少输入验证',
                    'suggestion': '添加参数校验（如 Joi、Pydantic、DataAnnotations）'
                })
    
    def _check_adjustment_needed(self, content, lines, file_path, ext, results):
        """检测需要调整的问题"""
        rel_path = os.path.relpath(file_path, self.project_path)
        
        # 检测代码重复
        function_pattern = r'(?:def|function|const|public|private)\s+(\w+)'
        functions = re.findall(function_pattern, content)
        duplicates = [f for f in set(functions) if functions.count(f) > 1]
        
        if duplicates:
            results.append({
                'type': 'duplicate_functions',
                'severity': 'medium',
                'file': rel_path,
                'line': 1,
                'description': f"发现重复命名的函数: {', '.join(duplicates[:3])}",
                'suggestion': '考虑提取公共函数到工具类'
            })
        
        # 检测过长的函数
        if ext == '.py':
            func_pattern = r'(def\s+\w+\([^)]*\):)'
        elif ext in ['.cs', '.java']:
            func_pattern = r'((?:public|private|protected)?\s*(?:static)?\s*\w+\s+\w+\([^)]*\)\s*\{)'
        else:
            func_pattern = r'(function\s+\w+\s*\([^)]*\)\s*\{)'
        
        for match in re.finditer(func_pattern, content):
            start_pos = match.start()
            line_num = content[:start_pos].count('\n') + 1
            
            # 简单估算函数长度（到下一个相同缩进或结束符）
            func_content = content[start_pos:start_pos + 2000]
            func_lines = func_content.count('\n')
            
            if func_lines > 50:
                results.append({
                    'type': 'function_too_long',
                    'severity': 'low',
                    'file': rel_path,
                    'line': line_num,
                    'description': f"函数过长 ({func_lines} 行)，建议拆分",
                    'suggestion': '提取子函数，单一职责原则'
                })
        
        # 检测魔法数字
        magic_numbers = re.finditer(r'[^\w](\d{3,})[^\w]', content)
        magic_list = list(magic_numbers)
        if len(magic_list) > 5:
            results.append({
                'type': 'magic_numbers',
                'severity': 'low',
                'file': rel_path,
                'line': 1,
                'description': f"发现 {len(magic_list)} 处魔法数字",
                'suggestion': '使用常量定义有意义的数值'
            })
        
        # 检测过深的嵌套
        max_indent = 0
        for line in lines:
            stripped = line.lstrip()
            if stripped:
                indent = len(line) - len(stripped)
                max_indent = max(max_indent, indent)
        
        if max_indent > 32:  # 8层缩进（假设4空格）
            results.append({
                'type': 'deep_nesting',
                'severity': 'medium',
                'file': rel_path,
                'line': 1,
                'description': f"代码嵌套过深 ({max_indent//4} 层)",
                'suggestion': '使用卫语句、提前返回或提取函数'
            })
    
    def _analyze_project_knowledge(self):
        """
        深度分析项目知识
        识别项目类型、已完成的功能模块、缺失的功能模块
        """
        # 收集所有代码内容
        all_content = ""
        all_files = []
        
        code_extensions = {'.cs', '.js', '.ts', '.jsx', '.tsx', '.py', '.java', '.go', '.php', '.rb'}
        
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git', '__pycache__', '.vs', 'bin', 'obj', 'dist', 'build']):
                continue
            
            for file in files:
                ext = Path(file).suffix.lower()
                if ext not in code_extensions:
                    continue
                
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        all_content += content + "\n"
                        all_files.append({
                            'path': file_path,
                            'rel_path': os.path.relpath(file_path, self.project_path),
                            'content': content,
                            'ext': ext
                        })
                except:
                    pass
        
        # 识别项目类型
        project_type = self._detect_project_type(all_content, all_files)
        
        # 识别已完成的模块
        completed_modules = self._detect_completed_modules(all_content, all_files)
        
        # 识别缺失的模块
        missing_modules = self._detect_missing_modules(project_type, completed_modules)
        
        # 生成项目知识
        self.findings['project_knowledge'] = {
            'project_type': project_type,
            'project_name': self._extract_project_name(all_files),
            'description': self._generate_project_description(project_type, completed_modules),
            'architecture': self._analyze_architecture(all_files),
            'business_entities': self._extract_business_entities(all_content, all_files),
            'confidence_score': self._calculate_confidence_score(project_type, completed_modules)
        }
        
        self.findings['completed_modules'] = completed_modules
        self.findings['missing_modules'] = missing_modules
    
    def _detect_project_type(self, all_content, all_files):
        """识别项目类型"""
        scores = {}
        
        for type_key, type_info in self.PROJECT_TYPES.items():
            score = 0
            matched_keywords = []
            
            # 检查关键词匹配
            for keyword in type_info['keywords']:
                if keyword.lower() in all_content.lower():
                    score += 1
                    matched_keywords.append(keyword)
            
            # 检查文件路径匹配
            for file_info in all_files:
                file_path = file_info['rel_path'].lower()
                for keyword in type_info['keywords']:
                    if keyword.lower() in file_path:
                        score += 2
            
            scores[type_key] = {
                'score': score,
                'matched_keywords': list(set(matched_keywords)),
                'type_info': type_info
            }
        
        # 选择得分最高的类型
        if scores:
            best_match = max(scores.items(), key=lambda x: x[1]['score'])
            if best_match[1]['score'] > 0:
                return {
                    'type': best_match[0],
                    'name': best_match[1]['type_info']['name'],
                    'confidence': 'high' if best_match[1]['score'] >= 5 else 'medium' if best_match[1]['score'] >= 2 else 'low',
                    'matched_keywords': best_match[1]['matched_keywords'],
                    'score': best_match[1]['score']
                }
        
        return {
            'type': 'unknown',
            'name': '未知项目类型',
            'confidence': 'low',
            'matched_keywords': [],
            'score': 0
        }
    
    def _detect_completed_modules(self, all_content, all_files):
        """识别已完成的功能模块"""
        completed = []
        
        for module_key, module_info in self.MODULE_PATTERNS.items():
            evidence = []
            confidence = 0
            
            # 检查代码模式
            for pattern in module_info['patterns']:
                matches = re.finditer(pattern, all_content, re.IGNORECASE)
                match_count = sum(1 for _ in matches)
                if match_count > 0:
                    confidence += min(match_count, 3)  # 最多加3分
                    evidence.append(f"发现 {match_count} 处相关代码")
            
            # 检查文件模式
            file_matches = []
            for file_info in all_files:
                file_path = file_info['rel_path'].lower()
                for file_pattern in module_info['file_patterns']:
                    if file_pattern.lower() in file_path:
                        file_matches.append(file_info['rel_path'])
                        confidence += 2
            
            if file_matches:
                evidence.append(f"相关文件: {', '.join(set(file_matches)[:3])}")
            
            # 判断是否存在
            if confidence >= 3:
                completed.append({
                    'key': module_key,
                    'name': module_info['description'],
                    'confidence': 'high' if confidence >= 8 else 'medium' if confidence >= 4 else 'low',
                    'evidence': evidence[:3],
                    'score': confidence
                })
        
        # 按置信度排序
        completed.sort(key=lambda x: x['score'], reverse=True)
        return completed
    
    def _detect_missing_modules(self, project_type, completed_modules):
        """识别缺失的功能模块"""
        if project_type['type'] == 'unknown':
            return []
        
        type_info = self.PROJECT_TYPES.get(project_type['type'], {})
        if not type_info:
            return []
        
        completed_keys = {m['key'] for m in completed_modules}
        missing = []
        
        # 检查必需模块
        for required in type_info.get('required_modules', []):
            if required not in completed_keys:
                module_info = self.MODULE_PATTERNS.get(required, {})
                missing.append({
                    'key': required,
                    'name': module_info.get('description', required),
                    'type': 'required',
                    'impact': 'high',
                    'reason': f'{type_info["name"]}的核心功能，当前缺失'
                })
        
        # 检查可选模块
        for optional in type_info.get('optional_modules', []):
            if optional not in completed_keys:
                module_info = self.MODULE_PATTERNS.get(optional, {})
                missing.append({
                    'key': optional,
                    'name': module_info.get('description', optional),
                    'type': 'optional',
                    'impact': 'medium',
                    'reason': f'可增强{type_info["name"]}的用户体验'
                })
        
        return missing
    
    def _extract_project_name(self, all_files):
        """提取项目名称"""
        # 从 package.json, pom.xml, Cargo.toml 等提取
        for file_info in all_files:
            file_name = os.path.basename(file_info['path']).lower()
            
            if file_name == 'package.json':
                match = re.search(r'"name"\s*:\s*"([^"]+)"', file_info['content'])
                if match:
                    return match.group(1)
            
            elif file_name == 'pom.xml':
                match = re.search(r'<artifactId>([^<]+)</artifactId>', file_info['content'])
                if match:
                    return match.group(1)
            
            elif file_name == 'cargo.toml':
                match = re.search(r'^name\s*=\s*"([^"]+)"', file_info['content'], re.MULTILINE)
                if match:
                    return match.group(1)
            
            elif file_name.endswith('.csproj'):
                match = re.search(r'<AssemblyName>([^<]+)</AssemblyName>', file_info['content'])
                if match:
                    return match.group(1)
        
        # 使用目录名
        return self.project_path.name
    
    def _generate_project_description(self, project_type, completed_modules):
        """生成项目描述"""
        if project_type['type'] == 'unknown':
            return f"一个包含 {len(completed_modules)} 个功能模块的软件项目"
        
        type_name = project_type['name']
        module_count = len(completed_modules)
        
        # 识别核心功能
        core_modules = [m for m in completed_modules if m['confidence'] == 'high'][:3]
        core_names = [m['name'].split('（')[0] for m in core_modules]
        
        if core_names:
            return f"一个{type_name}，已实现 {module_count} 个功能模块，核心功能包括：{', '.join(core_names)}"
        else:
            return f"一个{type_name}，已实现 {module_count} 个基础功能模块"
    
    def _analyze_architecture(self, all_files):
        """分析项目架构"""
        layers = set()
        patterns = []
        
        for file_info in all_files:
            path = file_info['rel_path'].lower()
            
            # 检测分层架构
            if any(x in path for x in ['controller', 'api', 'route', 'handler']):
                layers.add('controller/api')
            if any(x in path for x in ['service', 'business', 'logic', 'usecase']):
                layers.add('service/business')
            if any(x in path for x in ['repository', 'dao', 'data', 'model', 'entity']):
                layers.add('data/repository')
            if any(x in path for x in ['view', 'component', 'page', 'ui']):
                layers.add('view/ui')
            if any(x in path for x in ['middleware', 'filter', 'interceptor']):
                layers.add('middleware')
        
        # 检测设计模式
        all_content = ''.join(f['content'] for f in all_files)
        if 'class.*Factory' in all_content:
            patterns.append('Factory Pattern')
        if 'class.*Singleton' in all_content or '__instance' in all_content:
            patterns.append('Singleton Pattern')
        if 'class.*Repository' in all_content:
            patterns.append('Repository Pattern')
        if 'class.*Service' in all_content:
            patterns.append('Service Layer Pattern')
        
        return {
            'layers': list(layers),
            'patterns': patterns,
            'style': 'layered' if len(layers) >= 3 else 'simple'
        }
    
    def _extract_business_entities(self, all_content, all_files):
        """提取业务实体"""
        entities = []
        
        # 从模型/实体类提取
        entity_patterns = [
            r'class\s+(\w+)(?:Model|Entity|Dto|ViewModel)',
            r'(?:public|private)\s+class\s+(\w+)',
            r'interface\s+(\w+)',
            r'type\s+(\w+)\s*=',
        ]
        
        found_entities = set()
        for pattern in entity_patterns:
            matches = re.findall(pattern, all_content)
            for match in matches:
                if len(match) > 2 and match[0].isupper():
                    found_entities.add(match)
        
        # 过滤常见非业务类
        common_classes = {'String', 'Int', 'Bool', 'Date', 'List', 'Map', 'Array', 'Object', 'Task', 'Program', 'Startup', 'Config', 'Settings'}
        business_entities = found_entities - common_classes
        
        return list(business_entities)[:20]
    
    def _calculate_confidence_score(self, project_type, completed_modules):
        """计算项目分析的置信度分数"""
        score = 0
        
        # 项目类型识别准确度
        if project_type['confidence'] == 'high':
            score += 30
        elif project_type['confidence'] == 'medium':
            score += 15
        else:
            score += 5
        
        # 功能模块识别数量
        high_confidence_modules = len([m for m in completed_modules if m['confidence'] == 'high'])
        score += min(high_confidence_modules * 5, 40)
        
        # 模块覆盖完整性
        if project_type['type'] != 'unknown':
            type_info = self.PROJECT_TYPES.get(project_type['type'], {})
            required = len(type_info.get('required_modules', []))
            completed_required = len([m for m in completed_modules if m['key'] in type_info.get('required_modules', [])])
            if required > 0:
                coverage = completed_required / required
                score += coverage * 30
        
        return min(int(score), 100)
    
    def _analyze_api_documentation(self):
        """分析 API 文档和接口定义"""
        api_docs = {
            'swagger_openapi': [],
            'graphql': [],
            'grpc': [],
            'rest_endpoints': [],
            'summary': {'total_endpoints': 0, 'documented': 0, 'extracted': 0}
        }
        
        # 查找 API 文档文件
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git', '__pycache__']):
                continue
            
            for file in files:
                file_lower = file.lower()
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, self.project_path)
                
                # Swagger/OpenAPI JSON
                if file_lower.endswith('.json') and ('swagger' in file_lower or 'openapi' in file_lower):
                    try:
                        with open(file_path, 'r') as f:
                            import json
                            spec = json.load(f)
                        endpoints = []
                        for path, methods in spec.get('paths', {}).items():
                            for method in methods.keys():
                                if method in ['get', 'post', 'put', 'delete']:
                                    endpoints.append(f"{method.upper()} {path}")
                        api_docs['swagger_openapi'].append({
                            'file': rel_path,
                            'title': spec.get('info', {}).get('title', ''),
                            'endpoints': endpoints[:20]
                        })
                        api_docs['summary']['documented'] += len(endpoints)
                    except:
                        pass
        
        # 从代码中提取 REST 端点
        code_exts = {'.py', '.js', '.ts', '.cs', '.java'}
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git', '__pycache__']):
                continue
            for file in files:
                ext = Path(file).suffix.lower()
                if ext not in code_exts:
                    continue
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, self.project_path)
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    
                    # Python Flask/FastAPI
                    if ext == '.py':
                        routes = re.finditer(r'@(?:app|router)\.(get|post|put|delete)\(["\']([^"\']+)', content)
                        for r in routes:
                            api_docs['rest_endpoints'].append({
                                'method': r.group(1).upper(),
                                'path': r.group(2),
                                'file': rel_path
                            })
                    # Express/Node
                    elif ext in ['.js', '.ts']:
                        routes = re.finditer(r'router\.(get|post|put|delete)\(["\']([^"\']+)', content)
                        for r in routes:
                            api_docs['rest_endpoints'].append({
                                'method': r.group(1).upper(),
                                'path': r.group(2),
                                'file': rel_path
                            })
                except:
                    pass
        
        api_docs['summary']['extracted'] = len(api_docs['rest_endpoints'])
        api_docs['summary']['total_endpoints'] = api_docs['summary']['documented'] + api_docs['summary']['extracted']
        self.findings['api_docs'] = api_docs
    
    def _analyze_database_models(self):
        """分析数据库模型和实体"""
        db_info = {
            'entities': [],
            'relationships': [],
            'summary': {'total_entities': 0, 'orms': []}
        }
        
        # Prisma Schema
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git']):
                continue
            for file in files:
                if file.endswith('.prisma'):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                        models = re.finditer(r'model\s+(\w+)', content)
                        for m in models:
                            db_info['entities'].append({
                                'name': m.group(1),
                                'source': 'Prisma'
                            })
                        db_info['summary']['orms'].append('Prisma')
                    except:
                        pass
                
                # SQL 文件
                elif file.endswith('.sql'):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                        tables = re.finditer(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`"\']?(\w+)', content, re.IGNORECASE)
                        for t in tables:
                            db_info['entities'].append({
                                'name': t.group(1),
                                'source': 'SQL'
                            })
                    except:
                        pass
        
        # ORM 代码文件
        code_exts = {'.py', '.cs', '.java', '.ts', '.js'}
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git', '__pycache__']):
                continue
            for file in files:
                ext = Path(file).suffix.lower()
                if ext not in code_exts:
                    continue
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    
                    # SQLAlchemy / Django ORM
                    if ext == '.py' and ('db.Model' in content or 'models.Model' in content):
                        classes = re.finditer(r'class\s+(\w+)\s*\([^)]*Model\)', content)
                        for c in classes:
                            db_info['entities'].append({
                                'name': c.group(1),
                                'source': 'SQLAlchemy/Django'
                            })
                        if 'SQLAlchemy' not in db_info['summary']['orms'] and db_info['entities']:
                            db_info['summary']['orms'].append('SQLAlchemy/Django')
                    
                    # Entity Framework
                    elif ext == '.cs' and ('DbContext' in content or '[Table' in content):
                        classes = re.finditer(r'public\s+class\s+(\w+)', content)
                        for c in classes:
                            db_info['entities'].append({
                                'name': c.group(1),
                                'source': 'Entity Framework'
                            })
                        if 'Entity Framework' not in db_info['summary']['orms']:
                            db_info['summary']['orms'].append('Entity Framework')
                    
                    # JPA/Hibernate
                    elif ext == '.java' and '@Entity' in content:
                        classes = re.finditer(r'@Entity.*?class\s+(\w+)', content, re.DOTALL)
                        for c in classes:
                            db_info['entities'].append({
                                'name': c.group(1),
                                'source': 'JPA/Hibernate'
                            })
                        if 'JPA/Hibernate' not in db_info['summary']['orms']:
                            db_info['summary']['orms'].append('JPA/Hibernate')
                
                except:
                    pass
        
        db_info['summary']['total_entities'] = len(db_info['entities'])
        self.findings['database'] = db_info
    
    def _analyze_frontend_routes(self):
        """分析前端路由和页面结构"""
        routes = {
            'pages': [],
            'routes': [],
            'summary': {'total_pages': 0, 'framework': 'Unknown'}
        }
        
        for root, dirs, files in os.walk(self.project_path):
            if any(skip in root for skip in ['node_modules', '.git', 'dist', 'build']):
                continue
            
            for file in files:
                ext = Path(file).suffix.lower()
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, self.project_path)
                
                # Next.js / Nuxt pages
                if 'pages/' in rel_path or 'app/' in rel_path:
                    if ext in ['.tsx', '.ts', '.jsx', '.js', '.vue']:
                        # 从路径推断路由
                        route = rel_path.replace('pages/', '').replace('app/', '').replace('index', '').replace(ext, '')
                        route = '/' + route.rstrip('/')
                        if route.endswith('/'):
                            route = route[:-1] or '/'
                        
                        # 检测动态路由
                        is_dynamic = '[' in route or '_' in route
                        
                        routes['pages'].append({
                            'path': route,
                            'file': rel_path,
                            'is_dynamic': is_dynamic
                        })
                        
                        if 'pages/' in rel_path or 'app/' in rel_path:
                            if ext == '.vue':
                                routes['summary']['framework'] = 'Nuxt'
                            elif ext in ['.tsx', '.ts', '.jsx', '.js']:
                                routes['summary']['framework'] = 'Next.js'
                
                # React Router / Vue Router 配置
                elif file.lower() in ['routes.tsx', 'routes.jsx', 'router.ts', 'router.js']:
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                        
                        # 提取路由定义
                        route_matches = re.finditer(r'path:\s*["\']([^"\']+)["\']', content)
                        for m in route_matches:
                            routes['routes'].append({
                                'path': m.group(1),
                                'file': rel_path
                            })
                        
                        # 检测框架
                        if 'react' in content.lower() or 'createBrowserRouter' in content:
                            routes['summary']['framework'] = 'React Router'
                        elif 'vue' in content.lower() or 'createrouter' in content.lower():
                            routes['summary']['framework'] = 'Vue Router'
                    
                    except:
                        pass
        
        routes['summary']['total_pages'] = len(routes['pages']) + len(routes['routes'])
        self.findings['frontend_routes'] = routes
    
    def _check_quality_issues(self, content, lines, file_path, ext, results):
        """检测代码质量问题"""
        rel_path = os.path.relpath(file_path, self.project_path)
        
        # 检测注释比例
        total_lines = len(lines)
        comment_lines = sum(1 for line in lines if line.strip().startswith(('#', '//', '*', '/*')))
        comment_ratio = comment_lines / total_lines if total_lines > 0 else 0
        
        if comment_ratio < 0.05 and total_lines > 50:
            results.append({
                'type': 'low_comment_ratio',
                'severity': 'low',
                'file': rel_path,
                'line': 1,
                'description': f"注释率过低 ({comment_ratio:.1%})",
                'suggestion': '为复杂逻辑添加注释'
            })
        
        # 检测 TODO 密度
        todo_count = len(re.findall(r'\bTODO\b', content, re.IGNORECASE))
        if todo_count > 10:
            results.append({
                'type': 'high_todo_density',
                'severity': 'medium',
                'file': rel_path,
                'line': 1,
                'description': f"TODO 过多 ({todo_count} 个)，项目完成度可能较低",
                'suggestion': '优先处理关键 TODO，评估项目进度'
            })
        
        # 检测测试覆盖（是否有测试文件）
        test_files = ['test_', '_test.', '.spec.', '.test.', 'tests/']
        has_test = any(t in rel_path.lower() for t in test_files)
        
        if not has_test and total_lines > 100:
            # 检查是否有对应的测试文件
            dir_files = os.listdir(os.path.dirname(file_path)) if os.path.dirname(file_path) else []
            has_any_test = any('test' in f.lower() for f in dir_files)
            
            if not has_any_test:
                results.append({
                    'type': 'missing_tests',
                    'severity': 'medium',
                    'file': rel_path,
                    'line': 1,
                    'description': '未找到对应的单元测试',
                    'suggestion': '添加单元测试，提高代码可靠性'
                })
    
    def _generate_report(self) -> Dict[str, Any]:
        """生成扫描报告"""
        report = {
            'project_path': str(self.project_path),
            'scan_time': self._get_timestamp(),
            'summary': self._generate_summary(),
            'tech_stack': dict(self.findings['tech_stack']),
            'structure': self.findings['structure'],
            'metrics': self.findings.get('metrics', {}),
            'completed_features': self._infer_completed_features(),
            'incomplete_features': self.findings.get('incomplete_features', []),
            'needs_adjustment': self.findings.get('needs_adjustment', []),
            'quality_issues': self.findings.get('quality_issues', []),
            'todos': self.findings['todos'],
            'apis': self.findings['apis'],
            'models': self.findings['models'],
            'recommendations': self._generate_recommendations(),
            'development_roadmap': self._generate_development_roadmap(),
            # 项目知识分析
            'project_knowledge': self.findings.get('project_knowledge', {}),
            'completed_modules': self.findings.get('completed_modules', []),
            'missing_modules': self.findings.get('missing_modules', []),
            # API 文档
            'api_docs': self.findings.get('api_docs', {}),
            # 数据库模型
            'database': self.findings.get('database', {}),
            # 前端路由
            'frontend_routes': self.findings.get('frontend_routes', {})
        }
        return report
    
    def _generate_summary(self) -> str:
        """生成摘要"""
        techs = []
        for category, items in self.findings['tech_stack'].items():
            if items:
                techs.extend(items)
        
        metrics = self.findings.get('metrics', {})
        return f"项目使用 {' + '.join(techs[:3]) if techs else '未知技术栈'}，" \
               f"共 {metrics.get('total_files', 0)} 个文件，约 {metrics.get('total_lines', 0)} 行代码"
    
    def _infer_completed_features(self) -> List[Dict]:
        """推断已完成的功能"""
        features = []
        
        # 基于 API 推断功能
        api_keywords = defaultdict(int)
        for api in self.findings['apis']:
            route = api.get('route', '')
            parts = route.strip('/').split('/')
            for part in parts:
                if part and not part.startswith('{') and len(part) > 2:
                    api_keywords[part] += 1
        
        # 常见功能关键词映射
        feature_mapping = {
            'auth': '用户认证系统',
            'login': '登录功能',
            'register': '注册功能',
            'user': '用户管理',
            'order': '订单管理',
            'product': '产品管理',
            'payment': '支付集成',
            'cart': '购物车',
            'admin': '管理后台',
            'api': 'API 接口',
            'health': '健康检查'
        }
        
        for keyword, feature_name in feature_mapping.items():
            if keyword in api_keywords:
                features.append({
                    'name': feature_name,
                    'evidence': f'发现 {api_keywords[keyword]} 个相关 API',
                    'confidence': 'high' if api_keywords[keyword] > 2 else 'medium'
                })
        
        # 基于模型推断
        for model in self.findings['models']:
            model_name = model.get('name', '')
            if model_name not in ['String', 'Int', 'DateTime', 'Task', 'Program']:
                features.append({
                    'name': f'{model_name} 数据模型',
                    'evidence': f'定义了 {model_name} 实体',
                    'confidence': 'high'
                })
        
        return features[:10]
    
    def _generate_recommendations(self) -> List[str]:
        """生成建议"""
        recs = []
        
        # 基于 TODO 数量
        todo_count = len(self.findings['todos'])
        if todo_count > 10:
            recs.append(f'发现 {todo_count} 个待办事项，建议优先处理关键功能')
        elif todo_count > 0:
            recs.append(f'发现 {todo_count} 个待办事项，可逐步完善')
        
        # 基于不完善的功能
        incomplete = self.findings.get('incomplete_features', [])
        if incomplete:
            high_priority = [i for i in incomplete if i['severity'] == 'high']
            if high_priority:
                recs.append(f'发现 {len(high_priority)} 个高优先级功能需要完善（如异常处理、输入验证）')
        
        # 基于需要调整的问题
        adjustments = self.findings.get('needs_adjustment', [])
        if adjustments:
            recs.append(f'发现 {len(adjustments)} 处代码需要调整优化（如过长函数、重复代码）')
        
        # 基于技术栈
        techs = self.findings['tech_stack']
        if not techs.get('database'):
            recs.append('未检测到数据库配置，如需要持久化请添加数据库支持')
        
        if not techs.get('devops'):
            recs.append('建议添加 Docker 配置以便部署')
        
        # 基于代码规模
        metrics = self.findings.get('metrics', {})
        if metrics.get('total_files', 0) > 50 and not any('test' in str(f) for f in self.findings['structure'].get('directories', [])):
            recs.append('项目规模较大但未发现测试目录，建议补充单元测试')
        
        return recs
    
    def _generate_development_roadmap(self) -> Dict[str, Any]:
        """生成开发路线图 - 识别需要调整和完善的功能"""
        roadmap = {
            'phase1_critical': [],    # 关键修复（安全、稳定性）
            'phase2_functional': [],  # 功能完善
            'phase3_quality': [],     # 质量优化
            'phase4_nice_to_have': [] # 锦上添花
        }
        
        # 分析不完善的功能
        for item in self.findings.get('incomplete_features', []):
            if item['severity'] == 'high':
                roadmap['phase1_critical'].append({
                    'task': f"完善 {item.get('function', '功能')}",
                    'reason': item['description'],
                    'file': item['file'],
                    'suggestion': item['suggestion']
                })
            elif item['severity'] == 'medium':
                roadmap['phase2_functional'].append({
                    'task': f"补充 {item.get('function', '功能')}",
                    'reason': item['description'],
                    'file': item['file'],
                    'suggestion': item['suggestion']
                })
        
        # 分析需要调整的问题
        for item in self.findings.get('needs_adjustment', []):
            if item['type'] in ['missing_validation', 'missing_exception_handling']:
                roadmap['phase1_critical'].append({
                    'task': '修复安全和稳定性问题',
                    'reason': item['description'],
                    'file': item['file'],
                    'suggestion': item['suggestion']
                })
            elif item['severity'] == 'medium':
                roadmap['phase3_quality'].append({
                    'task': '代码重构和优化',
                    'reason': item['description'],
                    'file': item['file'],
                    'suggestion': item['suggestion']
                })
            else:
                roadmap['phase4_nice_to_have'].append({
                    'task': '代码风格优化',
                    'reason': item['description'],
                    'file': item['file'],
                    'suggestion': item['suggestion']
                })
        
        # 分析质量问题
        for item in self.findings.get('quality_issues', []):
            if item['type'] == 'high_todo_density':
                roadmap['phase2_functional'].append({
                    'task': '完成核心功能开发',
                    'reason': item['description'],
                    'file': item['file'],
                    'suggestion': item['suggestion']
                })
            elif item['type'] == 'missing_tests':
                roadmap['phase3_quality'].append({
                    'task': '补充单元测试',
                    'reason': item['description'],
                    'file': item['file'],
                    'suggestion': item['suggestion']
                })
        
        # 计算进度估算
        total_issues = sum(len(v) for v in roadmap.values())
        if total_issues > 0:
            roadmap['progress_estimate'] = {
                'total_issues': total_issues,
                'critical_percent': len(roadmap['phase1_critical']) / total_issues * 100,
                'functional_percent': len(roadmap['phase2_functional']) / total_issues * 100,
                'quality_percent': len(roadmap['phase3_quality']) / total_issues * 100,
                'estimated_completion': '2-4 周' if total_issues > 10 else '1-2 周'
            }
        
        return roadmap
    
    def _get_timestamp(self) -> str:
        """获取时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()


def main():
    """命令行入口"""
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(
        description='代码项目扫描工具 - 支持本地路径和 Git 仓库',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  # 扫描本地项目
  python code_scanner.py ./my-project
  
  # 扫描 Git 仓库
  python code_scanner.py https://github.com/user/repo.git
  
  # 指定分支
  python code_scanner.py https://github.com/user/repo.git --branch develop
  
  # 完整克隆（非浅克隆）
  python code_scanner.py https://github.com/user/repo.git --full-clone
        '''
    )
    
    parser.add_argument('source', help='本地路径或 Git 仓库地址')
    parser.add_argument('--branch', '-b', help='指定 Git 分支（默认 main/master）')
    parser.add_argument('--full-clone', action='store_true', 
                        help='完整克隆（默认浅克隆，只取最新提交）')
    parser.add_argument('--format', '-f', choices=['json', 'markdown', 'summary'],
                        default='json', help='输出格式（默认 json）')
    
    args = parser.parse_args()
    source = args.source
    
    try:
        # 判断是 Git 地址还是本地路径
        if CodeScanner._is_valid_git_url(source):
            print(f"🔍 检测到 Git 仓库地址")
            scanner = CodeScanner.from_git(
                source, 
                branch=args.branch,
                depth=None if args.full_clone else 1
            )
        else:
            # 本地路径
            if not os.path.exists(source):
                print(f"❌ 路径不存在: {source}")
                sys.exit(1)
            print(f"🔍 扫描本地项目: {source}")
            scanner = CodeScanner(source)
        
        # 执行扫描
        print("⏳ 正在分析代码...")
        report = scanner.scan()
        
        # 输出结果
        if args.format == 'json':
            print(json.dumps(report, indent=2, ensure_ascii=False))
        elif args.format == 'markdown':
            print(_format_markdown(report))
        else:
            print(_format_summary(report))
            
    except Exception as e:
        print(f"❌ 错误: {e}")
        sys.exit(1)


def _format_markdown(report: Dict) -> str:
    """格式化为 Markdown 报告"""
    lines = [
        "# 代码扫描报告",
        f"\n**项目路径**: {report.get('project_path', 'N/A')}",
        f"**扫描时间**: {report.get('scan_time', 'N/A')}",
        f"**摘要**: {report.get('summary', 'N/A')}",
        "\n## 技术栈",
    ]
    
    tech_stack = report.get('tech_stack', {})
    for category, items in tech_stack.items():
        if items:
            lines.append(f"- **{category}**: {', '.join(items)}")
    
    lines.extend(["\n## 代码规模", "| 指标 | 数值 |", "|------|------|"])
    metrics = report.get('metrics', {})
    lines.append(f"| 文件数 | {metrics.get('total_files', 0)} |")
    lines.append(f"| 代码行 | {metrics.get('total_lines', 0)} |")
    
    # 新增：项目知识分析
    project_knowledge = report.get('project_knowledge', {})
    if project_knowledge:
        lines.extend(["\n## 📚 项目知识", ""])
        lines.append(f"**项目名称**: {project_knowledge.get('project_name', 'Unknown')}")
        lines.append(f"**项目类型**: {project_knowledge.get('project_type', {}).get('name', 'Unknown')} ")
        lines.append(f"  (置信度: {project_knowledge.get('project_type', {}).get('confidence', 'low')})")
        lines.append(f"**项目描述**: {project_knowledge.get('description', '')}")
        lines.append(f"**分析置信度**: {project_knowledge.get('confidence_score', 0)}/100")
        lines.append("")
        
        # 架构信息
        architecture = project_knowledge.get('architecture', {})
        if architecture.get('layers'):
            lines.append(f"**架构分层**: {', '.join(architecture['layers'])}")
        if architecture.get('patterns'):
            lines.append(f"**设计模式**: {', '.join(architecture['patterns'])}")
        
        # 业务实体
        entities = project_knowledge.get('business_entities', [])
        if entities:
            lines.append(f"**业务实体**: {', '.join(entities[:10])}")
        lines.append("")
        
        # API 文档信息
        api_docs = report.get('api_docs', {})
        if api_docs and api_docs.get('summary', {}).get('total_endpoints', 0) > 0:
            summary = api_docs['summary']
            lines.append(f"**API 接口**: {summary['total_endpoints']} 个")
            if summary['documented'] > 0:
                lines.append(f"  - 文档化: {summary['documented']} 个 (Swagger/OpenAPI)")
            if summary['extracted'] > 0:
                lines.append(f"  - 代码提取: {summary['extracted']} 个")
            lines.append("")
        
        # 数据库信息
        db = report.get('database', {})
        if db and db.get('summary', {}).get('total_entities', 0) > 0:
            summary = db['summary']
            lines.append(f"**数据实体**: {summary['total_entities']} 个")
            if summary['orms']:
                lines.append(f"  - ORM: {', '.join(summary['orms'])}")
            lines.append("")
        
        # 前端路由信息
        routes = report.get('frontend_routes', {})
        if routes and routes.get('summary', {}).get('total_pages', 0) > 0:
            summary = routes['summary']
            lines.append(f"**前端页面**: {summary['total_pages']} 个")
            if summary['framework'] != 'Unknown':
                lines.append(f"  - 框架: {summary['framework']}")
            lines.append("")
    
    # 新增：已完成的功能模块
    completed_modules = report.get('completed_modules', [])
    if completed_modules:
        lines.extend(["\n## ✅ 已完成的功能模块", ""])
        
        high_conf = [m for m in completed_modules if m['confidence'] == 'high']
        medium_conf = [m for m in completed_modules if m['confidence'] == 'medium']
        low_conf = [m for m in completed_modules if m['confidence'] == 'low']
        
        if high_conf:
            lines.append("### 高置信度（核心功能）")
            for mod in high_conf[:8]:
                lines.append(f"- ✅ **{mod['name']}**")
                if mod.get('evidence'):
                    lines.append(f"  - 证据: {mod['evidence'][0]}")
            lines.append("")
        
        if medium_conf:
            lines.append("### 中置信度（可能已实现）")
            for mod in medium_conf[:5]:
                lines.append(f"- 🟡 **{mod['name']}**")
            lines.append("")
        
        lines.append(f"**总结**: 共识别 {len(completed_modules)} 个功能模块")
        lines.append("")
    
    # API 文档详情
    api_docs = report.get('api_docs', {})
    if api_docs:
        if api_docs.get('swagger_openapi'):
            lines.extend(["\n## 📡 API 文档 (Swagger/OpenAPI)", ""])
            for doc in api_docs['swagger_openapi'][:2]:
                lines.append(f"**{doc.get('title', 'API')}** ({doc.get('file')})")
                lines.append(f"- 端点数量: {len(doc.get('endpoints', []))}")
                for ep in doc.get('endpoints', [])[:5]:
                    lines.append(f"  - `{ep}`")
                if len(doc.get('endpoints', [])) > 5:
                    lines.append(f"  - ... 还有 {len(doc['endpoints']) - 5} 个端点")
                lines.append("")
        
        if api_docs.get('rest_endpoints'):
            lines.extend(["\n## 🔌 REST API 端点", ""])
            lines.append(f"从代码中提取的端点 ({len(api_docs['rest_endpoints'])} 个):")
            endpoints_by_file = {}
            for ep in api_docs['rest_endpoints']:
                file = ep.get('file', 'unknown')
                if file not in endpoints_by_file:
                    endpoints_by_file[file] = []
                endpoints_by_file[file].append(f"{ep['method']} {ep['path']}")
            
            for file, eps in list(endpoints_by_file.items())[:3]:
                lines.append(f"\n`{file}`:")
                for ep in eps[:5]:
                    lines.append(f"  - `{ep}`")
            lines.append("")
    
    # 数据库模型详情
    db = report.get('database', {})
    if db and db.get('entities'):
        lines.extend(["\n## 🗄️ 数据库实体", ""])
        lines.append(f"发现 {len(db['entities'])} 个数据实体:")
        
        # 按来源分组
        by_source = {}
        for entity in db['entities']:
            source = entity.get('source', 'Unknown')
            if source not in by_source:
                by_source[source] = []
            by_source[source].append(entity['name'])
        
        for source, names in by_source.items():
            lines.append(f"\n**{source}**:")
            lines.append(f"  {', '.join(names[:15])}")
            if len(names) > 15:
                lines.append(f"  ... 还有 {len(names) - 15} 个")
        lines.append("")
    
    # 前端路由详情
    routes = report.get('frontend_routes', {})
    if routes:
        has_pages = routes.get('pages') or routes.get('routes')
        if has_pages:
            lines.extend(["\n## 🌐 前端页面/路由", ""])
            
            if routes.get('pages'):
                lines.append(f"**页面** ({len(routes['pages'])} 个):")
                for page in routes['pages'][:10]:
                    dynamic_mark = " [动态]" if page.get('is_dynamic') else ""
                    lines.append(f"  - `{page['path']}`{dynamic_mark}")
                if len(routes['pages']) > 10:
                    lines.append(f"  ... 还有 {len(routes['pages']) - 10} 个页面")
                lines.append("")
            
            if routes.get('routes'):
                lines.append(f"**路由配置** ({len(routes['routes'])} 个):")
                for route in routes['routes'][:10]:
                    lines.append(f"  - `{route['path']}`")
                lines.append("")
    
    # 新增：缺失的功能模块
    missing_modules = report.get('missing_modules', [])
    if missing_modules:
        lines.extend(["\n## ❌ 缺失的功能模块", ""])
        
        required_missing = [m for m in missing_modules if m['type'] == 'required']
        optional_missing = [m for m in missing_modules if m['type'] == 'optional']
        
        if required_missing:
            lines.append("### 🔴 必需功能（建议优先实现）")
            for mod in required_missing:
                lines.append(f"- 🔴 **{mod['name']}**")
                lines.append(f"  - 原因: {mod['reason']}")
            lines.append("")
        
        if optional_missing:
            lines.append("### 🟡 可选功能（增强体验）")
            for mod in optional_missing[:5]:
                lines.append(f"- 🟡 **{mod['name']}**")
            lines.append("")
        
        completion_rate = len(completed_modules) / (len(completed_modules) + len(missing_modules)) * 100
        lines.append(f"**完成度**: {completion_rate:.1f}% ({len(completed_modules)}/{len(completed_modules) + len(missing_modules)})")
        lines.append("")
    
    lines.extend(["\n## 已识别功能"])
    for feat in report.get('completed_features', []):
        confidence = feat.get('confidence', 'medium')
        icon = {'high': '✅', 'medium': '🟡', 'low': '⚪'}.get(confidence, '⚪')
        lines.append(f"- {icon} **{feat.get('name')}** - {feat.get('evidence', '')}")
    
    # 新增：功能完善度分析
    incomplete = report.get('incomplete_features', [])
    if incomplete:
        lines.extend(["\n## ⚠️ 需要完善的功能", ""])
        for item in incomplete[:10]:
            severity_icon = {'high': '🔴', 'medium': '🟡', 'low': '🔵'}.get(item.get('severity'), '⚪')
            lines.append(f"{severity_icon} **{item.get('type', 'unknown')}** `{item.get('file')}:{item.get('line')}`")
            lines.append(f"   - 问题: {item.get('description', '')}")
            lines.append(f"   - 建议: {item.get('suggestion', '')}")
            lines.append("")
    
    # 新增：需要调整的问题
    adjustments = report.get('needs_adjustment', [])
    if adjustments:
        lines.extend(["\n## 🔧 需要调整的问题", ""])
        for item in adjustments[:10]:
            severity_icon = {'high': '🔴', 'medium': '🟡', 'low': '🔵'}.get(item.get('severity'), '⚪')
            lines.append(f"{severity_icon} **{item.get('type', 'unknown')}** `{item.get('file')}:{item.get('line')}`")
            lines.append(f"   - 问题: {item.get('description', '')}")
            lines.append(f"   - 建议: {item.get('suggestion', '')}")
            lines.append("")
    
    # 新增：开发路线图
    roadmap = report.get('development_roadmap', {})
    if roadmap and any(roadmap.get(k) for k in ['phase1_critical', 'phase2_functional', 'phase3_quality']):
        lines.extend(["\n## 📋 开发路线图", ""])
        
        progress = roadmap.get('progress_estimate', {})
        if progress:
            lines.append(f"**项目完善度**: {progress.get('estimated_completion', '未知')}")
            lines.append(f"- 关键修复: {len(roadmap.get('phase1_critical', []))} 项")
            lines.append(f"- 功能完善: {len(roadmap.get('phase2_functional', []))} 项")
            lines.append(f"- 质量优化: {len(roadmap.get('phase3_quality', []))} 项")
            lines.append("")
        
        if roadmap.get('phase1_critical'):
            lines.append("### Phase 1: 关键修复（优先）")
            for task in roadmap['phase1_critical'][:5]:
                lines.append(f"- [ ] {task.get('task')} - {task.get('reason', '')}")
            lines.append("")
        
        if roadmap.get('phase2_functional'):
            lines.append("### Phase 2: 功能完善")
            for task in roadmap['phase2_functional'][:5]:
                lines.append(f"- [ ] {task.get('task')} - {task.get('reason', '')}")
            lines.append("")
        
        if roadmap.get('phase3_quality'):
            lines.append("### Phase 3: 质量优化")
            for task in roadmap['phase3_quality'][:5]:
                lines.append(f"- [ ] {task.get('task')} - {task.get('reason', '')}")
            lines.append("")
    
    lines.extend(["\n## 待办事项"])
    for todo in report.get('todos', [])[:10]:
        lines.append(f"- [ ] `{todo.get('file')}:{todo.get('line')}` {todo.get('content', '')[:50]}")
    
    lines.extend(["\n## 建议"])
    for rec in report.get('recommendations', []):
        lines.append(f"- 💡 {rec}")
    
    return '\n'.join(lines)


def _format_summary(report: Dict) -> str:
    """格式化为简要摘要"""
    lines = [
        "📊 扫描摘要",
        f"\n{report.get('summary', '')}",
        f"\n文件: {report.get('metrics', {}).get('total_files', 0)} | "
        f"代码行: {report.get('metrics', {}).get('total_lines', 0)}"
    ]
    
    # 添加项目知识摘要
    project_knowledge = report.get('project_knowledge', {})
    if project_knowledge:
        lines.append(f"\n📚 项目知识:")
        lines.append(f"  类型: {project_knowledge.get('project_type', {}).get('name', 'Unknown')}")
        lines.append(f"  名称: {project_knowledge.get('project_name', 'Unknown')}")
        
        completed = report.get('completed_modules', [])
        missing = report.get('missing_modules', [])
        if completed or missing:
            total = len(completed) + len(missing)
            rate = len(completed) / total * 100 if total > 0 else 0
            lines.append(f"  模块: {len(completed)}/{total} 已完成 ({rate:.0f}%)")
    
    return '\n'.join(lines)


if __name__ == '__main__':
    main()
