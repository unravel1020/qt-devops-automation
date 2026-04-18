"""文件系统工具"""

from pathlib import Path
from typing import List, Optional


def find_files(
    directory: Path,
    pattern: str = "*",
    recursive: bool = True
) -> List[Path]:
    """查找文件"""
    if recursive:
        return list(directory.rglob(pattern))
    return list(directory.glob(pattern))


def ensure_dir(path: Path) -> Path:
    """确保目录存在"""
    path.mkdir(parents=True, exist_ok=True)
    return path
