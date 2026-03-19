#!/usr/bin/env python3
"""
Peekaboo 录屏封装
提供统一的屏幕录制接口
"""

import os
import time
import subprocess
import signal
from pathlib import Path
from typing import Optional, List


class PeekabooRecorder:
    """Peekaboo 屏幕录制器"""
    
    def __init__(
        self,
        output_dir: str,
        duration: int = 60,
        active_fps: int = 5,
        idle_fps: int = 2,
        screen_index: int = 0
    ):
        self.output_dir = Path(output_dir)
        self.duration = duration
        self.active_fps = active_fps
        self.idle_fps = idle_fps
        self.screen_index = screen_index
        
        self.process: Optional[subprocess.Popen] = None
        self.capture_dir: Optional[Path] = None
    
    def start(self) -> bool:
        """开始录屏"""
        print("🎬 启动 Peekaboo 录屏...")
        
        # 创建输出目录
        self.output_dir.mkdir(parents=True, exist_ok=True)
        capture_path = self.output_dir / "capture"
        
        cmd = [
            "peekaboo", "capture", "live",
            "--mode", "screen",
            "--screen-index", str(self.screen_index),
            "--duration", str(self.duration),
            "--active-fps", str(self.active_fps),
            "--idle-fps", str(self.idle_fps),
            "--path", str(capture_path)
        ]
        
        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            time.sleep(1)  # 等待录屏启动
            print("   ✓ 录屏已启动")
            return True
        except Exception as e:
            print(f"   ❌ 录屏启动失败: {e}")
            return False
    
    def stop(self, timeout: int = 10) -> bool:
        """停止录屏"""
        if not self.process:
            return False
        
        print("\n⏳ 停止录屏...")
        
        try:
            # 等待进程自然结束
            self.process.wait(timeout=timeout)
            print("   ✓ 录屏已停止")
            return True
        except subprocess.TimeoutExpired:
            # 超时则强制终止
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except:
                self.process.kill()
            print("   ✓ 录屏已强制停止")
            return True
    
    def get_capture_frames(self) -> List[Path]:
        """获取录屏帧文件列表"""
        capture_dir = self.output_dir / "capture"
        
        if not capture_dir.exists():
            return []
        
        # 查找 keep-*.png 文件
        frames = sorted(capture_dir.glob("keep-*.png"))
        return frames
    
    def wait_for_completion(self, timeout: int = 70) -> bool:
        """等待录屏完成"""
        if not self.process:
            return False
        
        try:
            self.process.wait(timeout=timeout)
            return True
        except subprocess.TimeoutExpired:
            self.stop()
            return False


class DummyRecorder:
    """虚拟录屏器（用于测试或 Peekaboo 不可用时）"""
    
    def __init__(self, **kwargs):
        pass
    
    def start(self) -> bool:
        print("🎬 [虚拟录屏] 录屏功能已禁用")
        return True
    
    def stop(self, **kwargs) -> bool:
        return True
    
    def get_capture_frames(self) -> List[Path]:
        return []
    
    def wait_for_completion(self, **kwargs) -> bool:
        return True
