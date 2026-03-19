#!/usr/bin/env python3
"""
PSB Framework V2 - CLI入口

使用方式:
    psb create "项目名称" -d "项目描述"
    psb plan "项目ID" -r "需求描述"
    psb process "项目ID"
    psb status
    psb status "项目ID"
"""

import sys
import os
import argparse
import json

# 添加父目录到路径
sys.path.insert(0, "/Users/luchen/psb-framework")

from psb.v2.core.orchestrator import Orchestrator
from psb.v2.core.project_registry import ProjectRegistry
from psb.v2.core.state_manager import StateManager


def create_project(args):
    """创建新项目"""
    orchestrator = Orchestrator()
    project = orchestrator.create_project(
        name=args.name,
        description=args.description or ""
    )
    print(f"\n项目ID: {project.project_id}")
    return project


def start_planning(args):
    """开始需求规划"""
    orchestrator = Orchestrator()

    # 尝试通过名称查找项目
    project = orchestrator.project_registry.get_project(args.project_id)
    if not project:
        project = orchestrator.project_registry.find_project_by_name(args.project_id)

    if not project:
        print(f"❌ 项目不存在: {args.project_id}")
        return

    # 读取需求
    requirements = args.requirements
    if args.requirements_file:
        with open(args.requirements_file, 'r', encoding='utf-8') as f:
            requirements = f.read()

    # 启动军师
    orchestrator.start_planning(
        project_id=project.project_id,
        requirements=requirements
    )

    print(f"\n✅ 军师已启动，请在Ghostty窗口中与军师对话")
    print(f"完成后执行: psb process {project.project_id}")


def process_project(args):
    """处理项目（开发阶段）"""
    orchestrator = Orchestrator()

    project = orchestrator.project_registry.get_project(args.project_id)
    if not project:
        project = orchestrator.project_registry.find_project_by_name(args.project_id)

    if not project:
        print(f"❌ 项目不存在: {args.project_id}")
        return

    # 加载module_list.json
    module_list_path = os.path.join(project.base_path, "docs", "module_list.json")
    if not os.path.exists(module_list_path):
        print(f"❌ 模块清单不存在: {module_list_path}")
        print("请先执行: psb plan")
        return

    # 加载任务
    orchestrator.task_scheduler.load_module_list(
        project.project_id,
        module_list_path
    )

    # 获取可执行的任务
    ready_tasks = orchestrator.task_scheduler.get_ready_tasks(project.project_id)

    if not ready_tasks:
        print("⏳ 没有就绪的模块（可能依赖未满足或已全部完成）")
        status = orchestrator.get_project_status(project.project_id)
        print(f"\n项目进度: {status.get('progress_percent', 0)}%")
        return

    print(f"\n🚀 启动 {len(ready_tasks)} 个可并行模块:")
    for task in ready_tasks:
        print(f"  - [{task.agent_type}] {task.name} ({task.module_id})")

    # 启动每个模块
    for task in ready_tasks:
        orchestrator.process_module(project.project_id, task.module_id)

    print(f"\n✅ 模块开发已启动，请在Ghostty窗口中查看")
    print(f"完成后执行: psb status {project.project_id}")


def show_status(args):
    """显示项目状态"""
    orchestrator = Orchestrator()

    if args.project_id:
        # 显示特定项目状态
        project = orchestrator.project_registry.get_project(args.project_id)
        if not project:
            project = orchestrator.project_registry.find_project_by_name(args.project_id)

        if not project:
            print(f"❌ 项目不存在: {args.project_id}")
            return

        status = orchestrator.get_project_status(project.project_id)

        print(f"\n{'='*60}")
        print(f"📊 项目: {status.get('name', args.project_id)}")
        print(f"{'='*60}")
        print(f"状态: {status.get('state', 'unknown')}")
        print(f"进度: {status.get('progress_percent', 0)}%")
        print(f"\n模块统计:")
        print(f"  总计: {status.get('total_modules', 0)}")
        print(f"  已完成: {status.get('completed', 0)} ✅")
        print(f"  进行中: {status.get('in_progress', 0)} 🔄")
        print(f"  待开始: {status.get('pending', 0)} ⏳")
        print(f"  失败: {status.get('failed', 0)} ❌")

        # 显示详细模块状态
        state = orchestrator.state_manager.load_project(project.project_id)
        if state and state.modules:
            print(f"\n模块详情:")
            for module_id, module in state.modules.items():
                state_icon = {
                    'completed': '✅',
                    'developing': '🔄',
                    'reviewing': '⚖️',
                    'fixing': '🔧',
                    'failed': '❌',
                    'pending': '⏳',
                }.get(module.state, '❓')
                print(f"  {state_icon} [{module.agent_type}] {module.name} ({module_id})")
                if module.error_message:
                    print(f"     错误: {module.error_message}")

    else:
        # 显示所有项目
        projects = orchestrator.list_projects()

        print(f"\n{'='*60}")
        print(f"📋 所有项目 ({len(projects)}个)")
        print(f"{'='*60}")

        if not projects:
            print("  暂无项目")
            return

        for p in projects:
            print(f"\n  {p.get('name', 'Unknown')} ({p.get('project_id', '')})")
            print(f"    进度: {p.get('progress_percent', 0)}% | "
                  f"{p.get('completed', 0)}/{p.get('total_modules', 0)} 完成 | "
                  f"状态: {p.get('state', 'unknown')}")


