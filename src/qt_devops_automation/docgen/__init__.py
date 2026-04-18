"""
文档自动生成模块 - Doxygen、QDoc集成

功能:
- 自动生成Doxygen配置
- API文档生成
- 用户手册生成
- Qt Help文件生成
"""

from .doxygen import DoxygenGenerator
from .generator import DocGenerator
from .qdoc import QDocGenerator

__all__ = [
    "DoxygenGenerator",
    "DocGenerator",
    "QDocGenerator",
]
