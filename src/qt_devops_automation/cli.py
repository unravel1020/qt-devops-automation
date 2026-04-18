"""
命令行接口 - 统一入口
"""

import os
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from qt_devops_automation.core import QtProjectConfig, QtProject, Pipeline, BuildConfig
from qt_devops_automation.autotest import TestGenerator, TestRunner, BugAnalyzer
from qt_devops_automation.cicd import CICDPipeline, CMakeBuilder
from qt_devops_automation.docgen import DocGenerator
from qt_devops_automation.refactor import RefactoringAnalyzer, CodeTransformer

console = Console()


@click.group()
@click.option('--config', '-c', type=click.Path(), help='配置文件路径')
@click.option('--verbose', '-v', is_flag=True, help='详细输出')
@click.pass_context
def cli(ctx, config, verbose):
    """Qt DevOps Automation - C++/Qt6项目自动化工具链"""
    ctx.ensure_object(dict)
    ctx.obj['verbose'] = verbose
    ctx.obj['config_path'] = config


@cli.command()
@click.option('--name', '-n', required=True, help='项目名称')
@click.option('--qt-version', default='6.6.0', help='Qt版本')
@click.option('--build-system', type=click.Choice(['cmake', 'qmake']), default='cmake')
@click.pass_context
def init(ctx, name, qt_version, build_system):
    """初始化项目配置"""
    config = QtProjectConfig(
        name=name,
        build=BuildConfig(
            qt_version=qt_version,
            build_system=build_system
        )
    )
    
    config_file = Path("qt-devops.yaml")
    config.to_yaml(config_file)
    
    console.print(Panel.fit(
        f"[green]✓[/green] 项目配置已创建: [bold]{config_file}[/bold]\n"
        f"项目名称: {name}\n"
        f"Qt版本: {qt_version}\n"
        f"构建系统: {build_system}"
    ))


@cli.command()
@click.option('--framework', '-f', type=click.Choice(['qttest', 'gtest']), default='qttest')
@click.option('--output-dir', '-o', default='tests/auto', help='测试输出目录')
@click.option('--header-only', is_flag=True, help='仅生成头文件测试')
@click.pass_context
def generate_tests(ctx, framework, output_dir, header_only):
    """自动生成单元测试"""
    config_path = ctx.obj.get('config_path') if ctx.obj else None
    
    if config_path is None:
        config_path = 'qt-devops.yaml'
    
    if not Path(config_path).exists():
        console.print(f"[red]错误: 未找到配置文件 {config_path}[/red]")
        sys.exit(1)
    
    config = QtProjectConfig.from_yaml(Path(config_path))
    generator = TestGenerator(framework=framework)
    
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # 扫描头文件并生成测试
    generated = []
    for header_file in config.get_header_files():
        try:
            classes = generator.analyze_header(header_file)
            for class_info in classes:
                if class_info.methods:  # 只为有方法的类生成测试
                    test_file = generator.generate_tests_for_class(class_info, output_path)
                    generated.append(test_file)
                    console.print(f"[green]✓[/green] 生成测试: {test_file.name}")
        except Exception as e:
            console.print(f"[yellow]警告[/yellow]: 处理 {header_file} 时出错: {e}")
    
    # 生成CMake配置
    if generated and framework == 'qttest':
        cmake_file = generator.generate_cmake_test_target(
            generated, 
            output_path / "CMakeLists.txt",
            config.name
        )
        console.print(f"[green]✓[/green] 生成CMake配置: {cmake_file.name}")
    
    console.print(f"\n[bold]共生成 {len(generated)} 个测试文件[/bold]")


@cli.command()
@click.option('--test-dir', '-d', default='build/tests', help='测试目录')
@click.option('--framework', '-f', type=click.Choice(['qttest', 'gtest']), default='qttest')
@click.option('--output-format', type=click.Choice(['html', 'xml', 'json']), default='html')
@click.pass_context
def run_tests(ctx, test_dir, framework, output_format):
    """运行测试"""
    runner = TestRunner(framework=framework)
    test_path = Path(test_dir)
    
    if not test_path.exists():
        console.print(f"[red]错误: 测试目录不存在 {test_dir}[/red]")
        sys.exit(1)
    
    console.print(f"[cyan]运行测试...[/cyan]")
    
    suites = runner.run_all_tests(test_path)
    
    # 显示结果
    table = Table(title="测试结果")
    table.add_column("测试套件", style="cyan")
    table.add_column("总计", justify="right")
    table.add_column("通过", style="green", justify="right")
    table.add_column("失败", style="red", justify="right")
    table.add_column("成功率", justify="right")
    
    total_passed = 0
    total_failed = 0
    
    for suite in suites:
        total_passed += suite.passed_tests
        total_failed += suite.failed_tests
        table.add_row(
            suite.name,
            str(suite.total_tests),
            str(suite.passed_tests),
            str(suite.failed_tests),
            f"{suite.success_rate*100:.1f}%"
        )
    
    console.print(table)
    
    # 生成报告
    report_path = runner.generate_report(suites, output_format)
    console.print(f"\n[green]✓[/green] 测试报告: {report_path}")
    
    # 返回非零退出码如果有失败
    if total_failed > 0:
        sys.exit(1)


@cli.command()
@click.option('--platform', '-p', multiple=True, help='目标平台')
@click.option('--deploy', is_flag=True, help='启用部署')
@click.pass_context
def setup_ci(ctx, platform, deploy):
    """设置CI/CD流水线"""
    config_path = ctx.obj.get('config_path') if ctx.obj else None
    
    if config_path is None:
        config_path = 'qt-devops.yaml'
    
    if not Path(config_path).exists():
        console.print(f"[red]错误: 未找到配置文件 {config_path}[/red]")
        sys.exit(1)
    
    config = QtProjectConfig.from_yaml(Path(config_path))
    cicd = CICDPipeline(config)
    
    # 设置平台
    if platform:
        config.cicd.platforms = list(platform)
    
    generated = cicd.generate_all(Path("."))
    
    console.print(Panel.fit("[bold]生成的CI/CD配置[/bold]"))
    for name, path in generated.items():
        console.print(f"[green]✓[/green] {name}: {path}")


