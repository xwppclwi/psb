"""
代码判官连接器

处理代码审查任务
"""

from pathlib import Path
from typing import Dict, Any, List
import json

from .base_connector import BaseConnector, AgentTask, AgentResult


class ReviewerConnector(BaseConnector):
    """代码判官连接器"""

    def __init__(self):
        super().__init__("reviewer")

    def prepare_task(self, task: AgentTask) -> AgentTask:
        """准备代码审查任务"""
        inputs = task.inputs

        project_path = inputs.get('project_path', '')

        # 确定审查范围
        backend_path = inputs.get('backend_path') or str(Path(project_path) / "backend")
        frontend_path = inputs.get('frontend_path') or str(Path(project_path) / "frontend")

        # 添加任务指令
        inputs['instructions'] = f"""
【代码判官任务】

模块: {task.module_id or 'all'}

请完成：
1. 运行代码扫描: python3 /Users/luchen/psb-framework/bin/code_scanner.py {project_path}
2. 审查代码质量
3. 生成 review_report.md
4. 给出评分 (1-10分)

后端代码: {backend_path}
前端代码: {frontend_path}

输出位置: {project_path}/review_report.md

完成后执行: echo completed > .done
并将评分和摘要写入 .task_outputs.json
"""
        task.inputs = inputs
        return task

    def process_result(self, task: AgentTask) -> AgentResult:
        """处理审查结果"""
        worktree_path = Path(task.worktree_path)
        project_path = Path(task.inputs.get('project_path', ''))

        outputs = self.read_outputs(worktree_path)
        issues = []

        # 检查review_report.md
        review_report = project_path / "review_report.md"
        if review_report.exists():
            outputs['review_report'] = str(review_report)
        else:
            issues.append("未生成审查报告")

        # 获取评分
        score = outputs.get('review_score', 0)
        if isinstance(score, str):
            try:
                score = float(score)
            except:
                score = 0

        # 评分>=7算通过
        success = score >= 7

        return AgentResult(
            success=success,
            outputs=outputs,
            review_score=score,
            issues=issues
        )

    def create_review_task(
        self,
        project_id: str,
        module_id: str,
        project_path: str,
        backend_path: str = None,
        frontend_path: str = None
    ) -> AgentTask:
        """创建代码审查任务"""
        return AgentTask(
            task_id=f"{project_id}_review_{module_id or 'all'}",
            agent_type="reviewer",
            project_id=project_id,
            module_id=module_id or '',
            inputs={
                'project_path': project_path,
                'backend_path': backend_path or str(Path(project_path) / "backend"),
                'frontend_path': frontend_path or str(Path(project_path) / "frontend"),
            }
        )

    def can_auto_fix(self, result: AgentResult) -> bool:
        """判断是否可自动修复"""
        # 如果评分在5-7之间，可以尝试自动修复
        return 5 <= result.review_score < 7

    def generate_fix_instructions(self, result: AgentResult) -> str:
        """生成修复指令"""
        instructions = "【自动修复指令】\n\n"

        for issue in result.issues:
            instructions += f"- {issue}\n"

        instructions += "\n请根据审查报告修复上述问题。\n"

        return instructions
