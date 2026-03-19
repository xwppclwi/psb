#!/usr/bin/env python3
"""
Local Vision Model - 本地多模态模型接口
支持 Ollama 本地部署的视觉模型

推荐模型:
- qwen2vl:7b (中文友好)
- llama3.2-vision:11b (英文场景)
- llava:7b (轻量快速)
"""

import os
import base64
import json
import requests
from pathlib import Path
from typing import Optional, List, Union


class LocalVisionModel:
    """本地视觉模型封装"""
    
    # 推荐的模型配置
    MODELS = {
        'qwen3vl': {
            'name': 'qwen3-vl:8b',
            'description': '阿里 Qwen3-VL 8B，最新版本，中文最强',
            'memory_gb': 8,
            'best_for': '中文场景、流程图理解、文档分析、复杂图像'
        },
        'qwen2vl': {
            'name': 'qwen2vl:7b',
            'description': '阿里 Qwen2-VL 7B，经典版本',
            'memory_gb': 6,
            'best_for': '中文场景、流程图理解、文档分析'
        },
        'llama3.2-vision': {
            'name': 'llama3.2-vision:11b',
            'description': 'Meta Llama 3.2 Vision',
            'memory_gb': 10,
            'best_for': '英文场景、通用图像理解'
        },
        'llava': {
            'name': 'llava:7b',
            'description': 'Llava 轻量版',
            'memory_gb': 5,
            'best_for': '快速响应、简单图像'
        },
        'moondream': {
            'name': 'moondream:latest',
            'description': 'Moondream 超轻量',
            'memory_gb': 2,
            'best_for': '边缘设备、实时场景'
        }
    }
    
    def __init__(self, model_name: str = 'qwen3-vl:8b', 
                 ollama_url: str = 'http://localhost:11434'):
        """
        初始化本地视觉模型
        
        Args:
            model_name: Ollama 模型名
            ollama_url: Ollama API 地址
        """
        self.model_name = model_name
        self.ollama_url = ollama_url
        self._check_ollama()
    
    def _check_ollama(self):
        """检查 Ollama 服务状态"""
        try:
            resp = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            if resp.status_code == 200:
                models = [m['name'] for m in resp.json().get('models', [])]
                if self.model_name not in models:
                    print(f"⚠️ 模型 {self.model_name} 未找到")
                    print(f"💡 请先运行: ollama pull {self.model_name}")
            else:
                print(f"⚠️ Ollama 服务异常: {resp.status_code}")
        except requests.exceptions.ConnectionError:
            print(f"❌ 无法连接 Ollama 服务")
            print(f"💡 请先启动 Ollama: ollama serve")
            print(f"   或安装: brew install ollama")
    
    @classmethod
    def get_model_info(cls, model_key: str = None) -> dict:
        """获取模型信息"""
        if model_key:
            return cls.MODELS.get(model_key)
        return cls.MODELS
    
    @classmethod
    def recommend_for_mac(cls, memory_gb: int = 24) -> List[dict]:
        """根据内存推荐模型"""
        recommendations = []
        # 按推荐优先级排序
        priority_order = ['qwen3vl', 'qwen2vl', 'llama3.2-vision', 'llava', 'moondream']
        
        for key in priority_order:
            info = cls.MODELS.get(key)
            if info and info['memory_gb'] <= memory_gb * 0.8:  # 留 20% 余量
                recommendations.append({
                    'key': key,
                    **info,
                    'feasible': True
                })
        return recommendations
    
    def analyze_image(self, image_path: Union[str, Path], 
                      prompt: str = None) -> str:
        """
        分析单张图片
        
        Args:
            image_path: 图片路径
            prompt: 分析提示词
            
        Returns:
            分析结果文本
        """
        image_path = Path(image_path)
        if not image_path.exists():
            return f"❌ 图片不存在: {image_path}"
        
        # 读取图片为 base64
        with open(image_path, 'rb') as f:
            image_base64 = base64.b64encode(f.read()).decode('utf-8')
        
        default_prompts = {
            'flowchart': '这是一张流程图，请描述其中的步骤和决策点，用结构化方式输出',
            'prototype': '这是一个产品原型图或UI设计稿，请描述界面布局、功能模块和用户交互流程',
            'architecture': '这是一张系统架构图，请识别组件、服务和数据流向',
            'screenshot': '这是一个软件截图，请描述界面功能、布局和可能的用户操作流程',
            'general': '请详细描述这张图片的内容，包括文字、图表、布局等关键信息'
        }
        
        prompt = prompt or default_prompts['general']
        
        try:
            resp = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "images": [image_base64],
                    "stream": False
                },
                timeout=120
            )
            
            if resp.status_code == 200:
                result = resp.json()
                return result.get('response', '无响应')
            else:
                return f"❌ 模型调用失败: {resp.status_code}"
                
        except requests.exceptions.Timeout:
            return "❌ 模型响应超时，请重试"
        except Exception as e:
            return f"❌ 分析失败: {e}"
    
    def analyze_flowchart(self, image_path: Union[str, Path]) -> dict:
        """
        专门分析流程图
        
        Returns:
            结构化流程信息
        """
        prompt = """分析这张流程图，以 JSON 格式输出：
{
  "title": "流程标题",
  "steps": ["步骤1", "步骤2", ...],
  "decisions": [{"condition": "判断条件", "branches": ["分支1", "分支2"]}],
  "participants": ["参与角色1", "参与角色2"],
  "summary": "流程总体描述"
}"""
        
        response = self.analyze_image(image_path, prompt)
        
        # 尝试解析 JSON
        try:
            # 提取 JSON 部分
            json_match = self._extract_json(response)
            if json_match:
                return json.loads(json_match)
        except:
            pass
        
        # 返回原始文本
        return {
            "raw_response": response,
            "parse_error": "无法解析为结构化数据"
        }
    
    def analyze_prototype(self, image_path: Union[str, Path]) -> dict:
        """
        分析 UI 原型图/设计稿
        
        Returns:
            界面结构信息
        """
        prompt = """分析这个 UI 设计稿/原型图，以 JSON 格式输出：
{
  "page_name": "页面名称",
  "layout": "整体布局描述",
  "sections": [
    {"name": "区域名称", "elements": ["元素1", "元素2"], "function": "功能描述"}
  ],
  "interactions": ["交互1", "交互2"],
  "data_displayed": ["显示的数据1", "显示的数据2"],
  "user_actions": ["用户可执行的操作1", "用户可执行的操作2"]
}"""
        
        response = self.analyze_image(image_path, prompt)
        
        try:
            json_match = self._extract_json(response)
            if json_match:
                return json.loads(json_match)
        except:
            pass
        
        return {"raw_response": response}
    
    def _extract_json(self, text: str) -> Optional[str]:
        """从文本中提取 JSON"""
        import re
        # 匹配 ```json ... ``` 或 { ... }
        patterns = [
            r'```json\s*(.*?)\s*```',
            r'```\s*(.*?)\s*```',
            r'(\{[\s\S]*\})'
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.DOTALL)
            if match:
                return match.group(1).strip()
        return None
    
    def batch_analyze(self, image_paths: List[Union[str, Path]], 
                      prompt: str = None) -> List[dict]:
        """批量分析多张图片"""
        results = []
        for path in image_paths:
            result = {
                'path': str(path),
                'analysis': self.analyze_image(path, prompt)
            }
            results.append(result)
        return results


