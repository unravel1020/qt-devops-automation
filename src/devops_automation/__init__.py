"""
DevOps Automation - 智能化开发运维自动化工具链

提供以下核心功能:
- 自动化测试: 智能生成和执行单元测试、集成测试
- CI/CD: 持续集成和部署流水线
- 文档生成: 自动生成API文档和用户手册
- 代码重构: 智能识别和优化代码结构
"""

__version__ = "0.1.0"
__author__ = "DevOps Team"

from devops_automation.core.config import Config
from devops_automation.core.pipeline import Pipeline, PipelineStage
from devops_automation.core.project import Project

__all__ = [
    "Config",
    "Pipeline",
    "PipelineStage", 
    "Project",
]
