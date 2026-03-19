# PSB Framework V2

多Agent项目开发框架 - 全新实现

## 核心特性

- **git worktree + subprocess**: 真正的多Agent并行开发
- **项目注册中心**: 多项目管理，自动保存/恢复
- **任务调度器**: 智能解析模块依赖，自动分配可并行任务
- **状态管理**: 实时跟踪所有Agent状态，支持失败重试
- **GitHub集成**: 自动创建Issues，关联PR

## 架构图

```
┌─────────────────────────────────────────────────────────────┐
│                      PSB Framework V2                        │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │   军师        │  │  逻辑鬼才     │  │  画界宗师     │      │
│  │  (plan)      │  │  (backend)   │  │  (frontend)  │      │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘      │
│         │                  │                  │              │
│         └──────────────────┼──────────────────┘              │
│                            ▼                                 │
│              ┌─────────────────────────────┐                 │
│              │      Orchestrator           │                 │
│              │      (总舵主核心)            │                 │
│              └─────────────────────────────┘                 │
│                            │                                 │
│         ┌──────────────────┼──────────────────┐              │
│         ▼                  ▼                  ▼              │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐        │
│  │ Project     │   │ Task        │   │ State       │        │
│  │ Registry    │   │ Scheduler   │   │ Manager     │        │
│  └─────────────┘   └─────────────┘   └─────────────┘        │
│                                                              │
│  ┌─────────────────────────────────────────────┐             │
│  │          Worktree Manager                   │             │
│  │     (git worktree + Ghostty窗口)             │             │
│  └─────────────────────────────────────────────┘             │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## 快速开始

### 1. 创建新项目

```bash
cd /Users/luchen/psb-framework
python3 -m psb.v2.cli.psb create "电商网站" -d "B2C电商平台"
```

### 2. 需求规划

```bash
python3 -m psb.v2.cli.psb plan "电商网站" -r "我要做一个卖衣服的网站..."
```

这会在Ghostty中打开**军师**窗口，军师会生成PRD和模块清单。

### 3. 开发阶段

```bash
python3 -m psb.v2.cli.psb process "电商网站"
```

系统会自动：
- 识别可并行的模块
- 为每个模块创建git worktree
- 在Ghostty中启动对应的Agent

### 4. 查看状态

```bash
python3 -m psb.v2.cli.psb status "电商网站"
```

### 5. 代码审查

```bash
python3 -m psb.v2.cli.psb review "电商网站"
```

## 目录结构

```
psb/v2/
├── core/                       # 核心模块
│   ├── __init__.py
│   ├── orchestrator.py        # 总舵主核心
│   ├── project_registry.py    # 项目注册中心
│   ├── task_scheduler.py      # 任务调度器
│   ├── worktree_manager.py    # git worktree管理
│   └── state_manager.py       # 状态管理
├── connectors/                 # Agent连接器
│   ├── __init__.py
│   ├── base_connector.py      # 连接器基类
│   ├── plan_connector.py      # 军师连接器
│   ├── backend_connector.py   # 逻辑鬼才连接器
│   ├── frontend_connector.py  # 画界宗师连接器
│   └── reviewer_connector.py  # 代码判官连接器
├── cli/                        # CLI入口
│   └── psb.py                 # 命令行工具
├── templates/                  # 文档模板
│   ├── claude.md              # 项目记忆库模板
│   ├── PRD.md                 # PRD模板
│   └── EDD.md                 # EDD模板
└── docs/                       # 文档
```

## 状态流转

```
                    ┌─────────────────────────────────────┐
                    │                                     │
                    ▼                                     │
┌─────────┐    ┌──────────┐    ┌──────────┐    ┌────────┴──┐
│ pending │───▶│developing│───▶│reviewing │───▶│completed  │
└─────────┘    └──────────┘    └──────────┘    └───────────┘
                    │                │
                    │                ▼
                    │           ┌─────────┐
                    └──────────▶│ fixing  │
                                └────┬────┘
                                     │
                                     ▼
                              ┌────────────┐
                              │   failed   │
                              └────────────┘
```

## 配置文件

项目状态保存在: `~/.psb/v2/state/{project_id}.json`

## 测试

```bash
python3 test_v2.py
```

## 版本历史

- v2.0.0 - 初始版本，支持多Agent并行开发

## 许可证

MIT
