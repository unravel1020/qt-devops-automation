"""配置管理 - 支持C++/Qt6项目配置"""

from pathlib import Path
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import yaml


class BuildConfig(BaseModel):
    """构建配置"""
    build_system: str = Field(default="cmake", pattern="^(cmake|qmake|meson)$")
    qt_version: str = "6.6.0"
    qt_modules: List[str] = Field(default_factory=lambda: ["Core", "Gui", "Widgets"])
    cmake_min_version: str = "3.16"
    c_standard: str = "17"
    cpp_standard: str = "20"
    build_dir: str = "build"
    install_dir: Optional[str] = None
    compiler_flags: List[str] = Field(default_factory=list)
    link_flags: List[str] = Field(default_factory=list)
    defines: Dict[str, str] = Field(default_factory=dict)
    
    # 构建类型
    build_types: List[str] = Field(default_factory=lambda: ["Debug", "Release"])
    default_build_type: str = "Release"


class TestConfig(BaseModel):
    """测试配置"""
    test_framework: str = Field(default="qttest", pattern="^(qttest|gtest|catch2|doctest)$")
    test_dir: str = "tests"
    unit_test_dir: str = "tests/unit"
    integration_test_dir: str = "tests/integration"
    auto_generate_tests: bool = True
    coverage_enabled: bool = True
    coverage_tool: str = Field(default="gcov", pattern="^(gcov|llvm-cov)$")
    valgrind_enabled: bool = False
    test_timeout: int = 300  # 秒
    parallel_jobs: int = 4


class CICDConfig(BaseModel):
    """CI/CD配置"""
    enabled: bool = True
    platforms: List[str] = Field(default_factory=lambda: ["ubuntu-latest", "windows-latest", "macos-latest"])
    triggers: List[str] = Field(default_factory=lambda: ["push", "pull_request"])
    artifacts: List[str] = Field(default_factory=list)
    deploy_targets: List[Dict[str, Any]] = Field(default_factory=list)
    docker_enabled: bool = False
    docker_image: Optional[str] = None


class DocConfig(BaseModel):
    """文档配置"""
    tool: str = Field(default="doxygen", pattern="^(doxygen|qdoc|standardese)$")
    output_dir: str = "docs/generated"
    config_file: str = "Doxyfile"
    auto_generate: bool = True
    include_private: bool = False
    generate_qhp: bool = True  # Qt Help 文件
    generate_markdown: bool = True
    generate_html: bool = True


class RefactorConfig(BaseModel):
    """重构配置"""
    enabled: bool = True
    clang_tidy_enabled: bool = True
    clang_tidy_checks: List[str] = Field(default_factory=lambda: [
        "cppcoreguidelines-*",
        "modernize-*",
        "performance-*",
        "readability-*",
        "bugprone-*"
    ])
    clazy_enabled: bool = True  # Qt专属检查
    clazy_checks: List[str] = Field(default_factory=lambda: [
        "level2",
        "qstring-allocations",
        "function-args-by-ref",
        "returning-data-from-temporary"
    ])
    auto_apply_safe_fixes: bool = False


class QtProjectConfig(BaseModel):
    """Qt项目完整配置"""
    
    # 基本信息
    name: str
    version: str = "1.0.0"
    description: str = ""
    root_dir: Path = Field(default=Path("."))
    
    # 源代码配置
    source_dirs: List[str] = Field(default_factory=lambda: ["src"])
    header_dirs: List[str] = Field(default_factory=lambda: ["include"])
    resource_files: List[str] = Field(default_factory=list)
    
    # 子模块配置
    build: BuildConfig = Field(default_factory=BuildConfig)
    test: TestConfig = Field(default_factory=TestConfig)
    cicd: CICDConfig = Field(default_factory=CICDConfig)
    doc: DocConfig = Field(default_factory=DocConfig)
    refactor: RefactorConfig = Field(default_factory=RefactorConfig)
    
    # 扩展配置
    extra: Dict[str, Any] = Field(default_factory=dict)
    
    @classmethod
    def from_yaml(cls, path: Path) -> "QtProjectConfig":
        """从YAML文件加载配置"""
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return cls(**data)
    
    def to_yaml(self, path: Path) -> None:
        """保存配置到YAML文件"""
        data = self.model_dump()
        # 转换Path为字符串
        data['root_dir'] = str(data['root_dir']) if data.get('root_dir') else '.'
        
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
    
    def get_source_files(self) -> List[Path]:
        """获取所有源代码文件"""
        files = []
        for src_dir in self.source_dirs:
            dir_path = self.root_dir / src_dir
            if dir_path.exists():
                files.extend(dir_path.rglob("*.cpp"))
                files.extend(dir_path.rglob("*.cc"))
                files.extend(dir_path.rglob("*.cxx"))
        return files
    
    def get_header_files(self) -> List[Path]:
        """获取所有头文件"""
        files = []
        for hdr_dir in self.header_dirs:
            dir_path = self.root_dir / hdr_dir
            if dir_path.exists():
                files.extend(dir_path.rglob("*.h"))
                files.extend(dir_path.rglob("*.hpp"))
                files.extend(dir_path.rglob("*.hh"))
        return files
