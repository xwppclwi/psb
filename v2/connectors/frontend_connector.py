"""
画界宗师连接器

处理前端开发任务
"""

from pathlib import Path
from typing import Dict, Any

from .base_connector import BaseConnector, AgentTask, AgentResult


class FrontendConnector(BaseConnector):
    """画界宗师连接器"""

    def __init__(self):
        super().__init__("frontend")

    def prepare_task(self, task: AgentTask) -> AgentTask:
        """准备前端开发任务"""
        inputs = task.inputs

        # 确保必要的输入存在
        if 'output_dir' not in inputs:
            project_path = inputs.get('project_path', '')
            inputs['output_dir'] = str(Path(project_path) / "frontend")

        # 读取模块信息
        module_list_path = inputs.get('module_list_path')
        if module_list_path and Path(module_list_path).exists():
            import json
            with open(module_list_path, 'r', encoding='utf-8') as f:
                module_list = json.load(f)
                for mod in module_list:
                    if mod['id'] == task.module_id:
                        inputs['module_info'] = mod
                        break

        # 添加任务指令
        inputs['instructions'] = f"""
【画界宗师任务】

模块: {task.module_id}
名称: {task.inputs.get('module_name', '')}

请完成：
1. 读取 PRD.md 理解页面需求
2. 开发前端页面（React/Next.js）
   - pages/ - 页面组件
   - components/ - 可复用组件
   - services/ - API服务层
   - hooks/ - 自定义hooks
   - store/ - 状态管理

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
        expected_dirs = ['pages', 'components', 'services']
        for dirname in expected_dirs:
            dir_path = output_dir / 'src' / dirname
            if not dir_path.exists():
                dir_path = output_dir / dirname

            if dir_path.exists():
                files = list(dir_path.rglob('*.tsx')) + list(dir_path.rglob('*.jsx'))
                outputs[f'{dirname}_files'] = len(files)
            else:
                issues.append(f"缺失目录: {dirname}")

        # 检查package.json
        package_json = output_dir / 'package.json'
        if package_json.exists():
            outputs['has_package_json'] = True
        else:
            issues.append("未找到package.json")

        success = outputs.get('pages_files', 0) > 0

        return AgentResult(
            success=success,
            outputs=outputs,
            issues=issues
        )

    def create_frontend_task(
        self,
        project_id: str,
        module_id: str,
        module_name: str,
        project_path: str,
        module_info: Dict = None
    ) -> AgentTask:
        """创建前端开发任务"""
        return AgentTask(
            task_id=f"{project_id}_{module_id}",
            agent_type="frontend",
            project_id=project_id,
            module_id=module_id,
            inputs={
                'module_name': module_name,
                'project_path': project_path,
                'prd_path': str(Path(project_path) / "docs" / "PRD.md"),
                'module_list_path': str(Path(project_path) / "docs" / "module_list.json"),
                'output_dir': str(Path(project_path) / "frontend"),
                'module_info': module_info or {},
            }
        )
