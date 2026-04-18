"""
智能代码重构模块 - 自动化代码优化

功能:
- Clang-Tidy集成
- Clazy(Qt特定检查)集成
- 自动修复应用
- 代码质量分析
"""

from .analyzer import RefactoringAnalyzer
from .transformer import CodeTransformer
from .rules import RefactoringRule, ModernizeRule, PerformanceRule

__all__ = [
    "RefactoringAnalyzer",
    "CodeTransformer",
    "RefactoringRule",
    "ModernizeRule",
    "PerformanceRule",
]
