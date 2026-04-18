"""
Qt DevOps Automation - C++/Qt6项目智能化开发运维自动化工具链

核心功能:
1. 自动化测试 (AutoTest)
   - 智能生成Qt Test单元测试
   - 支持Google Test集成测试
   - 自动发现潜在Bug

2. CI/CD流水线 (CICD)
   - CMake/qmake构建自动化
   - 多平台编译（Windows/Linux/macOS）
   - 自动部署和发布

3. 文档自动生成 (DocGen)
   - Doxygen配置和生成
   - API文档自动更新
   - 用户手册生成

4. 智能代码重构 (Refactor)
   - C++ AST分析
   - 自动识别代码冗余
   - Qt最佳实践应用

Author: Qt DevOps Team
Version: 0.1.0
"""

__version__ = "0.1.0"
__author__ = "Qt DevOps Team"

from qt_devops_automation.core.config import QtProjectConfig
from qt_devops_automation.core.project import QtProject
from qt_devops_automation.core.pipeline import Pipeline

__all__ = [
    "QtProjectConfig",
    "QtProject",
    "Pipeline",
]
