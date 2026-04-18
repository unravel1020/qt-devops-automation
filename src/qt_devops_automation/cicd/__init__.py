"""
CI/CD模块 - 持续集成和部署流水线

功能:
- CMake/qmake构建自动化
- 多平台编译
- 自动部署
- Docker集成
"""

from .builder import CMakeBuilder, QMakeBuilder, BuildManager
from .deployer import Deployer, DeploymentTarget
from .pipeline import CICDPipeline

__all__ = [
    "CMakeBuilder",
    "QMakeBuilder",
    "BuildManager",
    "Deployer",
    "DeploymentTarget",
    "CICDPipeline",
]
