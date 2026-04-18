"""
自动化测试模块 - 智能生成和执行C++/Qt6测试

功能:
- 智能生成Qt Test单元测试代码
- 支持Google Test集成测试
- 自动发现潜在Bug分析
- 测试覆盖率分析
"""

from .generator import TestGenerator, TestTemplate
from .runner import TestRunner, TestResult, TestSuite
from .analyzer import BugAnalyzer, StaticAnalyzer
from .coverage import CoverageAnalyzer

__all__ = [
    "TestGenerator",
    "TestTemplate", 
    "TestRunner",
    "TestResult",
    "TestSuite",
    "BugAnalyzer",
    "StaticAnalyzer",
    "CoverageAnalyzer",
]
