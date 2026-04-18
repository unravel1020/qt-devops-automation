"""核心框架模块 - 提供通用基础设施"""

from .config import Config
from .pipeline import Pipeline, PipelineStage, StageResult
from .project import Project
from .events import EventEmitter, Event

__all__ = [
    "Config",
    "Pipeline",
    "PipelineStage",
    "StageResult",
    "Project",
    "EventEmitter",
    "Event",
]
