"""重构分析器 - Clang-Tidy和Clazy集成"""

import json
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class FixPriority(Enum):
    HIGH = "high"      # 必须修复
    MEDIUM = "medium"  # 建议修复
    LOW = "low"        # 可选修复


@dataclass
class RefactoringIssue:
    """重枀问题"""
    file: str
    line: int
    column: int
    message: str
    check_name: str
    priority: FixPriority
    fix_available: bool = False
    replacement_text: str = ""


class RefactoringAnalyzer:
    """代码重构分析器"""
    
    def __init__(self, project_config, build_dir: Path):
        self.config = project_config
        self.build_dir = build_dir
        self.issues: List[RefactoringIssue] = []
    
    def run_clang_tidy(
        self, 
        source_files: List[Path],
        checks: Optional[List[str]] = None
    ) -> List[RefactoringIssue]:
        """
        运行Clang-Tidy
        
        Args:
            source_files: 源文件列表
            checks: 检查规则列表
            
        Returns:
            发现的问题列表
        """
        if checks is None:
            checks = self.config.refactor.clang_tidy_checks
        
        issues = []
        
        for source_file in source_files:
            cmd = [
                "clang-tidy",
                str(source_file),
                f"-checks={','.join(checks)}",
                "-p", str(self.build_dir),
                "--format-style=file"
            ]
            
            # 如果启用自动修复
            if self.config.refactor.auto_apply_safe_fixes:
                cmd.append("--fix")
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            # 解析输出
            file_issues = self._parse_clang_tidy_output(result.stdout)
            issues.extend(file_issues)
        
        self.issues.extend(issues)
        return issues
    
    def run_clazy(
        self, 
        source_files: List[Path],
        checks: Optional[List[str]] = None
    ) -> List[RefactoringIssue]:
        """
        运行Clazy - Qt特定检查
        
        Args:
            source_files: 源文件列表
            checks: Clazy检查级别和规则
            
        Returns:
            发现的问题列表
        """
        if not self.config.refactor.clazy_enabled:
            return []
        
        if checks is None:
            checks = self.config.refactor.clazy_checks
        
        issues = []
        
        for source_file in source_files:
            cmd = [
                "clazy-standalone",
                str(source_file),
                f"-checks={','.join(checks)}",
                "-p", str(self.build_dir)
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            # 解析输出
            file_issues = self._parse_clang_tidy_output(result.stdout)
            issues.extend(file_issues)
        
        self.issues.extend(issues)
        return issues
    
    def _parse_clang_tidy_output(self, output: str) -> List[RefactoringIssue]:
        """解析Clang-Tidy输出"""
        import re
        
        issues = []
        
        # 匹配模式: file:line:col: severity: message [check-name]
        pattern = re.compile(
            r'(.+?):(\d+):(\d+):\s*(warning|error|note):\s*(.+?)\s*\[(.+?)\]'
        )
        
        for match in pattern.finditer(output):
            file_path = match.group(1)
            line = int(match.group(2))
            column = int(match.group(3))
            severity = match.group(4)
            message = match.group(5)
            check_name = match.group(6)
            
            # 确定优先级
            priority = FixPriority.LOW
            if severity == "error":
                priority = FixPriority.HIGH
            elif "performance" in check_name or "modernize" in check_name:
                priority = FixPriority.MEDIUM
            
            issue = RefactoringIssue(
                file=file_path,
                line=line,
                column=column,
                message=message,
                check_name=check_name,
                priority=priority
            )
            issues.append(issue)
        
        return issues
    
    def get_issues_by_priority(self) -> Dict[str, List[RefactoringIssue]]:
        """按优先级分类问题"""
        result = {"high": [], "medium": [], "low": []}
        
        for issue in self.issues:
            result[issue.priority.value].append(issue)
        
        return result
    
    def generate_report(self, output_path: Path) -> None:
        """生成重构分析报告"""
        by_priority = self.get_issues_by_priority()
        
        report = f"""# 代码重构分析报告

## 汇总

- 高优先级: {len(by_priority['high'])}
- 中优先级: {len(by_priority['medium'])}
- 低优先级: {len(by_priority['low'])}
- 总计: {len(self.issues)}

## 高优先级问题

"""
        
        for issue in by_priority['high']:
            report += f"- [{issue.file}:{issue.line}] {issue.message}\n"
            report += f"  - 规则: `{issue.check_name}`\n\n"
        
        report += "\n## 中优先级问题\n\n"
        
        for issue in by_priority['medium']:
            report += f"- [{issue.file}:{issue.line}] {issue.message}\n"
        
        report += "\n## 修复建议\n\n"
        report += "```bash\n"
        report += f"# 运行Clang-Tidy并应用自动修复\n"
        report += f"clang-tidy -p {self.build_dir} -fix {' '.join(self.config.refactor.clang_tidy_checks)}\n"
        report += "\n# 运行Clazy\n"
        report += f"clazy -p {self.build_dir}\n"
        report += "```\n"
        
        output_path.write_text(report, encoding="utf-8")
