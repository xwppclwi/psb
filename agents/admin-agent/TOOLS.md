# TOOLS.md - Admin Agent 工具配置

## 模型配置

[default]
model = "claude-sonnet-4-20250514"

## 技术栈

### Ant Design Pro (推荐)
[antd-pro]
version = "5.x"
features = ["pro-components", "pro-layout", "umi", "dva"]
use_case = "复杂后台、数据密集型"

### Shadcn Admin
[shadcn-admin]
base = "nextjs"
ui = "shadcn"
use_case = "轻量后台、快速搭建"

## 技能工具

### Umi (Ant Design Pro)
- **umi**: 企业级 React 框架
- **umi ui**: 可视化配置

### ProComponents
- **ProTable**: 高级表格
- **ProForm**: 高级表单
- **ProLayout**: 页面布局
- **ProDescriptions**: 详情展示

## 常用命令

```bash
# Ant Design Pro
npx create-umi my-app
# 选择: Pro V5

# Shadcn Admin (基于 Next.js)
npx create-next-app@latest admin --typescript --tailwind --eslint
npx shadcn-ui@latest init
```

## 项目结构

```
admin/
├── config/             # Umi 配置
├── src/
│   ├── components/     # 业务组件
│   ├── pages/          # 页面
│   ├── models/         # Dva models
│   ├── services/       # API 服务
│   ├── utils/          # 工具函数
│   ├── locales/        # 国际化
│   └── access.ts       # 权限配置
└── package.json
```
