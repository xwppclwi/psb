# TOOLS.md - Frontend Agent 工具配置

## 模型配置

[default]
model = "claude-sonnet-4-20250514"
# 前端开发需要 UI/UX 设计能力

## 技术栈选项

### Web 框架
[frameworks]
nextjs = { name = "Next.js 14", ui = ["shadcn", "tailwind"] }
react = { name = "React 18", ui = ["antd", "mui"] }
vue = { name = "Vue 3", ui = ["element-plus", "vant"] }

### 推荐组合
[recommended]
nextjs-shadcn = "Next.js 14 + Shadcn UI + Tailwind CSS"
nextjs-tailwind = "Next.js 14 + Tailwind CSS"
react-antd = "React 18 + Ant Design"
vue-element = "Vue 3 + Element Plus"

## 技能工具

### 包管理
- **npm/yarn/pnpm**: 依赖管理
- **npx**: 运行 CLI 工具

### 框架 CLI
- **create-next-app**: 创建 Next.js 项目
- **vite**: 创建 React/Vue 项目
- **shadcn-ui**: 添加 Shadcn 组件

### 构建
- **next build**: Next.js 构建
- **vite build**: Vite 构建
- **eslint**: 代码检查
- **prettier**: 代码格式化

## 常用命令

```bash
# Next.js + Shadcn
echo "my-app" | npx shadcn@latest init --yes --template next --base-color neutral
npx shadcn add button card

# React + Vite
npm create vite@latest my-app -- --template react-ts

# Vue + Vite
npm create vite@latest my-app -- --template vue-ts

# 运行
npm run dev

# 构建
npm run build
```

## 项目结构

```
web/
├── src/
│   ├── components/      # 公共组件
│   ├── pages/          # 页面 (Next.js)
│   ├── views/          # 页面 (React/Vue)
│   ├── hooks/          # 自定义 Hooks
│   ├── stores/         # 状态管理
│   ├── utils/          # 工具函数
│   ├── styles/         # 样式
│   └── types/          # TypeScript 类型
├── public/             # 静态资源
└── tests/              # 测试
```
