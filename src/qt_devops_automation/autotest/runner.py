"""
测试运行器 - 执行Qt Test和Google Test测试
"""

import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
import json


class TestStatus(Enum):
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"


@dataclass
class TestResult:
    """单个测试结果"""
    name: str
    status: TestStatus
    duration: float = 0.0
    message: str = ""
    details: str = ""
    file: str = ""
    line: int = 0


@dataclass
class TestSuite:
    """测试套件结果"""
    name: str
    tests: List[TestResult] = field(default_factory=list)
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    skipped_tests: int = 0
    duration: float = 0.0
    
    @property
    def success_rate(self) -> float:
        if self.total_tests == 0:
            return 0.0
        return self.passed_tests / self.total_tests


class TestRunner:
    """测试运行器"""
    
    def __init__(self, framework: str = "qttest", verbose: bool = False):
        self.framework = framework
        self.verbose = verbose
        self.env_vars = {
            "QT_QPA_PLATFORM": "offscreen",  # 无头模式运行Qt测试
            "QT_QPA_PLATFORMTHEME": ""
        }
    
    def run_test_executable(
        self, 
        test_exe: Path, 
        test_filter: Optional[str] = None,
        output_format: str = "xml"
    ) -> TestSuite:
        """
        运行单个测试可执行文件
        
        Args:
            test_exe: 测试可执行文件路径
            test_filter: 测试过滤模式（如 "TestClass*"）
            output_format: 输出格式 (xml, json, text)
            
        Returns:
            测试结果
        """
        if self.framework == "qttest":
            return self._run_qttest(test_exe, test_filter, output_format)
        elif self.framework == "gtest":
            return self._run_gtest(test_exe, test_filter, output_format)
        else:
            raise ValueError(f"不支持的测试框架: {self.framework}")
    
    def _run_qttest(
        self, 
        test_exe: Path, 
        test_filter: Optional[str],
        output_format: str
    ) -> TestSuite:
        """运行Qt Test测试"""
        # 构建命令
        cmd = [str(test_exe)]
        
        # 添加输出格式
        if output_format == "xml":
            cmd.append("-xml")
        elif output_format == "json":
            cmd.append("-json")
        
        # 添加过滤
        if test_filter:
            cmd.extend(["-testcase", test_filter])
        
        # 执行测试
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=self.env_vars
        )
        
        # 解析结果
        return self._parse_qttest_output(result.stdout, result.stderr, test_exe.name)
    
    def _run_gtest(
        self, 
        test_exe: Path, 
        test_filter: Optional[str],
        output_format: str
    ) -> TestSuite:
        """运行Google Test测试"""
        cmd = [str(test_exe)]
        
        # 设置输出格式
        if output_format == "xml":
            cmd.append("--gtest_output=xml:/tmp/gtest_results.xml")
        elif output_format == "json":
            cmd.append("--gtest_output=json:/tmp/gtest_results.json")
        
        # 添加过滤
        if test_filter:
            cmd.append(f"--gtest_filter={test_filter}")
        
        # 执行测试
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=self.env_vars
        )
        
        # 解析结果
        return self._parse_gtest_output(result.stdout, result.stderr, test_exe.name)
    
    def _parse_qttest_output(
        self, 
        stdout: str, 
        stderr: str,
        suite_name: str
    ) -> TestSuite:
        """解析Qt Test XML输出"""
        suite = TestSuite(name=suite_name)
        
        # 尝试解析XML
        try:
            root = ET.fromstring(stdout)
            for testcase in root.findall(".//testcase"):
                result = TestResult(
                    name=testcase.get("name", ""),
                    status=TestStatus.PASSED,
                    duration=float(testcase.get("time", 0)),
                    file=testcase.get("file", ""),
                    line=int(testcase.get("line", 0))
                )
                
                # 检查失败
                failure = testcase.find("failure")
                if failure is not None:
                    result.status = TestStatus.FAILED
                    result.message = failure.get("message", "")
                    result.details = failure.text or ""
                    suite.failed_tests += 1
                else:
                    suite.passed_tests += 1
                
                suite.tests.append(result)
                suite.total_tests += 1
                
        except ET.ParseError:
            # XML解析失败，使用文本解析
            suite = self._parse_qttest_text(stdout, stderr, suite_name)
        
        return suite
    
    def _parse_qttest_text(
        self, 
        stdout: str, 
        stderr: str,
        suite_name: str
    ) -> TestSuite:
        """解析Qt Test文本输出"""
        suite = TestSuite(name=suite_name)
        
        lines = stdout.split("\n")
        current_test = None
        
        for line in lines:
            line = line.strip()
            
            # 检测测试结果
            if line.startswith("PASS"):
                parts = line.split(":")
                if len(parts) >= 2:
                    test_name = parts[1].strip()
                    result = TestResult(
                        name=test_name,
                        status=TestStatus.PASSED
                    )
                    suite.tests.append(result)
                    suite.passed_tests += 1
                    suite.total_tests += 1
                    
            elif line.startswith("FAIL"):
                parts = line.split(":")
                if len(parts) >= 2:
                    test_name = parts[1].strip()
                    result = TestResult(
                        name=test_name,
                        status=TestStatus.FAILED,
                        message=line
                    )
                    suite.tests.append(result)
                    suite.failed_tests += 1
                    suite.total_tests += 1
        
        return suite
    
    def _parse_gtest_output(
        self, 
        stdout: str, 
        stderr: str,
        suite_name: str
    ) -> TestSuite:
        """解析Google Test输出"""
        suite = TestSuite(name=suite_name)
        
        # 尝试读取XML结果
        xml_path = Path("/tmp/gtest_results.xml")
        if xml_path.exists():
            try:
                tree = ET.parse(xml_path)
                root = tree.getroot()
                
                for testsuite in root.findall("testsuite"):
                    for testcase in testsuite.findall("testcase"):
                        result = TestResult(
                            name=testcase.get("name", ""),
                            classname=testcase.get("classname", ""),
                            status=TestStatus.PASSED,
                            duration=float(testcase.get("time", 0)),
                            file=testcase.get("file", ""),
                            line=int(testcase.get("line", 0))
                        )
                        
                        # 检查失败
                        failure = testcase.find("failure")
                        if failure is not None:
                            result.status = TestStatus.FAILED
                            result.message = failure.get("message", "")
                            result.details = failure.text or ""
                            suite.failed_tests += 1
                        else:
                            suite.passed_tests += 1
                        
                        suite.tests.append(result)
                        suite.total_tests += 1
                        
            except Exception:
                pass
        
        # 如果XML解析失败，使用文本解析
        if suite.total_tests == 0:
            suite = self._parse_gtest_text(stdout, stderr, suite_name)
        
        return suite
    
    def _parse_gtest_text(
        self, 
        stdout: str, 
        stderr: str,
        suite_name: str
    ) -> TestSuite:
        """解析Google Test文本输出"""
        suite = TestSuite(name=suite_name)
        
        # 解析测试结果统计
        import re
        
        # 查找 "[  PASSED  ]" 或 "[  FAILED  ]" 行
        passed_pattern = re.compile(r'\[\s*PASSED\s*\]\s*(\d+)\s*test')
        failed_pattern = re.compile(r'\[\s*FAILED\s*\]\s*(\d+)\s*test')
        
        for line in stdout.split("\n"):
            passed_match = passed_pattern.search(line)
            if passed_match:
                suite.passed_tests = int(passed_match.group(1))
                
            failed_match = failed_pattern.search(line)
            if failed_match:
                suite.failed_tests = int(failed_match.group(1))
        
        suite.total_tests = suite.passed_tests + suite.failed_tests
        
        return suite
    
    def run_all_tests(
        self, 
        test_dir: Path,
        pattern: str = "test_*"
    ) -> List[TestSuite]:
        """
        运行目录下所有测试
        
        Args:
            test_dir: 测试可执行文件目录
            pattern: 测试文件匹配模式
            
        Returns:
            所有测试结果
        """
        suites = []
        
        # 查找测试可执行文件
        for test_exe in test_dir.glob(pattern):
            if test_exe.is_file() and test_exe.stat().st_mode & 0o111:  # 可执行
                suite = self.run_test_executable(test_exe)
                suites.append(suite)
        
        return suites
    
    def generate_report(
        self, 
        suites: List[TestSuite],
        output_format: str = "html",
        output_path: Optional[Path] = None
    ) -> Path:
        """
        生成测试报告
        
        Args:
            suites: 测试结果列表
            output_format: 报告格式 (html, xml, json)
            output_path: 输出路径
            
        Returns:
            报告文件路径
        """
        if output_path is None:
            output_path = Path(f"test_report.{output_format}")
        
        if output_format == "json":
            report = self._generate_json_report(suites)
            output_path.write_text(report, encoding="utf-8")
            
        elif output_format == "html":
            report = self._generate_html_report(suites)
            output_path.write_text(report, encoding="utf-8")
            
        elif output_format == "xml":
            report = self._generate_xml_report(suites)
            output_path.write_text(report, encoding="utf-8")
        
        return output_path
    
    def _generate_json_report(self, suites: List[TestSuite]) -> str:
        """生成JSON格式报告"""
        data = {
            "total_suites": len(suites),
            "total_tests": sum(s.total_tests for s in suites),
            "passed_tests": sum(s.passed_tests for s in suites),
            "failed_tests": sum(s.failed_tests for s in suites),
            "suites": []
        }
        
        for suite in suites:
            suite_data = {
                "name": suite.name,
                "total": suite.total_tests,
                "passed": suite.passed_tests,
                "failed": suite.failed_tests,
                "duration": suite.duration,
                "tests": [
                    {
                        "name": t.name,
                        "status": t.status.value,
                        "duration": t.duration,
                        "message": t.message
                    }
                    for t in suite.tests
                ]
            }
            data["suites"].append(suite_data)
        
        return json.dumps(data, indent=2, ensure_ascii=False)
    
    def _generate_html_report(self, suites: List[TestSuite]) -> str:
        """生成HTML格式报告"""
        total_tests = sum(s.total_tests for s in suites)
        passed_tests = sum(s.passed_tests for s in suites)
        failed_tests = sum(s.failed_tests for s in suites)
        
        html = f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>测试报告</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .summary {{ background: #f0f0f0; padding: 15px; border-radius: 5px; margin-bottom: 20px; }}
        .passed {{ color: green; }}
        .failed {{ color: red; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 10px; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background-color: #4CAF50; color: white; }}
        tr:hover {{ background-color: #f5f5f5; }}
    </style>
</head>
<body>
    <h1>测试报告</h1>
    <div class="summary">
        <h2>汇总</h2>
        <p>测试套件数: {len(suites)}</p>
        <p>总测试数: {total_tests}</p>
        <p class="passed">通过: {passed_tests}</p>
        <p class="failed">失败: {failed_tests}</p>
        <p>成功率: {passed_tests/total_tests*100:.1f}%</p>
    </div>
'''
        
        for suite in suites:
            html += f'''
    <h2>{suite.name}</h2>
    <p>通过: <span class="passed">{suite.passed_tests}</span> / 
       失败: <span class="failed">{suite.failed_tests}</span> / 
       总计: {suite.total_tests}</p>
    <table>
        <tr><th>测试名</th><th>状态</th><th>耗时</th><th>消息</th></tr>
'''
            for test in suite.tests:
                status_class = "passed" if test.status == TestStatus.PASSED else "failed"
                html += f'''
        <tr>
            <td>{test.name}</td>
            <td class="{status_class}">{test.status.value}</td>
            <td>{test.duration:.3f}s</td>
            <td>{test.message}</td>
        </tr>
'''
            html += '</table>'
        
        html += '</body></html>'
        return html
    
    def _generate_xml_report(self, suites: List[TestSuite]) -> str:
        """生成JUnit XML格式报告"""
        root = ET.Element("testsuites")
        
        for suite in suites:
            testsuite = ET.SubElement(root, "testsuite")
            testsuite.set("name", suite.name)
            testsuite.set("tests", str(suite.total_tests))
            testsuite.set("failures", str(suite.failed_tests))
            testsuite.set("time", str(suite.duration))
            
            for test in suite.tests:
                testcase = ET.SubElement(testsuite, "testcase")
                testcase.set("name", test.name)
                testcase.set("time", str(test.duration))
                
                if test.status == TestStatus.FAILED:
                    failure = ET.SubElement(testcase, "failure")
                    failure.set("message", test.message)
                    failure.text = test.details
        
        return ET.tostring(root, encoding="unicode")
