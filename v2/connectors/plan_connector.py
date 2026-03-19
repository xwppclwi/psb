"""
军师连接器

处理需求规划阶段的任务
"""

from pathlib import Path
from typing import Dict, Any
from datetime import datetime

from .base_connector import BaseConnector, AgentTask, AgentResult


class PlanConnector(BaseConnector):
    """军师连接器"""

    def __init__(self):
        super().__init__("plan")

    def prepare_task(self, task: AgentTask) -> AgentTask:
        """准备需求规划任务"""
        # 确保必要的输入存在
        inputs = task.inputs

        # 设置默认输出路径
        if 'output_dir' not in inputs:
            project_path = inputs.get('project_path', '')
            inputs['output_dir'] = str(Path(project_path) / "docs")

        # 添加任务指令
        inputs['instructions'] = """
【军师任务】

请完成以下工作：
1. 与用户需求对话，澄清需求
2. 生成 PRD.md（产品需求文档）
3. 生成 EDD.md（工程设计文档）
4. 生成 module_list.json（模块清单）

输出位置: {output_dir}

完成后执行: echo completed > .done
"""
        task.inputs = inputs
        return task

    def process_result(self, task: AgentTask) -> AgentResult:
        """处理规划结果"""
        worktree_path = Path(task.worktree_path)
        output_dir = Path(task.inputs.get('output_dir', ''))

        outputs = {}
        issues = []

        # 检查生成的文件
        expected_files = ['PRD.md', 'EDD.md', 'module_list.json']
        for filename in expected_files:
            file_path = output_dir / filename
            if file_path.exists():
                outputs[filename] = str(file_path)
            else:
                issues.append(f"缺失文件: {filename}")

        # 读取module_list.json
        module_list_path = output_dir / 'module_list.json'
        if module_list_path.exists():
            import json
            with open(module_list_path, 'r', encoding='utf-8') as f:
                module_list = json.load(f)
                outputs['module_count'] = len(module_list)

        success = len(outputs) >= 2  # 至少要有PRD和module_list

        return AgentResult(
            success=success,
            outputs=outputs,
            issues=issues
        )

    def create_quick_plan_task(
        self,
        project_id: str,
        project_name: str,
        requirements: str,
        project_path: str
    ) -> AgentTask:
        """创建快速规划任务"""
        return AgentTask(
            task_id=f"{project_id}_plan",
            agent_type="plan",
            project_id=project_id,
            inputs={
                'project_name': project_name,
                'requirements': requirements,
                'project_path': project_path,
                'output_dir': str(Path(project_path) / "docs"),
                'quick_mode': True,
            }
        )
