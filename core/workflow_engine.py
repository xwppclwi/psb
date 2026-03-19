"""
工作流引擎

实现Plan-Setup-Build工作流
"""

import subprocess
import asyncio
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass

from .project_manager import ProjectManager
from .state_manager import StateManager, ModuleState, ProjectState


@dataclass
class BatchResult:
    """批次执行结果"""
    batch_num: int
    completed: List[str]
    failed: List[str]
    results: Dict[str, Any]


class WorkflowEngine:
    """工作流引擎"""
    
    def __init__(self):
        self.project_manager = ProjectManager()
        self.state_manager = StateManager()
        self.max_parallel = 3
        self.on_progress: Optional[Callable] = None
    
    def start_plan(self, project_id: str):
        """开始Plan阶段"""
        self.state_manager.update_project_state(project_id, ProjectState.PLANNING)
        print(f"\n🎯 进入Plan阶段: 需求分析与规划")
    
    def complete_plan(self, project_id: str):
        """完成Plan阶段"""
        self.state_manager.update_project_state(project_id, ProjectState.PLANNED)
        print(f"\n✅ Plan阶段完成: PRD和模块清单已生成")
    
    def start_setup(self, project_id: str):
        """开始Setup阶段"""
        self.state_manager.update_project_state(project_id, ProjectState.SETUP)
        print(f"\n🔧 进入Setup阶段: 自动配置环境")
    
    def start_build(self, project_id: str):
        """开始Build阶段"""
        self.state_manager.update_project_state(project_id, ProjectState.BUILDING)
        print(f"\n🚀 进入Build阶段: 并行开发")
    
    def update_project_state(self, project_id: str, state: ProjectState):
        """更新项目状态"""
        status = self.state_manager.load_project_status(project_id)
        if status:
            status.state = state.value
            self.state_manager.save_project_status(status)
    
    async def run_build(self, project_id: str) -> List[BatchResult]:
        """
        运行Build阶段（并行开发）
        
        流程：
        1. 解析模块依赖，分组批次
        2. 逐批次并行执行
        3. 每个模块：开发 -> 三级审查 -> 合并
        """
        self.start_build(project_id)
        
        # 获取所有模块
        status = self.state_manager.load_project_status(project_id)
        if not status:
            print(f"❌ 项目状态不存在: {project_id}")
            return []
        
        modules = list(status.modules.values())
        
        # 构建批次（拓扑排序）
        batches = self._build_batches(modules)
        status.total_batches = len(batches)
        self.state_manager.save_project_status(status)
        
        print(f"\n📋 共 {len(modules)} 个模块，分为 {len(batches)} 个批次")
        
        # 执行各批次
        results = []
        for i, batch in enumerate(batches, 1):
            status.current_batch = i
            self.state_manager.save_project_status(status)
            
            print(f"\n{'='*60}")
            print(f"批次 {i}/{len(batches)}: {len(batch)} 个模块并行")
            print(f"{'='*60}")
            
            # 并行执行批次
            result = await self._run_batch(project_id, i, batch)
            results.append(result)
            
            # 报告进度
            if self.on_progress:
                self.on_progress("batch_complete", {
                    "batch": i,
                    "completed": len(result.completed),
                    "failed": len(result.failed)
                })
        
        # 完成
        self.state_manager.update_project_state(project_id, ProjectState.COMPLETED)
        
        # 最终报告
        self._print_final_report(results)
        
        return results
    
    def _build_batches(self, modules: List[Any]) -> List[List[Any]]:
        """构建执行批次（拓扑排序）"""
        batches = []
        completed = set()
        remaining = {m.id: m for m in modules}
        
        while remaining:
            # 找出当前可以执行的模块（依赖已完成）
            ready = []
            for module in remaining.values():
                deps_satisfied = all(
                    dep in completed 
                    for dep in module.dependencies
                )
                if deps_satisfied:
                    ready.append(module)
            
            if not ready:
                # 有循环依赖或错误
                print("⚠️ 警告：存在未解决的依赖")
                ready = list(remaining.values())
            
            batches.append(ready)
            for module in ready:
                completed.add(module.id)
                del remaining[module.id]
        
        return batches
    
    async def _run_batch(self, project_id: str, batch_num: int, modules: List[Any]) -> BatchResult:
        """执行单个批次"""
        tasks = []
        for module in modules:
            task = self._execute_module(project_id, module)
            tasks.append(task)
        
        # 并行执行，限制并发数
        semaphore = asyncio.Semaphore(self.max_parallel)
        
        async def run_with_limit(task, module):
            async with semaphore:
                return await task
        
        results = await asyncio.gather(*[
            run_with_limit(task, module) 
            for task, module in zip(tasks, modules)
        ])
        
        # 汇总结果
        completed = []
        failed = []
        result_dict = {}
        
        for module, result in zip(modules, results):
            result_dict[module.id] = result
            if result.get("success"):
                completed.append(module.id)
            else:
                failed.append(module.id)
        
        return BatchResult(
            batch_num=batch_num,
            completed=completed,
            failed=failed,
            results=result_dict
        )
    
    async def _execute_module(self, project_id: str, module: Any) -> Dict[str, Any]:
        """执行单个模块（开发+三级审查）"""
        print(f"\n▶️ 开始: {module.name} ({module.id})")
        
        # 更新状态：开发中
        self.state_manager.update_module_state(
            project_id, module.id, ModuleState.IN_PROGRESS
        )
        
        # Step 1: 创建worktree
        worktree_path = await self._create_worktree(project_id, module)
        if not worktree_path:
            return {"success": False, "error": "创建worktree失败"}
        
        # Step 2: Dispatch Implementer Subagent
        implement_result = await self._dispatch_implementer(project_id, module, worktree_path)
        if not implement_result.get("success"):
            return implement_result
        
        # Step 3: Level 1 - Spec Reviewer
        self.state_manager.update_module_state(
            project_id, module.id, ModuleState.SPEC_REVIEW
        )
        spec_result = await self._dispatch_spec_reviewer(project_id, module, worktree_path)
        if not spec_result.get("passed"):
            # 修复并重新审查
            await self._fix_and_retry(project_id, module, worktree_path, "spec")
        
        # Step 4: Level 2 - Quality Reviewer
        self.state_manager.update_module_state(
            project_id, module.id, ModuleState.QUALITY_REVIEW
        )
        quality_result = await self._dispatch_quality_reviewer(project_id, module, worktree_path)
        if quality_result.get("score", 0) < 7:
            await self._fix_and_retry(project_id, module, worktree_path, "quality")
        
        # Step 5: Level 3 - Page Agent Tester（仅前端）
        if module.type == "frontend":
            self.state_manager.update_module_state(
                project_id, module.id, ModuleState.TESTING
            )
            test_result = await self._run_page_agent_test(project_id, module, worktree_path)
            if test_result.get("success_rate", 0) < 0.8:
                await self._fix_and_retry(project_id, module, worktree_path, "test")
        
        # Step 6: 合并到main
        merge_result = await self._merge_to_main(project_id, module, worktree_path)
        
        # 更新状态：完成
        self.state_manager.update_module_state(
            project_id, module.id, ModuleState.COMPLETED,
            review_score=quality_result.get("score", 0),
            test_pass_rate=test_result.get("success_rate", 1.0) if module.type == "frontend" else 1.0
        )
        
        print(f"✅ 完成: {module.name}")
        
        return {
            "success": True,
            "module_id": module.id,
            "quality_score": quality_result.get("score", 0),
            "test_pass_rate": test_result.get("success_rate", 1.0) if module.type == "frontend" else 1.0
        }
    
    async def _create_worktree(self, project_id: str, module: Any) -> Optional[Path]:
        """创建git worktree"""
        # 简化实现，实际应调用git命令
        project = self.project_manager.get(project_id)
        if not project:
            return None
        
        worktree_path = Path(project.path) / "worktrees" / module.id
        worktree_path.mkdir(parents=True, exist_ok=True)
        
        # TODO: 执行 git worktree add
        
        return worktree_path
    
    async def _dispatch_implementer(self, project_id: str, module: Any, worktree_path: Path) -> Dict:
        """分派实现者Subagent"""
        # TODO: 实现subagent调用
        print(f"   👨‍💻 Implementer开发中...")
        return {"success": True}
    
    async def _dispatch_spec_reviewer(self, project_id: str, module: Any, worktree_path: Path) -> Dict:
        """分派规范审查者"""
        print(f"   🔍 Spec Reviewer审查中...")
        return {"passed": True}
    
    async def _dispatch_quality_reviewer(self, project_id: str, module: Any, worktree_path: Path) -> Dict:
        """分派质量审查者"""
        print(f"   🔍 Quality Reviewer审查中...")
        return {"score": 8.5}
    
    async def _run_page_agent_test(self, project_id: str, module: Any, worktree_path: Path) -> Dict:
        """运行Page Agent测试"""
        print(f"   🌐 Page Agent测试中...")
        return {"success_rate": 0.85}
    
    async def _fix_and_retry(self, project_id: str, module: Any, worktree_path: Path, review_type: str):
        """修复并重试"""
        print(f"   🔧 修复{review_type}问题...")
        # TODO: 实现修复逻辑
        pass
    
    async def _merge_to_main(self, project_id: str, module: Any, worktree_path: Path) -> Dict:
        """合并到main分支"""
        print(f"   🔀 合并到main...")
        return {"success": True}
    
    def _print_final_report(self, results: List[BatchResult]):
        """打印最终报告"""
        print(f"\n{'='*60}")
        print("📊 Build阶段完成报告")
        print(f"{'='*60}")
        
        total_completed = sum(len(r.completed) for r in results)
        total_failed = sum(len(r.failed) for r in results)
        
        print(f"✅ 成功: {total_completed}")
        print(f"❌ 失败: {total_failed}")
        
        for result in results:
            print(f"\n批次 {result.batch_num}:")
            for module_id in result.completed:
                info = result.results.get(module_id, {})
                print(f"  ✅ {module_id} (质量: {info.get('quality_score', 0)}/10)")
            for module_id in result.failed:
                print(f"  ❌ {module_id}")
