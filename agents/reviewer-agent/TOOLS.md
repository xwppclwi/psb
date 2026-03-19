# TOOLS.md - Reviewer Agent 工具配置

## 模型配置

[default]
model = "claude-sonnet-4-20250514"
# 代码审查需要理解能力和模式识别

## 审查工具

### 代码扫描器 (code_scanner) - 核心工具
**用途**: 深度分析项目结构、功能模块、代码质量
**功能**:
- 项目类型识别（电商/CMS/社交/管理/SaaS）
- 功能模块分析（已完成 vs 缺失）
- API 文档解析（Swagger/OpenAPI/GraphQL/gRPC）
- 数据库模型识别（Prisma/SQL/ORM）
- 前端路由分析（Next.js/Nuxt/React Router/Vue Router）
- 代码质量扫描（空实现、异常处理、硬编码等）
- 生成审查报告和修复路线图

**使用场景**:
```bash
# 本地项目
python3 bin/code_scanner.py ./project --format markdown

# Git 仓库
python3 bin/code_scanner.py https://github.com/user/repo.git --format markdown
```

**输出内容**:
- 项目知识（类型、实体、架构）
- 功能完善度分析
- 代码质量问题（分级：高/中/低）
- 缺失模块清单
- 开发路线图建议

### 静态分析
- **eslint**: JavaScript/TypeScript
- **prettier**: 代码格式化检查
- **stylelint**: CSS 检查
- **sonarqube**: 综合代码质量

### .NET 专用
- **dotnet format**: 格式化检查
- **Roslyn analyzers**: 静态分析
- **StyleCop**: 代码规范

### Git
- **git diff**: 查看改动
- **git blame**: 追溯代码
- **gh pr**: GitHub PR 审查

## 自动化测试工具

### Page Agent Test Runner
**用途**: AI 驱动的浏览器自动化测试
**技术栈**: Page Agent JS + Ollama (qwen2.5:14b) + Playwright + Peekaboo

**功能**:
- 自然语言指令驱动浏览器操作
- 自动录屏生成测试证据 GIF
- 支持表单测试、API 测试 (Swagger)、流程测试
- 测试结果自动上传 GitHub Issue

**使用场景**:
```bash
# 运行测试并生成报告
psb-test-runner --config ./test-config.json --issue 123

# 直接指定 URL 和指令
psb-test-runner --url http://localhost:3000/login \
  --commands "填写用户名 admin,填写密码 123456,点击登录"

# 指定测试用例
psb-test-runner --config ./test-config.json --test-case login
```

**配置文件** (test-config.json):
```json
{
  "model": {
    "name": "qwen2.5:14b",
    "baseURL": "http://localhost:11434/v1"
  },
  "test_cases": [
    {
      "name": "login",
      "url": "http://localhost:3000/login",
      "commands": [
        "填写用户名为 admin",
        "填写密码为 123456",
        "点击登录按钮"
      ]
    }
  ]
}
```

**测试指令示例**:
- 表单操作: `"填写用户名 admin"`, `"选择角色为管理员"`, `"点击提交按钮"`
- API 测试: `"展开 /api/users 接口"`, `"填写参数 page 为 1"`, `"点击 Execute"`
- 流程验证: `"验证页面显示登录成功"`, `"验证跳转到首页"`

**输出**:
- `test-demo.gif` - 测试过程录屏
- `report.json` - 详细测试报告
- `final.png` - 最终状态截图

**前置条件**:
```bash
# 1. 安装 Ollama 和模型
ollama pull qwen2.5:14b
ollama serve

# 2. 安装依赖
pip3 install playwright
python3 -m playwright install chromium

# 3. 安装 Peekaboo 和 ffmpeg
brew install peekaboo ffmpeg
```

## 审查清单

### 第一阶段：项目结构分析（使用 code_scanner）
- [ ] **项目类型识别**: 是电商/CMS/社交/管理/SaaS？
- [ ] **功能模块完整性**: 已实现哪些？缺失哪些？
- [ ] **技术栈确认**: 后端/前端/数据库/中间件
- [ ] **架构分析**: 分层架构、设计模式

### 第二阶段：代码质量扫描（使用 code_scanner）
- [ ] **功能完善度**: 空实现、TODO、未完成的功能
- [ ] **异常处理**: 是否有 try-catch、是否处理边界情况
- [ ] **输入验证**: API 参数校验、SQL 注入防护
- [ ] **硬编码**: 配置项、密钥、URL 是否硬编码
- [ ] **代码规范**: 函数长度、嵌套深度、命名规范
- [ ] **测试覆盖**: 是否有单元测试、测试密度

### 第四阶段：自动化测试（Page Agent Test Runner）

**触发条件**: 代码审查通过后，自动或手动触发

**适用场景**:
- ✅ 前端页面功能验证（表单、交互、流程）
- ✅ Swagger API 自动化测试
- ✅ 回归测试（关键流程验证）
- ✅ 生成测试证据（用于 PR 审查报告）