@cli.command()
@click.option('--tool', '-t', type=click.Choice(['doxygen', 'qdoc']), default='doxygen')
@click.option('--serve', '-s', is_flag=True, help='启动HTTP服务器预览文档')
@click.pass_context
def generate_docs(ctx, tool, serve):
    """生成API文档"""
    config_path = ctx.obj.get('config_path') if ctx.obj else None
    
    if config_path is None:
        config_path = 'qt-devops.yaml'
    
    if not Path(config_path).exists():
        console.print(f"[red]错误: 未找到配置文件 {config_path}[/red]")
        sys.exit(1)
    
    config = QtProjectConfig.from_yaml(Path(config_path))
    config.doc.tool = tool
    
    docgen = DocGenerator(config)
    
    console.print(f"[cyan]生成{tool}文档...[/cyan]")
    output_dir = docgen.generate(Path("."))
    
    if output_dir:
        console.print(f"[green]✓[/green] 文档已生成: {output_dir}")
        
        if serve:
            import http.server
            import socketserver
            import threading
            
            PORT = 8000
            os.chdir(output_dir)
            
            Handler = http.server.SimpleHTTPRequestHandler
            httpd = socketserver.TCPServer(("", PORT), Handler)
            
            console.print(f"\n[cyan]文档服务器运行在 http://localhost:{PORT}/[/cyan]")
            console.print("按 Ctrl+C 停止")
            
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                httpd.shutdown()
    else:
        console.print("[red]文档生成失败[/red]")


@cli.command()
@click.option('--check', '-c', is_flag=True, help='仅检查不修复')
@click.option('--apply', '-a', is_flag=True, help='应用自动修复')
@click.pass_context
def refactor(ctx, check, apply):
    """代码重构分析"""
    config_path = ctx.obj.get('config_path') if ctx.obj else None
    
    if config_path is None:
        config_path = 'qt-devops.yaml'
    
    if not Path(config_path).exists():
        console.print(f"[red]错误: 未找到配置文件 {config_path}[/red]")
        sys.exit(1)
    
    config = QtProjectConfig.from_yaml(Path(config_path))
    build_dir = Path(config.build.build_dir)
    
    if not build_dir.exists():
        console.print(f"[yellow]警告: 构建目录不存在，请先构建项目[/yellow]")
    
    analyzer = RefactoringAnalyzer(config, build_dir)
    source_files = config.get_source_files()
    
    console.print(f"[cyan]分析 {len(source_files)} 个源文件...[/cyan]")
    
    # 运行分析
    if config.refactor.clang_tidy_enabled:
        console.print("[cyan]运行Clang-Tidy...[/cyan]")
        analyzer.run_clang_tidy(source_files)
    
    if config.refactor.clazy_enabled:
        console.print("[cyan]运行Clazy...[/cyan]")
        analyzer.run_clazy(source_files)
    
    # 生成报告
    report_path = Path("refactor_report.md")
    analyzer.generate_report(report_path)
    console.print(f"[green]✓[/green] 分析报告: {report_path}")
    
    # 显示摘要
    by_priority = analyzer.get_issues_by_priority()
    table = Table(title="代码重构问题")
    table.add_column("优先级", style="bold")
    table.add_column("数量", justify="right")
    
    for priority in ['high', 'medium', 'low']:
        count = len(by_priority[priority])
        color = "red" if priority == "high" else "yellow" if priority == "medium" else "dim"
        table.add_row(f"[{color}]{priority}[/{color}]", str(count))
    
    console.print(table)
    
    # 应用自动修复
    if apply and not check:
        transformer = CodeTransformer()
        result = transformer.transform_project(source_files)
        console.print(f"[green]✓[/green] 已修改 {len(result['modified'])} 个文件")


@cli.command()
@click.pass_context
def pipeline(ctx):
    """执行完整CI/CD流水线"""
    config_path = ctx.obj.get('config_path') if ctx.obj else None
    
    if config_path is None:
        config_path = 'qt-devops.yaml'
    
    if not Path(config_path).exists():
        console.print(f"[red]错误: 未找到配置文件 {config_path}[/red]")
        sys.exit(1)
    
    config = QtProjectConfig.from_yaml(Path(config_path))
    project = QtProject(config)
    
    # 创建流水线
    pipeline = Pipeline(
        name=f"{config.name} CI/CD Pipeline",
        description=f"Automated pipeline for {config.name}"
    )
    
    # 添加阶段
    def build_stage(ctx):
        console.print("[cyan]构建项目...[/cyan]")
        # 实际构建逻辑
        return True
    
    def test_stage(ctx):
        console.print("[cyan]运行测试...[/cyan]")
        # 实际测试逻辑
        return True
    
    def doc_stage(ctx):
        console.print("[cyan]生成文档...[/cyan]")
        # 实际文档生成逻辑
        return True
    
    from qt_devops_automation.core.pipeline import PipelineStage
    
    pipeline.add_stage(PipelineStage(
        name="build",
        description="构建项目",
        action=build_stage
    )).add_stage(PipelineStage(
        name="test",
        description="运行测试",
        action=test_stage,
        dependencies=["build"]
    )).add_stage(PipelineStage(
        name="docs",
        description="生成文档",
        action=doc_stage
    ))
    
    # 执行流水线
    pipeline.run()


def main():
    """入口函数"""
    cli()


if __name__ == '__main__':
    main()
