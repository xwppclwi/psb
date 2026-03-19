"""
PSB Test Module - Page Agent 驱动的自动化测试

提供基于 AI 的浏览器自动化测试能力，支持：
- Page Agent + Ollama 本地 LLM 驱动
- 自动录屏生成测试证据 GIF
- GitHub Issue 集成
"""

__version__ = "1.0.0"

from .page_agent_runner import PageAgentRunner
from .recorders import PeekabooRecorder
from .gif_generator import GifGenerator
from .github_uploader import GitHubUploader

__all__ = [
    "PageAgentRunner",
    "PeekabooRecorder", 
    "GifGenerator",
    "GitHubUploader"
]