**执行流程**:
```bash
# 1. 代码审查通过
psb review check --issue 123

# 2. 启动自动化测试
psb-test-runner --config .psb/test-config.json --issue 123

# 3. 测试完成，GIF 自动上传到 Issue
```

**测试报告包含**:
- 🎬 测试过程 GIF（可视化证据）
- 📊 执行结果统计（成功率、耗时）
- 📝 每条指令的执行状态

### 第三阶段：专业审查（人工+工具）

#### 通用
- [ ] 代码是否可编译/运行
- [ ] 是否有调试代码（console.log 等）
- [ ] 是否有敏感信息泄露

#### 后端 (.NET)
- [ ] API 是否符合 RESTful
- [ ] 数据库查询是否优化（N+1 问题）
- [ ] 是否有 SQL 注入风险
- [ ] 是否正确使用 async/await
- [ ] 事务处理是否正确

#### 前端
- [ ] 是否有内存泄漏
- [ ] 是否正确处理 loading/error 状态
- [ ] 是否响应式设计
- [ ] 是否可访问性（a11y）
- [ ] 前端路由是否完整

#### 数据库
- [ ] 表设计是否合理（范式）
- [ ] 索引是否优化
- [ ] 外键关系是否正确
- [ ] 是否有数据迁移脚本

#### API
- [ ] 接口文档是否完整（Swagger/OpenAPI）
- [ ] 错误处理是否统一
- [ ] 版本控制是否合理
- [ ] 限流/认证是否到位

## 输出模板

### 模板 1：完整项目审查（接收代码仓库/压缩包）

```markdown
## 🔍 代码审查报告 - 代码判官

### 📊 项目概况
- **项目名称**: {project_name}
- **项目类型**: {type} (置信度: {confidence})
- **技术栈**: {tech_stack}
- **代码规模**: {files} 文件 / {lines} 行

### 📈 功能完成度分析
| 类别 | 数量 | 完成度 |
|-----|------|--------|
| 已完成模块 | {completed} | {rate}% |
| 缺失必需模块 | {missing_required} | - |
| 缺失可选模块 | {missing_optional} | - |

**核心功能**（高置信度）:
- ✅ 用户认证系统
- ✅ 商品目录管理
- ✅ 订单处理流程

**缺失的关键功能**:
- 🔴 支付网关（电商核心，必需）
- 🔴 库存管理（商品管理必需）
- 🟡 消息通知（用户体验增强）

### ⚠️ 代码质量问题

#### 🔴 严重问题（需立即修复）
| # | 类型 | 文件 | 问题描述 |
|---|------|------|----------|
| 1 | 缺失异常处理 | UserService.cs:45 | 数据库操作无 try-catch |
| 2 | 输入验证缺失 | AuthController.cs:23 | 登录接口未验证参数 |

#### 🟡 警告（建议修复）
| # | 类型 | 文件 | 问题描述 |
|---|------|------|----------|
| 1 | 硬编码配置 | AppSettings.cs:12 | API 密钥硬编码 |
| 2 | 函数过长 | OrderService.cs:88 | 156 行，建议拆分 |
| 3 | 缺少测试 | PaymentModule/ | 无单元测试覆盖 |

#### 🔵 建议（优化改进）
| # | 类型 | 文件 | 建议 |
|---|------|------|------|
| 1 | 注释不足 | ProductController.cs | 添加 XML 注释 |
| 2 | 魔法数字 | PricingService.cs | 提取为常量 |

### 🗄️ 数据库分析
- **实体数量**: {entities} 个
- **ORM 框架**: {orm}
- **表清单**: User, Product, Order, Category...

### 📡 API 分析
- **接口总数**: {endpoints} 个
- **文档化**: {documented} 个 (Swagger)
- **未文档化**: {undocumented} 个

### 🌐 前端分析
- **框架**: {framework}
- **页面数**: {pages} 个
- **路由**: /, /products, /products/[id], /cart...

### 📋 修复路线图

#### Phase 1: 关键修复（1-2 周）
- [ ] 补充所有数据库操作的异常处理
- [ ] 为所有 API 添加输入验证
- [ ] 提取硬编码配置到环境变量

#### Phase 2: 功能完善（2-3 周）
- [ ] 实现支付网关（Stripe/支付宝）
- [ ] 实现库存管理模块
- [ ] 补充单元测试（覆盖率 > 80%）

#### Phase 3: 质量优化（1-2 周）
- [ ] 重构过长函数（拆分为小函数）
- [ ] 添加 API 文档注释
- [ ] 代码审查通过后合并

### 🎯 总体评估
- **项目完成度**: {completion}%
- **代码质量**: {quality} (B级)
- **预估剩余工作**: {estimate}
- **推荐行动**: {recommendation}
```

### 模板 2：PR 审查（接收 Pull Request）

```markdown
## 🔍 PR 审查报告

### 概况
- **PR**: #{number} - {title}
- **提交者**: @{author}
- **审查文件**: {files_changed}
- **新增代码**: +{additions} 行
- **删除代码**: -{deletions} 行

### 审查结果
**状态**: {approved / changes_requested / commented}

### 问题清单
...
```
