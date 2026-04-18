"""
测试分析器 - 静态分析和Bug检测
"""

import re
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


class IssueSeverity(Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class IssueCategory(Enum):
    MEMORY = "memory"
    PERFORMANCE = "performance"
    CORRECTNESS = "correctness"
    SECURITY = "security"
    STYLE = "style"
    PORTABILITY = "portability"


@dataclass
class Issue:
    """代码问题"""
    file: str
    line: int
    column: int
    severity: IssueSeverity
    category: IssueCategory
    message: str
    rule_id: str = ""
    suggestion: str = ""


class BugAnalyzer:
    """Bug分析器 - 使用静态分析工具检测潜在问题"""
    
    def __init__(self, build_dir: Optional[Path] = None):
        self.build_dir = build_dir
        self.issues: List[Issue] = []
    
    def run_clang_static_analyzer(
        self, 
        source_files: List[Path],
        compile_commands: Optional[Path] = None
    ) -> List[Issue]:
        """
        运行Clang静态分析器
        
        Args:
            source_files: 源文件列表
            compile_commands: compile_commands.json路径
            
        Returns:
            检测到的问题列表
        """
        issues = []
        
        for source_file in source_files:
            cmd = ["clang", "--analyze", str(source_file)]
            
            if compile_commands:
                cmd.extend(["-p", str(compile_commands.parent)])
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True
            )
            
            # 解析输出
            file_issues = self._parse_clang_analyzer_output(result.stderr)
            issues.extend(file_issues)
        
        self.issues.extend(issues)
        return issues
    
    def _parse_clang_analyzer_output(self, output: str) -> List[Issue]:
        """解析Clang分析器输出"""
        issues = []
        
        # 匹配警告和错误模式
        pattern = re.compile(
            r'(.+?):(\d+):(\d+):\s*(warning|error|note):\s*(.+)'
        )
        
        for match in pattern.finditer(output):
            file_path = match.group(1)
            line = int(match.group(2))
            column = int(match.group(3))
            severity_str = match.group(4)
            message = match.group(5)
            
            severity = IssueSeverity.WARNING
            if severity_str == "error":
                severity = IssueSeverity.ERROR
            elif severity_str == "note":
                severity = IssueSeverity.INFO
            
            # 分类问题
            category = self._categorize_issue(message)
            
            issue = Issue(
                file=file_path,
                line=line,
                column=column,
                severity=severity,
                category=category,
                message=message
            )
            issues.append(issue)
        
        return issues
    
    def _categorize_issue(self, message: str) -> IssueCategory:
        """根据消息内容分类问题"""
        message_lower = message.lower()
        
        if any(word in message_lower for word in ["memory", "leak", "free", "delete", "new"]):
            return IssueCategory.MEMORY
        elif any(word in message_lower for word in ["null", "nullptr", "dereference", "undefined"]):
            return IssueCategory.CORRECTNESS
        elif any(word in message_lower for word in ["performance", "slow", "inefficient"]):
            return IssueCategory.PERFORMANCE
        elif any(word in message_lower for word in ["security", "buffer", "overflow", "injection"]):
            return IssueCategory.SECURITY
        elif any(word in message_lower for word in ["deprecated", "portable"]):
            return IssueCategory.PORTABILITY
        else:
            return IssueCategory.STYLE
    
    def analyze_qt_specific_issues(self, source_files: List[Path]) -> List[Issue]:
        """分析Qt特定问题"""
        issues = []
        
        for source_file in source_files:
            content = source_file.read_text(encoding="utf-8", errors="ignore")
            
            # 检查常见Qt问题
            qt_issues = self._check_qt_patterns(content, str(source_file))
            issues.extend(qt_issues)
        
        self.issues.extend(issues)
        return issues
    
    def _check_qt_patterns(self, content: str, file_path: str) -> List[Issue]:
        """检查Qt特定代码模式"""
        issues = []
        lines = content.split("\n")
        
        # 检查点
        checks = [
            ("connect信号连接检查", self._check_connect_patterns),
            ("内存管理检查", self._check_memory_management),
            ("QString性能检查", self._check_qstring_performance),
            ("线程安全检查", self._check_thread_safety),
        ]
        
        for check_name, check_func in checks:
            check_issues = check_func(lines, file_path)
            issues.extend(check_issues)
        
        return issues
    
    def _check_connect_patterns(self, lines: List[str], file_path: str) -> List[Issue]:
        """检查connect使用模式"""
        issues = []
        
        for i, line in enumerate(lines, 1):
            # 检查旧式connect语法
            if "connect(" in line and "SIGNAL(" in line:
                issues.append(Issue(
                    file=file_path,
                    line=i,
                    column=0,
                    severity=IssueSeverity.WARNING,
                    category=IssueCategory.STYLE,
                    message="使用了旧式SIGNAL/SLOT语法，建议改用函数指针语法",
                    suggestion="connect(sender, &Class::signal, receiver, &Class::slot)"
                ))
            
            # 检查lambda中的this捕获
            if "connect(" in line and "[this]" in line and "qOverload" not in line:
                # 这是一个简化的检查，实际应该更复杂
                pass
        
        return issues
    
    def _check_memory_management(self, lines: List[str], file_path: str) -> List[Issue]:
        """检查内存管理问题"""
        issues = []
        
        for i, line in enumerate(lines, 1):
            # 检查裸new/delete
            if re.search(r'\bnew\s+Q', line) and "parent" not in line:
                if "QObject" in line or "QWidget" in line:
                    issues.append(Issue(
                        file=file_path,
                        line=i,
                        column=0,
                        severity=IssueSeverity.WARNING,
                        category=IssueCategory.MEMORY,
                        message="创建QObject时没有指定parent，可能导致内存泄漏",
                        suggestion="传入parent参数或使用智能指针管理生命周期"
                    ))
        
        return issues
    
    def _check_qstring_performance(self, lines: List[str], file_path: str) -> List[Issue]:
        """检查QString性能问题"""
        issues = []
        
        for i, line in enumerate(lines, 1):
            # 检查字符串字面量比较
            if "QString" in line and "==" in line:
                if '"' in line:
                    issues.append(Issue(
                        file=file_path,
                        line=i,
                        column=0,
                        severity=IssueSeverity.INFO,
                        category=IssueCategory.PERFORMANCE,
                        message="QString与字符串比较，建议使用QLatin1String",
                        suggestion="使用 QLatin1String(\"text\") 或 QStringLiteral"
                    ))
        
        return issues
    
    def _check_thread_safety(self, lines: List[str], file_path: str) -> List[Issue]:
        """检查线程安全问题"""
        issues = []
        
        in_qobject_class = False
        for i, line in enumerate(lines, 1):
            if "class" in line and "QObject" in line:
                in_qobject_class = True
            elif in_qobject_class:
                # 检查在线程中直接操作GUI
                if re.search(r'(QWidget|QLabel|QPushButton|QLineEdit)', line):
                    if "moveToThread" in line or "QThread" in line:
                        issues.append(Issue(
                            file=file_path,
                            line=i,
                            column=0,
                            severity=IssueSeverity.ERROR,
                            category=IssueCategory.CORRECTNESS,
                            message="GUI对象不应该移动到非GUI线程",
                            suggestion="使用信号槽通信或 QMetaObject::invokeMethod"
                        ))
        
        return issues
    
    def generate_report(self, output_path: Path) -> None:
        """生成分析报告"""
        # 按类别统计
        by_category = {}
        by_severity = {}
        
        for issue in self.issues:
            cat = issue.category.value
            sev = issue.severity.value
            
            by_category[cat] = by_category.get(cat, 0) + 1
            by_severity[sev] = by_severity.get(sev, 0) + 1
        
        report = f"""# 代码分析报告

## 汇总

- 总问题数: {len(self.issues)}
- 错误: {by_severity.get('error', 0)}
- 警告: {by_severity.get('warning', 0)}
- 信息: {by_severity.get('info', 0)}

## 按类别

"""
        for cat, count in sorted(by_category.items()):
            report += f"- {cat}: {count}\n"
        
        report += "\n## 详细问题\n\n"
        
        for issue in sorted(self.issues, key=lambda x: (x.severity.value, x.file)):
            report += f"### {issue.file}:{issue.line}\n\n"
            report += f"- **严重级**: {issue.severity.value}\n"
            report += f"- **类别**: {issue.category.value}\n"
            report += f"- **消息**: {issue.message}\n"
            if issue.suggestion:
                report += f"- **建议**: {issue.suggestion}\n"
            report += "\n"
        
        output_path.write_text(report, encoding="utf-8")


