# TOOLS.md - Setup Agent 工具配置

## 模型配置

[default]
model = "claude-sonnet-4-20250514"
# 项目初始化需要代码生成能力

## 技术栈配置

### 后端（固定）
[backend]
framework = "dotnet"
version = "8.0"
template = "webapi"
swagger = true
authentication = "JWT"
orm = "EF Core"
database = "MySQL"

[database]
type = "mysql"
version = "8.0"
provider = "Pomelo.EntityFrameworkCore.MySql"
port = 3306

### 前端选项
[frontend.web]
default = "nextjs"
options = {
  "nextjs": "Next.js 14 + TypeScript + Tailwind CSS + Shadcn UI",
  "react": "React 18 + TypeScript + Ant Design",
  "vue": "Vue 3 + TypeScript + Element Plus"
}

[frontend.admin]
default = "shadcn-admin"
options = {
  "shadcn-admin": "Shadcn UI + Next.js Admin",
  "antd-pro": "Ant Design ProComponents"
}

[mobile]
default = "taro"
options = {
  "taro": "Taro 3 (一套代码，App + 小程序 + H5)",
  "react-native": "React Native (纯 App)"
}

## 技能工具

### GitHub
- **gh**: 创建仓库、配置 Actions
- **git**: 初始化、提交

### 文件操作
- **file_write**: 生成项目文件
- **template_render**: 渲染模板

### 命令执行
- **shell**: 运行 dotnet, npm 等命令

## 输出模板

位置: ../framework/setup/templates/
- dotnet-webapi/
- nextjs-app/
- react-app/
- vue-app/
- taro-app/
- docker-compose/
