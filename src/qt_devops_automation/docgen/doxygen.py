"""
Doxygen文档生成器
"""

import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional


class DoxygenGenerator:
    """Doxygen文档生成器"""
    
    DOXYFILE_TEMPLATE = '''# Doxygen 配置文件
PROJECT_NAME           = "{{ project_name }}"
PROJECT_NUMBER         = "{{ version }}"
PROJECT_BRIEF          = "{{ description }}"

OUTPUT_DIRECTORY       = {{ output_dir }}
CREATE_SUBDIRS         = YES

INPUT                  = {{ input_dirs | join(' ') }}
FILE_PATTERNS          = *.h *.hpp *.cpp *.c *.cc *.cxx
RECURSIVE              = YES

EXTRACT_ALL            = {{ extract_all }}
EXTRACT_PRIVATE        = {{ extract_private }}
EXTRACT_STATIC         = YES

GENERATE_HTML          = {{ generate_html }}
HTML_OUTPUT            = html
GENERATE_LATEX         = NO

{% if generate_qhp %}
GENERATE_QHP           = YES
QHP_NAMESPACE          = com.example.{{ project_name }}
QHP_VIRTUAL_FOLDER     = doc
QHG_LOCATION           = qhelpgenerator
{% endif %}

{% if generate_markdown %}
GENERATE_MARKDOWN      = YES
MARKDOWN_SUPPORT       = YES
{% endif %}

SOURCE_BROWSER         = YES
INLINE_SOURCES         = NO

REFERENCED_BY_RELATION = YES
REFERENCES_RELATION    = YES

ALPHABETICAL_INDEX     = YES
COLS_IN_ALPHA_INDEX    = 5

HTML_DYNAMIC_SECTIONS  = YES
HTML_INDEX_NUM_ENTRIES = 100

SEARCHENGINE           = YES
SERVER_BASED_SEARCH    = NO

# C++
OPTIMIZE_OUTPUT_FOR_C  = NO
OPTIMIZE_OUTPUT_JAVA   = NO
BUILTIN_STL_SUPPORT    = YES
CPP_CLI_SUPPORT        = NO
SIP_SUPPORT            = NO

# Qt特定
QT_AUTOBRIEF           = YES
MULTILINE_CPP_IS_BRIEF = YES

# 预警和错误
QUIET                  = NO
WARNINGS               = YES
WARN_IF_UNDOCUMENTED   = YES
WARN_IF_DOC_ERROR      = YES
'''
    
    def __init__(self, project_config):
        self.config = project_config
        self.doxygen_path = "doxygen"
    
    def generate_doxyfile(self, output_path: Path) -> Path:
        """生成Doxyfile配置"""
        from jinja2 import Template
        
        template = Template(self.DOXYFILE_TEMPLATE)
        
        content = template.render(
            project_name=self.config.name,
            version=self.config.version,
            description=self.config.description,
            output_dir=self.config.doc.output_dir,
            input_dirs=self.config.source_dirs + self.config.header_dirs,
            extract_all="YES" if self.config.doc.include_private else "NO",
            extract_private="YES" if self.config.doc.include_private else "NO",
            generate_html="YES" if self.config.doc.generate_html else "NO",
            generate_qhp=self.config.doc.generate_qhp,
            generate_markdown=self.config.doc.generate_markdown
        )
        
        doxyfile = output_path / self.config.doc.config_file
        doxyfile.write_text(content, encoding="utf-8")
        
        return doxyfile
    
    def run_doxygen(self, doxyfile: Path) -> bool:
        """运行Doxygen生成文档"""
        result = subprocess.run(
            [self.doxygen_path, str(doxyfile)],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    
    def generate(self, project_path: Path) -> Path:
        """完整生成文档流程"""
        # 生成配置文件
        doxyfile = self.generate_doxyfile(project_path)
        
        # 运行Doxygen
        if self.run_doxygen(doxyfile):
            output_dir = project_path / self.config.doc.output_dir
            return output_dir / "html"
        
        return None
    
    def check_documentation_coverage(self) -> Dict[str, Any]:
        """检查文档覆盖率"""
        import re
        
        undocumented = []
        documented = []
        
        # 扫描头文件
        for header_dir in self.config.header_dirs:
            dir_path = self.config.root_dir / header_dir
            if dir_path.exists():
                for header in dir_path.rglob("*.h"):
                    content = header.read_text(encoding="utf-8", errors="ignore")
                    
                    # 简单检查类是否有文档
                    class_pattern = re.compile(r'/\*\*[\s\S]*?\*/\s*class\s+\w+')
                    classes = re.findall(r'class\s+(\w+)', content)
                    documented_classes = class_pattern.findall(content)
                    
                    for cls in classes:
                        if any(cls in doc for doc in documented_classes):
                            documented.append(f"{header}:{cls}")
                        else:
                            undocumented.append(f"{header}:{cls}")
        
        total = len(documented) + len(undocumented)
        coverage = len(documented) / total if total > 0 else 0.0
        
        return {
            "total_items": total,
            "documented": len(documented),
            "undocumented": len(undocumented),
            "coverage": coverage,
            "undocumented_items": undocumented[:20]  # 只显示前20个
        }
