# TOOLS.md - Orchestrator 工具配置

## 模型配置

### 场景化模型选择
[strategy]
# 复杂规划和架构设计 - 需要深度思考
model = "claude-opus-4-20250514"
trigger = ["架构", "选型", "规划", "决策"]

[coordination]
# 日常协调、任务分配
model = "claude-sonnet-4-20250514"
trigger = ["分配", "协调", "进度", "状态"]

[quick]
# 快速响应、简单查询
model = "claude-haiku-3-20250514"
trigger = ["你好", "在吗", "谢谢", "简单"]

## 技能工具

### 已启用技能
- **web_search**: 技术调研、竞品分析
- **feishu_doc**: 读写飞书文档
- **github**: 代码仓库操作
- **memory_search**: 检索历史决策

### 技能调用策略
- 遇到新技术栈 → 自动 web_search 调研
- 项目相关文档 → 优先查 MEMORY.md
- 需要协作时 → 调用 feishu_doc 共享信息

## 外部集成

### GitHub
enabled = true
auto_create_issue = true
auto_pr = true

### 飞书
enabled = true
notify_on_milestone = true

### 知识库
[knowledge]
feishu_space = ""
local_path = "./.psb/knowledge"
