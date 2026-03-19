# PSB Framework V2 项目记忆库

> 本文件由系统自动维护，记录项目关键信息

## 项目信息

- **项目名称**: {project_name}
- **项目ID**: {project_id}
- **创建时间**: {created_at}
- **当前状态**: {status}

## 技术栈

### 后端
- 框架: .NET Core 8.0
- ORM: Entity Framework Core
- 数据库: MySQL 8.0
- 认证: JWT

### 前端
- 框架: Next.js 14 + React 18
- 语言: TypeScript
- UI: Shadcn UI + Tailwind CSS
- 状态: Zustand

## 项目结构

```
{project_path}/
├── docs/
│   ├── PRD.md              # 产品需求文档
│   ├── EDD.md              # 工程设计文档
│   └── module_list.json    # 模块清单
├── backend/                # 后端代码
├── frontend/               # 前端代码
└── .claude/
    └── CLAUDE.md           # 本文件
```

## 开发Agent

| Agent | 角色 | 职责 |
|-------|------|------|
| 军师 | plan | 需求分析、模块规划 |
| 逻辑鬼才 | backend | 后端开发 |
| 画界宗师 | frontend | 前端开发 |
| 代码判官 | reviewer | 代码审查 |

## 重要约定

1. **分支命名**: `agent/{agent_type}/{module_id}`
2. **提交信息**: `feat: 描述`, `fix: 描述`
3. **模块状态**: pending → developing → reviewing → completed

## 快捷键

```bash
# 查看项目状态
psb status "{project_name}"

# 处理可并行模块
psb process "{project_name}"

# 启动代码审查
psb review "{project_name}"
```

## 注意事项

- 每个模块开发完成后需要代码审查
- 审查评分>=7分才算通过
- 工作目录在: `/Users/luchen/psb-framework/worktrees/{project_id}/`
