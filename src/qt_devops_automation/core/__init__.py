"""核心框架 - C++/Qt6项目支持"""

from .config import QtProjectConfig, BuildConfig, TestConfig
from .project import QtProject
from .pipeline import Pipeline, PipelineStage, StageResult
from .events import EventEmitter

__all__ = [
    "QtProjectConfig",
    "BuildConfig", 
    "TestConfig",
    "QtProject",
    "Pipeline",
    "PipelineStage",
    "StageResult",
    "EventEmitter",
]
