#!/usr/bin/env python3
"""
GIF 生成器
从录屏帧生成测试证据 GIF
"""

import os
import subprocess
from pathlib import Path
from typing import List, Optional


class GifGenerator:
    """GIF 生成器"""
    
    def __init__(
        self,
        fps: int = 3,
        scale: int = 1280,
        quality: str = "high"  # low, medium, high
    ):
        self.fps = fps
        self.scale = scale
        self.quality = quality
    
    def generate_from_frames(
        self,
        frame_paths: List[Path],
        output_path: str
    ) -> Optional[str]:
        """
        从帧文件生成 GIF
        
        Args:
            frame_paths: 帧文件路径列表
            output_path: 输出 GIF 路径
        
        Returns:
            生成的 GIF 路径，失败返回 None
        """
        if not frame_paths:
            print("   ⚠️ 没有帧文件")
            return None
        
        print(f"\n🎨 生成 GIF...")
        print(f"   帧数: {len(frame_paths)}")
        
        # 确定帧文件所在的目录
        frame_dir = frame_paths[0].parent
        
        # 使用 ffmpeg 生成 GIF
        # 使用 lanczos 缩放和优化的调色板
        vf_filter = (
            f"fps={self.fps},"
            f"scale={self.scale}:-1:flags=lanczos,"
            "split[s0][s1];"
            "[s0]palettegen=max_colors=128[p];"
            "[s1][p]paletteuse=dither=bayer"
        )
        
        cmd = [
            "ffmpeg", "-y",
            "-framerate", str(self.fps),
            "-pattern_type", "glob",
            "-i", str(frame_dir / "keep-*.png"),
            "-vf", vf_filter,
            "-loop", "0",
            output_path
        ]
        
        result = subprocess.run(cmd, capture_output=True)
        
        if result.returncode == 0 and os.path.exists(output_path):
            size_kb = os.path.getsize(output_path) / 1024
            print(f"   ✓ GIF 生成成功: {output_path}")
            print(f"   📦 文件大小: {size_kb:.1f} KB")
            return output_path
        else:
            print(f"   ❌ GIF 生成失败")
            if result.stderr:
                print(f"   错误: {result.stderr.decode()[:200]}")
            return None
    
    def generate_from_directory(
        self,
        capture_dir: str,
        output_path: str
    ) -> Optional[str]:
        """
        从录屏目录生成 GIF
        
        Args:
            capture_dir: Peekaboo 录屏目录
            output_path: 输出 GIF 路径
        
        Returns:
            生成的 GIF 路径
        """
        capture_path = Path(capture_dir)
        
        if not capture_path.exists():
            print(f"   ⚠️ 录屏目录不存在: {capture_dir}")
            return None
        
        # 查找所有 keep-*.png 文件
        frames = sorted(capture_path.glob("keep-*.png"))
        
        return self.generate_from_frames(frames, output_path)
    
    @staticmethod
    def check_ffmpeg() -> bool:
        """检查 ffmpeg 是否安装"""
        result = subprocess.run(
            ["which", "ffmpeg"],
            capture_output=True
        )
        return result.returncode == 0
