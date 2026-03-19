# V2 Tools 目录

此目录包含PSB Framework V2所需的工具脚本。

## 必需的工具

以下工具需要从此目录复制到V2目录下才能完全独立运行：

| 工具 | 来源路径 | 用途 |
|------|----------|------|
| code_scanner.py | ../../../bin/code_scanner.py | 代码扫描分析 |
| local_vision.py | ../../../bin/local_vision.py | 视觉模型分析 |

## 快速复制命令

```bash
cd /Users/luchen/psb-framework

# 复制必需的工具
cp bin/code_scanner.py psb/v2/bin/
cp bin/local_vision.py psb/v2/bin/

echo "✅ 工具复制完成"
```

## 可选工具

以下工具根据需要使用：

| 工具 | 用途 |
|------|------|
| agent_notifier.py | Agent通知系统 |
| code_review_reporter.py | 代码审查报告生成 |

## 当前配置

V2系统的Agent CLAUDE.md目前引用的是框架级别的工具路径：
- `python3 /Users/luchen/psb-framework/bin/code_scanner.py`

如果要使用V2独立的工具，需要修改为：
- `python3 /Users/luchen/psb-framework/psb/v2/bin/code_scanner.py`
