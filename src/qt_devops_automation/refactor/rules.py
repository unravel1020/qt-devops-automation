"""重构规则定义"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Dict, Any


class RefactoringRule(ABC):
    """重构规则基类"""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
    
    @abstractmethod
    def check(self, file_path: Path, content: str) -> List[Dict[str, Any]]:
        """检查文件是否需要重构"""
        pass
    
    @abstractmethod
    def apply(self, content: str) -> str:
        """应用重构"""
        pass


class ModernizeRule(RefactoringRule):
    """现代化C++规则"""
    
    def __init__(self):
        super().__init__("modernize", "C++11/14/17/20现代化")
        self.subrules = [
            "nullptr",
            "auto",
            "range-for",
            "lambda",
            "override"
        ]
    
    def check(self, file_path: Path, content: str) -> List[Dict[str, Any]]:
        issues = []
        
        # 检查NULL
        if "NULL" in content and "nullptr" not in content:
            issues.append({
                "type": "nullptr",
                "message": "使用了NULL，建议改用nullptr",
                "line": None
            })
        
        # 检查缺少override
        if "virtual " in content and "override" not in content:
            issues.append({
                "type": "override",
                "message": "虚函数应该标记为override",
                "line": None
            })
        
        return issues
    
    def apply(self, content: str) -> str:
        import re
        # 替换NULL
        content = re.sub(r'\bNULL\b', 'nullptr', content)
        return content


class PerformanceRule(RefactoringRule):
    """性能优化规则"""
    
    def __init__(self):
        super().__init__("performance", "性能优化")
    
    def check(self, file_path: Path, content: str) -> List[Dict[str, Any]]:
        issues = []
        
        # 检查按值传递
        import re
        for match in re.finditer(r'void\s+\w+\s*\(\s*(?:const\s+)?(QString|QByteArray|QVector)\s+(\w+)\s*\)', content):
            issues.append({
                "type": "pass-by-value",
                "message": f"参数应该使用const引用: {match.group(1)}",
                "line": None
            })
        
        return issues
    
    def apply(self, content: str) -> str:
        # 这采用更复杂的变换
        return content


class QtSpecificRule(RefactoringRule):
    """Qt特定规则"""
    
    def __init__(self):
        super().__init__("qt-specific", "Qt最佳实践")
    
    def check(self, file_path: Path, content: str) -> List[Dict[str, Any]]:
        issues = []
        
        # 检查旧式connect
        if "SIGNAL(" in content or "SLOT(" in content:
            issues.append({
                "type": "old-connect",
                "message": "使用了旧式SIGNAL/SLOT语法，建议改用函数指针",
                "line": None
            })
        
        # 检查Q_FOREACH
        if "Q_FOREACH" in content:
            issues.append({
                "type": "q-foreach",
                "message": "Q_FOREACH已弃用，建议使用range-based for",
                "line": None
            })
        
        return issues
    
    def apply(self, content: str) -> str:
        import re
        # 转换Q_FOREACH
        content = re.sub(r'Q_FOREACH\s*\(\s*([^,]+),\s*([^)]+)\s*\)', r'for (\1 : \2)', content)
        return content