class StaticAnalyzer:
    """静态分析器 - 代码质量分析"""
    
    def __init__(self):
        self.metrics: Dict[str, Any] = {}
    
    def analyze_code_metrics(self, source_files: List[Path]) -> Dict[str, Any]:
        """
        分析代码指标
        
        Args:
            source_files: 源文件列表
            
        Returns:
            代码指标数据
        """
        metrics = {
            "total_files": len(source_files),
            "total_lines": 0,
            "code_lines": 0,
            "comment_lines": 0,
            "blank_lines": 0,
            "classes": 0,
            "functions": 0,
            "average_complexity": 0.0
        }
        
        total_complexity = 0
        function_count = 0
        
        for source_file in source_files:
            content = source_file.read_text(encoding="utf-8", errors="ignore")
            lines = content.split("\n")
            
            metrics["total_lines"] += len(lines)
            
            in_multiline_comment = False
            
            for line in lines:
                stripped = line.strip()
                
                if not stripped:
                    metrics["blank_lines"] += 1
                elif stripped.startswith("//"):
                    metrics["comment_lines"] += 1
                elif stripped.startswith("/*"):
                    metrics["comment_lines"] += 1
                    in_multiline_comment = True
                elif stripped.endswith("*/"):
                    metrics["comment_lines"] += 1
                    in_multiline_comment = False
                elif in_multiline_comment:
                    metrics["comment_lines"] += 1
                else:
                    metrics["code_lines"] += 1
                    
                    # 统计类和函数
                    if re.match(r'class\s+\w+', stripped):
                        metrics["classes"] += 1
                    elif re.match(r'[\w:<>,\s*]+\s+\w+\s*\(', stripped):
                        if not stripped.startswith("if") and not stripped.startswith("for") and not stripped.startswith("while"):
                            metrics["functions"] += 1
                            function_count += 1
                            
                            # 简单圈复杂度估算
                            complexity = 1 + stripped.count("&&") + stripped.count("||")
                            total_complexity += complexity
        
        if function_count > 0:
            metrics["average_complexity"] = total_complexity / function_count
        
        self.metrics = metrics
        return metrics