# ============ 命令行测试 ============

def main():
    """测试入口"""
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(description='本地视觉模型测试')
    parser.add_argument('--model', '-m', default='qwen3-vl:8b', help='模型名称')
    parser.add_argument('--image', '-i', help='图片路径')
    parser.add_argument('--type', '-t', choices=['general', 'flowchart', 'prototype'], 
                        default='general', help='分析类型')
    parser.add_argument('--prompt', '-p', help='自定义提示词')
    parser.add_argument('--list-models', action='store_true', help='列出推荐模型')
    
    args = parser.parse_args()
    
    if args.list_models:
        print("🖥️  M4 Pro 24GB 推荐模型:\n")
        for model in LocalVisionModel.recommend_for_mac(24):
            print(f"  {model['name']}")
            print(f"    内存: ~{model['memory_gb']}GB")
            print(f"    适用: {model['best_for']}")
            print(f"    安装: ollama pull {model['name']}")
            print()
        return
    
    # 初始化模型
    print(f"🔄 初始化模型: {args.model}")
    vision = LocalVisionModel(model_name=args.model)
    
    # 分析图片
    print(f"🖼️  分析图片: {args.image}")
    
    if args.type == 'flowchart':
        result = vision.analyze_flowchart(args.image)
    elif args.type == 'prototype':
        result = vision.analyze_prototype(args.image)
    else:
        result = vision.analyze_image(args.image, args.prompt)
    
    print("\n📊 分析结果:")
    if isinstance(result, dict):
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(result)


if __name__ == '__main__':
    main()
