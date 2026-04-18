"""QDoc文档生成器 - Qt原生文档工具"""

import subprocess
from pathlib import Path
from typing import List


class QDocGenerator:
    """QDoc文档生成器"""
    
    def __init__(self, project_config):
        self.config = project_config
    
    def generate(self, project_path: Path) -> Path:
        """QDoc集成 - 如果项目使用QDoc"""
        # QDoc通常需覃特定的.qdocconf文件
        # 这里提供基本支持
        qdocconf = project_path / f"{self.config.name.lower()}.qdocconf"
        
        if qdocconf.exists():
            result = subprocess.run(
                ["qdoc", str(qdocconf)],
                capture_output=True,
                text=True
            )
            if result.returncode == 0:
                return project_path / "doc" / "html"
        
        return None
