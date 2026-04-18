"""
流水线管理 - 管理构建、测试、部署的执行流程"""

import time
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable
from enum import Enum
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

console = Console()


class StageStatus(Enum):
    """阶段状态"""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class StageResult:
    """阶段执行结果"""
    stage_name: str
    status: StageStatus
    start_time: float = 0.0
    end_time: float = 0.0
    duration: float = 0.0
    output: str = ""
    error_message: str = ""
    artifacts: List[Path] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def is_success(self) -> bool:
        return self.status == StageStatus.SUCCESS


class PipelineStage:
    """流水线阶段"""
    
    def __init__(
        self,
        name: str,
        description: str,
        action: Callable[..., StageResult],
        dependencies: Optional[List[str]] = None,
        condition: Optional[Callable[[Dict[str, Any]], bool]] = None,
        timeout: float = 3600.0
    ):
        self.name = name
        self.description = description
        self.action = action
        self.dependencies = dependencies or []
        self.condition = condition
        self.timeout = timeout
        self.result: Optional[StageResult] = None
    
    def can_run(self, completed_stages: Dict[str, StageResult]) -> bool:
        "检查是否可以执行该阶段"
        # 检查依赖
        for dep in self.dependencies:
            if dep not in completed_stages:
                return False
            if not completed_stages[dep].is_success:
                return False
        return True
    
    def should_run(self, context: Dict[str, Any]) -> bool:
        "检查条件是否满足"
        if self.condition is None:
            return True
        return self.condition(context)
    
    def execute(self, context: Dict[str, Any]) -> StageResult:
        "执行阶段"
        start_time = time.time()
        
        result = StageResult(
            stage_name=self.name,
            status=StageStatus.RUNNING,
            start_time=start_time
        )
        
        try:
            # 调用具体操作
            action_result = self.action(context)
            
            if isinstance(action_result, StageResult):
                result = action_result
            else:
                # 如果返回布尔值
                result.status = StageStatus.SUCCESS if action_result else StageStatus.FAILED
            
        except Exception as e:
            result.status = StageStatus.FAILED
            result.error_message = str(e)
        
        result.end_time = time.time()
        result.duration = result.end_time - start_time
        
        if result.status == StageStatus.RUNNING:
            result.status = StageStatus.SUCCESS
        
        self.result = result
        return result


class Pipeline:
    """流水线管理器"""
    
    def __init__(self, name: str, description: str = ""):
        self.name = name
        self.description = description
        self.stages: Dict[str, PipelineStage] = {}
        self.completed_stages: Dict[str, StageResult] = {}
        self.context: Dict[str, Any] = {}
        self.on_stage_complete: Optional[Callable[[StageResult], None]] = None
    
    def add_stage(self, stage: PipelineStage) -> "Pipeline":
        "添加阶段到流水线"
        self.stages[stage.name] = stage
        return self
    
    def add_stages(self, *stages: PipelineStage) -> "Pipeline":
        "批量添加阶段"
        for stage in stages:
            self.add_stage(stage)
        return self
    
    def set_context(self, **kwargs) -> "Pipeline":
        "设置流水线上下文"
        self.context.update(kwargs)
        return self
    
    def run(self, dry_run: bool = False) -> Dict[str, StageResult]:
        "执行完整流水线"
        console.print(Panel.fit(
            f"[bold blue]{self.name}[/bold blue]\n[cyan]{self.description}[/cyan]"
        ))
        
        if dry_run:
            console.print("[yellow]模拟模式 - 不执行实际操作[/yellow]")
        
        # 计算执行顺序
        execution_order = self._get_execution_order()
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            
            overall_task = progress.add_task(
                f"[cyan]执行流水线...", 
                total=len(execution_order)
            )
            
            for stage_name in execution_order:
                stage = self.stages[stage_name]
                
                # 检查条件
                if not stage.should_run(self.context):
                    result = StageResult(
                        stage_name=stage_name,
                        status=StageStatus.SKIPPED
                    )
                    self.completed_stages[stage_name] = result
                    progress.advance(overall_task)
                    continue
                
                # 执行阶段
                progress.update(overall_task, description=f"[cyan]执行: {stage_name}...")
                
                if dry_run:
                    console.print(f"[dim]模拟: {stage_name} - {stage.description}[/dim]")
                    result = StageResult(
                        stage_name=stage_name,
                        status=StageStatus.SUCCESS
                    )
                else:
                    result = stage.execute(self.context)
                
                self.completed_stages[stage_name] = result
                
                # 回调
                if self.on_stage_complete:
                    self.on_stage_complete(result)
                
                progress.advance(overall_task)
                
                # 如果失败且不是可选的，停止流水线
                if not result.is_success and result.status != StageStatus.SKIPPED:
                    console.print(f"[red]✗ {stage_name} 失败[/red]")
                    break
                elif result.is_success:
                    console.print(f"[green]✓ {stage_name} 完成[/green]")
        
        # 显示汇总
        self._print_summary()
        
        return self.completed_stages
    
    def _get_execution_order(self) -> List[str]:
        "计算阶段执行顺序（拓扑排序）"
        visited = set()
        order = []
        
        def visit(stage_name: str):
            if stage_name in visited:
                return
            visited.add(stage_name)
            
            stage = self.stages[stage_name]
            for dep in stage.dependencies:
                if dep in self.stages:
                    visit(dep)
            
            order.append(stage_name)
        
        for stage_name in self.stages:
            visit(stage_name)
        
        return order
    
    def _print_summary(self):
        "打印流水线执行汇总"
        table = Table(title="流水线执行结果")
        table.add_column("阶段", style="cyan")
        table.add_column("状态", style="bold")
        table.add_column("耗时", justify="right")
        table.add_column("说明")
        
        total_duration = 0.0
        for stage_name, result in self.completed_stages.items():
            status_color = {
                StageStatus.SUCCESS: "green",
                StageStatus.FAILED: "red",
                StageStatus.SKIPPED: "yellow",
                StageStatus.PENDING: "dim",
                StageStatus.RUNNING: "blue"
            }.get(result.status, "white")
            
            status_text = result.status.value.upper()
            duration_text = f"{result.duration:.2f}s" if result.duration > 0 else "-"
            
            table.add_row(
                stage_name,
                f"[{status_color}]{status_text}[/{status_color}]",
                duration_text,
                result.error_message if result.error_message else ""
            )
            
            total_duration += result.duration
        
        console.print(table)
        console.print(f"\n[bold]总耗时: {total_duration:.2f}s[/bold]")
    
    def is_successful(self) -> bool:
        "检查流水线是否全部成功"
        return all(
            r.is_success or r.status == StageStatus.SKIPPED
            for r in self.completed_stages.values()
        )