def review_project(args):
    """审查项目代码"""
    orchestrator = Orchestrator()

    project = orchestrator.project_registry.get_project(args.project_id)
    if not project:
        project = orchestrator.project_registry.find_project_by_name(args.project_id)

    if not project:
        print(f"❌ 项目不存在: {args.project_id}")
        return

    # 启动代码判官
    if args.module_id:
        orchestrator.start_review(project.project_id, args.module_id)
    else:
        # 审查所有完成的模块
        state = orchestrator.state_manager.load_project(project.project_id)
        if state:
            for module_id, module in state.modules.items():
                if module.state == 'completed':
                    orchestrator.start_review(project.project_id, module_id)

    print(f"\n✅ 代码判官已启动，请在Ghostty窗口中查看")


def merge_module(args):
    """合并模块代码"""
    orchestrator = Orchestrator()

    project = orchestrator.project_registry.get_project(args.project_id)
    if not project:
        print(f"❌ 项目不存在: {args.project_id}")
        return

    success = orchestrator.merge_module(
        project.project_id,
        args.module_id,
        args.agent_type
    )

    if success:
        print(f"✅ 模块 {args.module_id} 已合并")
    else:
        print(f"❌ 合并失败")


def delete_project(args):
    """删除项目"""
    registry = ProjectRegistry()
    success = registry.delete_project(args.project_id, force=args.force)
    if success:
        print(f"✅ 项目已删除: {args.project_id}")


def main():
    parser = argparse.ArgumentParser(
        description="PSB Framework V2 - 多Agent项目开发框架",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 创建新项目
  psb create "电商网站" -d "B2C电商平台"

  # 需求规划
  psb plan "电商网站" -r "我要做一个卖衣服的网站..."

  # 开发阶段
  psb process "电商网站"

  # 查看状态
  psb status "电商网站"
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='可用命令')

    # create 命令
    create_parser = subparsers.add_parser('create', help='创建新项目')
    create_parser.add_argument('name', help='项目名称')
    create_parser.add_argument('-d', '--description', help='项目描述')
    create_parser.set_defaults(func=create_project)

    # plan 命令
    plan_parser = subparsers.add_parser('plan', help='开始需求规划')
    plan_parser.add_argument('project_id', help='项目ID或名称')
    plan_parser.add_argument('-r', '--requirements', help='需求描述')
    plan_parser.add_argument('-f', '--requirements-file', help='需求文件路径')
    plan_parser.set_defaults(func=start_planning)

    # process 命令
    process_parser = subparsers.add_parser('process', help='处理项目（开发阶段）')
    process_parser.add_argument('project_id', help='项目ID或名称')
    process_parser.set_defaults(func=process_project)

    # status 命令
    status_parser = subparsers.add_parser('status', help='查看项目状态')
    status_parser.add_argument('project_id', nargs='?', help='项目ID或名称（可选）')
    status_parser.set_defaults(func=show_status)

    # review 命令
    review_parser = subparsers.add_parser('review', help='代码审查')
    review_parser.add_argument('project_id', help='项目ID或名称')
    review_parser.add_argument('-m', '--module-id', help='模块ID')
    review_parser.set_defaults(func=review_project)

    # merge 命令
    merge_parser = subparsers.add_parser('merge', help='合并模块代码')
    merge_parser.add_argument('project_id', help='项目ID或名称')
    merge_parser.add_argument('module_id', help='模块ID')
    merge_parser.add_argument('agent_type', help='Agent类型 (backend/frontend)')
    merge_parser.set_defaults(func=merge_module)

    # delete 命令
    delete_parser = subparsers.add_parser('delete', help='删除项目')
    delete_parser.add_argument('project_id', help='项目ID')
    delete_parser.add_argument('-f', '--force', action='store_true', help='强制删除')
    delete_parser.set_defaults(func=delete_project)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    args.func(args)


if __name__ == '__main__':
    main()
