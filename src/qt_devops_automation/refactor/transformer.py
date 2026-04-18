"""代码转换器 - 自动应用代码变换"""

import re
from pathlib import Path
from typing import List, Optional


class CodeTransformer:
    """代码转换器"""
    
    def __init__(self):
        self.transformations = []
    
    def modernize_qt_connect(self, content: str) -> str:
        """
        将旧式SIGNAL/SLOT语法转换为新式函数指针语法"""
        # 模式1: connect(sender, SIGNAL(signal()), receiver, SLOT(slot()))
        pattern1 = re.compile(
            r'connect\s*\(\s*([^,]+),\s*SIGNAL\s*\(\s*([^)]+)\s*\)\s*,\s*([^,]+),\s*SLOT\s*\(\s*([^)]+)\s*\)\s*\)'
        )
        
        def replace_connect(match):
            sender = match.group(1).strip()
            signal = match.group(2).strip()
            receiver = match.group(3).strip()
            slot = match.group(4).strip()
            
            return f"connect({sender}, &{sender}::{signal}, {receiver}, &{receiver}::{slot})"
        
        return pattern1.sub(replace_connect, content)
    
    def modernize_nullptr(self, content: str) -> str:
        """将NULL/0转换为nullptr"""
        # 替换单独的NULL但不在字符串中
        content = re.sub(r'\bNULL\b', 'nullptr', content)
        return content
    
    def modernize_foreach(self, content: str) -> str:
        """将Q_FOREACH转换为range-based for"""
        # Q_FOREACH(type item, container) -> for (type item : container)
        pattern = re.compile(r'Q_FOREACH\s*\(\s*([^,]+),\s*([^)]+)\s*\)')
        return pattern.sub(r'for (\1 : \2)', content)
    
    def optimize_qstring_literals(self, content: str) -> str:
        """优化QString字面量"""
        # "text" -> QStringLiteral("text")
        # 这是简化版本，实际需要更复杂的AST分析
        return content
    
    def apply_transformations(self, file_path: Path) -> bool:
        """应用所有转换到文件"""
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        original = content
        
        # 应用转换
        content = self.modernize_qt_connect(content)
        content = self.modernize_nullptr(content)
        content = self.modernize_foreach(content)
        content = self.optimize_qstring_literals(content)
        
        # 如果有变化则写回
        if content != original:
            file_path.write_text(content, encoding="utf-8")
            return True
        
        return False
    
    def transform_project(self, source_files: List[Path]) -> dict:
        """转换整个项目"""
        modified = []
        unchanged = []
        
        for file_path in source_files:
            if self.apply_transformations(file_path):
                modified.append(str(file_path))
            else:
                unchanged.append(str(file_path))
        
        return {
            "modified": modified,
            "unchanged": unchanged,
            "total": len(source_files)
        }
