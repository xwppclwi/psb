"""
逻辑鬼才连接器

处理后端开发任务
"""

from pathlib import Path
from typing import Dict, Any, List

from .base_connector import BaseConnector, AgentTask, AgentResult


class BackendConnector(BaseConnector):
    """逻辑鬼才连接器"""

    def __init__(self):
        super().__init__("backend")

    def prepare_task(self, task: AgentTask) -> AgentTask:
        """准备后端开发任务"""
        inputs = task.inputs

        # 确保必要的输入存在
        if 'output_dir' not in inputs:
            project_path = inputs.get('project_path', '')
            inputs['output_dir'] = str(Path(project_path) / "backend")

        # 读取模块信息（如果有module_list）
        module_list_path = inputs.get('module_list_path')
        if module_list_path and Path(module_list_path).exists():
            import json
            with open(module_list_path, 'r', encoding='utf-8') as f:
                module_list = json.load(f)
                # 找到当前模块
                for mod in module_list:
                    if mod['id'] == task.module_id:
                        inputs['module_info'] = mod
                        break

        # 添加任务指令
        inputs['instructions'] = f"""
【逻辑鬼才任务】

模块: {task.module_id}
名称: {task.inputs.get('module_name', '')}

请完成：
1. 读取 PRD.md 理解需求
2. 开发后端API（标准多层架构）
   - Controllers/ - API控制器
   - Services/ - 业务逻辑层
   - Repositories/ - 数据访问层
   - Models/ - 实体类
   - DTOs/ - 数据传输对象

输出位置: {inputs['output_dir']}

完成后执行: echo completed > .done
"""
        task.inputs = inputs
        return task

    def process_result(self, task: AgentTask) -> AgentResult:
        """处理开发结果"""
        output_dir = Path(task.inputs.get('output_dir', ''))

        outputs = {}
        issues = []

        # 检查生成的目录结构
        expected_dirs = ['Controllers', 'Services', 'Repositories', 'Models']
        for dirname in expected_dirs:
            dir_path = output_dir / dirname
            if dir_path.exists():
                # 统计文件数量
                files = list(dir_path.rglob('*.cs'))
                outputs[f'{dirname}_files'] = len(files)
            else:
                issues.append(f"缺失目录: {dirname}")

        # 检查是否有.csproj文件
        csproj_files = list(output_dir.rglob('*.csproj'))
        if csproj_files:
            outputs['project_files'] = [str(f) for f in csproj_files]
        else:
            issues.append("未找到项目文件(.csproj)")

        success = len(issues) == 0 or outputs.get('Controllers_files', 0) > 0

        return AgentResult(
            success=success,
            outputs=outputs,
            issues=issues
        )

    def create_backend_task(
        self,
        project_id: str,
        module_id: str,
        module_name: str,
        project_path: str,
        module_info: Dict = None
    ) -> AgentTask:
        """创建后端开发任务"""
        return AgentTask(
            task_id=f"{project_id}_{module_id}",
            agent_type="backend",
            project_id=project_id,
            module_id=module_id,
            inputs={
                'module_name': module_name,
                'project_path': project_path,
                'prd_path': str(Path(project_path) / "docs" / "PRD.md"),
                'module_list_path': str(Path(project_path) / "docs" / "module_list.json"),
                'output_dir': str(Path(project_path) / "backend"),
                'module_info': module_info or {},
            }
        )
