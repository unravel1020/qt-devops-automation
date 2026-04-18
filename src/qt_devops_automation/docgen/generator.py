"""
文档生成器 - 统一接口
"""

from pathlib import Path
from typing import Dict, Any, Optional


class DocGenerator:
    """文档生成器"""
    
    def __init__(self, project_config):
        self.config = project_config
        self.backend = None
        
        # 初始化后端
        if project_config.doc.tool == "doxygen":
            from .doxygen import DoxygenGenerator
            self.backend = DoxygenGenerator(project_config)
        elif project_config.doc.tool == "qdoc":
            from .qdoc import QDocGenerator
            self.backend = QDocGenerator(project_config)
    
    def generate(self, project_path: Path) -> Path:
        """生成文档"""
        if self.backend:
            return self.backend.generate(project_path)
        return None
    
    def generate_user_manual(self, output_path: Path) -> Path:
        """生成用户手册"""
        # 基于项目信息生成Markdown格式手册
        content = f"""# {self.config.name} 用户手册

## 版本: {self.config.version}

{self.config.description}

## 目录

1. [安装指南](installation.md)
2. [快速开始](quickstart.md)
3. [API参考](api/index.html)
4. [常见问题](faq.md)

## 简介

本文档提供了{self.config.name}的完整使用指南。

### 系统要求

- Qt {self.config.build.qt_version}
- CMake {self.config.build.cmake_min_version}
- C++{self.config.build.cpp_standard}

### 功能特点

- 基于Qt6的现代框架
- 跨平台支持
- 完善的测试覆盖

---
*自动生成于 Qt DevOps Automation*
"""
        
        manual_path = output_path / "user_manual.md"
        manual_path.write_text(content, encoding="utf-8")
        
        return manual_path
    
    def generate_api_changelog(self, output_path: Path, commits: list = None) -> Path:
        """生成API变更日志"""
        content = f"""# API变更日志

## 版本 {self.config.version}

### 新特性
- 初始版本发布

### 修复
- 无

### 已弃用
- 无

### 不兼容变更
- 无

---
*自动生成于 Qt DevOps Automation*
"""
        
        changelog_path = output_path / "API_CHANGELOG.md"
        changelog_path.write_text(content, encoding="utf-8")
        
        return changelog_path
