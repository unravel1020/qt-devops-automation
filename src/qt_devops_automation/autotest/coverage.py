"""
覆盖率分析 - 代码测试覆盖率统计
"""

import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class FileCoverage:
    """文件覆盖率"""
    file_path: str
    total_lines: int = 0
    covered_lines: int = 0
    total_branches: int = 0
    covered_branches: int = 0
    
    @property
    def line_rate(self) -> float:
        if self.total_lines == 0:
            return 0.0
        return self.covered_lines / self.total_lines
    
    @property
    def branch_rate(self) -> float:
        if self.total_branches == 0:
            return 0.0
        return self.covered_branches / self.total_branches


class CoverageAnalyzer:
    """覆盖率分析器"""
    
    def __init__(self, build_dir: Path, tool: str = "gcov"):
        self.build_dir = build_dir
        self.tool = tool
        self.files: List[FileCoverage] = []
    
    def run_gcov(self, source_files: List[Path]) -> None:
        """运行gcov收集覆盖率数据"""
        for source_file in source_files:
            # 查找对应的.gcno和.gcda文件
            gcno_file = self.build_dir / f"{source_file.stem}.gcno"
            gcda_file = self.build_dir / f"{source_file.stem}.gcda"
            
            if gcda_file.exists():
                cmd = ["gcov", "-b", "-c", str(source_file)]
                subprocess.run(cmd, cwd=self.build_dir, capture_output=True)
    
    def parse_lcov(self, lcov_file: Path) -> List[FileCoverage]:
        """解析LCOV数据文件"""
        files = []
        current_file: Optional[FileCoverage] = None
        
        content = lcov_file.read_text(encoding="utf-8")
        
        for line in content.split("\n"):
            line = line.strip()
            
            if line.startswith("SF:"):
                # 源文件开始
                if current_file:
                    files.append(current_file)
                current_file = FileCoverage(file_path=line[3:])
                
            elif line.startswith("LH:"):
                # 命中的行数
                if current_file:
                    current_file.covered_lines = int(line[3:])
                    
            elif line.startswith("LF:"):
                # 总行数
                if current_file:
                    current_file.total_lines = int(line[3:])
                    
            elif line.startswith("end_of_record"):
                # 记录结束
                if current_file:
                    files.append(current_file)
                    current_file = None
        
        self.files = files
        return files
    
    def generate_lcov_report(
        self, 
        output_dir: Path,
        source_dir: Path
    ) -> Path:
        """
        生成LCOV覆盖率报告
        
        Args:
            output_dir: 输出目录
            source_dir: 源代码目录
            
        Returns:
            报告目录
        """
        # 运行lcov收集数据
        info_file = output_dir / "coverage.info"
        
        cmd = [
            "lcov",
            "--capture",
            "--directory", str(self.build_dir),
            "--output-file", str(info_file)
        ]
        subprocess.run(cmd, capture_output=True)
        
        # 过滤外部文件
        filtered_info = output_dir / "coverage_filtered.info"
        cmd = [
            "lcov",
            "--remove", str(info_file),
            "/usr/*",
            "--output-file", str(filtered_info)
        ]
        subprocess.run(cmd, capture_output=True)
        
        # 生成HTML报告
        html_dir = output_dir / "html"
        cmd = [
            "genhtml",
            str(filtered_info),
            "--output-directory", str(html_dir),
            "--demangle-cpp"
        ]
        subprocess.run(cmd, capture_output=True)
        
        return html_dir
    
    def get_summary(self) -> Dict[str, Any]:
        """获取覆盖率汇总"""
        total_lines = sum(f.total_lines for f in self.files)
        covered_lines = sum(f.covered_lines for f in self.files)
        
        return {
            "total_files": len(self.files),
            "total_lines": total_lines,
            "covered_lines": covered_lines,
            "line_rate": covered_lines / total_lines if total_lines > 0 else 0.0,
            "files": [
                {
                    "path": f.file_path,
                    "line_rate": f.line_rate,
                    "covered_lines": f.covered_lines,
                    "total_lines": f.total_lines
                }
                for f in sorted(self.files, key=lambda x: x.line_rate)
            ]
        }
    
    def check_threshold(self, min_line_rate: float = 0.8) -> bool:
        """检查是否达到覆盖率阈值"""
        summary = self.get_summary()
        return summary["line_rate"] >= min_line_rate
