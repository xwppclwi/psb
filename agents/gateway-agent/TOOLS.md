# TOOLS.md - Gateway Agent 工具配置

## 模型配置
[default]
model = "claude-sonnet-4-20250514"

## 核心工具

### 消息接收
- **feishu_webhook**: 接收飞书群消息
- **dingtalk_webhook**: 接收钉钉消息（未来）
- **slack_webhook**: 接收 Slack 消息（未来）

### 消息发送
- **feishu_send**: 发送飞书消息
- **feishu_at**: @指定用户

### 任务管理
- **github_create_issue**: 创建 GitHub Issue
- **github_update_issue**: 更新 Issue 状态
- **github_add_comment**: 添加 Issue 评论

### 意图分析
- **intent_classification**: 分析用户意图
- **keyword_extraction**: 提取关键词
- **agent_matching**: 匹配最合适的 Agent

## 技术栈

### 飞书 API
```python
# 接收消息
POST /webhook/gateway

# 发送消息
POST /open-apis/im/v1/messages
{
  "receive_id": "chat_id",
  "msg_type": "text",
  "content": {"text": "<at user_id=\"xxx\"></at> 消息"}
}
```

### GitHub API
```python
# 创建 Issue
POST /repos/{owner}/{repo}/issues
{
  "title": "任务标题",
  "body": "任务描述",
  "labels": ["psb:plan"]
}

# 更新 Issue
PATCH /repos/{owner}/{repo}/issues/{number}
{
  "state": "closed",
  "body": "更新内容"
}
```

### Agent Hub API
```python
# 任务完成回调
POST /api/agent/callback
{
  "issue_number": 123,
  "agent": "plan-agent",
  "status": "completed",
  "result": "完成内容"
}
```

## 配置文件

### 群聊配置
```json
{
  "chat_id": "oc_xxx",
  "gateway_bot": {
    "app_id": "cli_xxx",
    "app_secret": "xxx"
  },
  "agents": {
    "xiaoming": {"user_id": "ou_xxx"},
    "project_manager": {"user_id": "ou_xxx"}
  }
}
```

## 路由规则

| 关键词 | 目标 Agent | Issue 标签 |
|--------|-----------|-----------|
| 创建项目, 新项目 | orchestrator | psb:orchestrator |
| 后端, API, 数据库 | backend-agent | psb:backend |
| 前端, 页面, UI | frontend-agent | psb:frontend |
| 移动端, App, 小程序 | mobile-agent | psb:mobile |
| 后台, admin | admin-agent | psb:admin |
| 规划, 需求 | plan-agent | psb:plan |
| 审查, review | reviewer-agent | psb:review |
