"""
构建系统 - 支持CMake和qmake
"""

import os
import shutil
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


class BuildType(Enum):
    DEBUG = "Debug"
    RELEASE = "Release"
    RELWITHDEBINFO = "RelWithDebInfo"
    MINSIZEREL = "MinSizeRel"


@dataclass
class BuildResult:
    """构建结果"""
    success: bool
    build_type: str
    output_dir: Path
    artifacts: List[Path] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    duration: float = 0.0


class CMakeBuilder:
    """CMake构建器"""
    
    def __init__(
        self,
        source_dir: Path,
        build_dir: Path,
        generator: str = "Ninja"
    ):
        self.source_dir = source_dir
        self.build_dir = build_dir
        self.generator = generator
        self.cmake_options: Dict[str, str] = {}
    
    def set_option(self, name: str, value: str) -> "CMakeBuilder":
        """设置CMake选项"""
        self.cmake_options[name] = value
        return self
    
    def configure(
        self,
        build_type: BuildType = BuildType.RELEASE,
        qt_dir: Optional[Path] = None
    ) -> bool:
        """配置构建"""
        # 确保构建目录存在
        self.build_dir.mkdir(parents=True, exist_ok=True)
        
        # 构建CMake命令
        cmd = [
            "cmake",
            "-S", str(self.source_dir),
            "-B", str(self.build_dir),
            f"-DCMAKE_BUILD_TYPE={build_type.value}",
            f"-G", self.generator
        ]
        
        # 添加Qt路径
        if qt_dir:
            cmd.append(f"-DQt6_DIR={qt_dir}/lib/cmake/Qt6")
        
        # 添加自定义选项
        for name, value in self.cmake_options.items():
            cmd.append(f"-D{name}={value}")
        
        # 执行配置
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        return result.returncode == 0
    
    def build(self, parallel_jobs: int = 4) -> BuildResult:
        """执行构建"""
        import time
        start_time = time.time()
        
        cmd = [
            "cmake",
            "--build", str(self.build_dir),
            "--parallel", str(parallel_jobs)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        # 解析输出
        warnings = []
        errors = []
        
        for line in result.stderr.split("\n"):
            if "warning:" in line.lower():
                warnings.append(line)
            elif "error:" in line.lower():
                errors.append(line)
        
        # 查找构建产物
        artifacts = self._find_artifacts()
        
        return BuildResult(
            success=result.returncode == 0,
            build_type=self._detect_build_type(),
            output_dir=self.build_dir,
            artifacts=artifacts,
            warnings=warnings,
            errors=errors,
            duration=time.time() - start_time
        )
    
    def install(self, install_dir: Path) -> bool:
        """安装构建结果"""
        cmd = [
            "cmake",
            "--install", str(self.build_dir),
            "--prefix", str(install_dir)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0
    
    def _detect_build_type(self) -> str:
        "检测构建类型"
        cmakecache = self.build_dir / "CMakeCache.txt"
        if cmakecache.exists():
            content = cmakecache.read_text()
            if "CMAKE_BUILD_TYPE:STRING=Debug" in content:
                return "Debug"
            elif "CMAKE_BUILD_TYPE:STRING=Release" in content:
                return "Release"
        return "Unknown"
    
    def _find_artifacts(self) -> List[Path]:
        "查找构建产物"
        artifacts = []
        
        # 查找可执行文件
        for ext in ["", ".exe", ".app"]:
            for path in self.build_dir.rglob(f"*{ext}"):
                if path.is_file() and os.access(path, os.X_OK):
                    artifacts.append(path)
        
        # 查找库文件
        for ext in [".so", ".dll", ".dylib", ".a", ".lib"]:
            artifacts.extend(self.build_dir.rglob(f"*{ext}"))
        
        return artifacts
    
    def clean(self) -> bool:
        "清理构建"""
        if self.build_dir.exists():
            shutil.rmtree(self.build_dir)
        return True


class QMakeBuilder:
    """qmake构建器"""
    
    def __init__(
        self,
        pro_file: Path,
        build_dir: Path
    ):
        self.pro_file = pro_file
        self.build_dir = build_dir
        self.qmake_options: List[str] = []
    
    def configure(
        self,
        build_type: BuildType = BuildType.RELEASE,
        qt_dir: Optional[Path] = None
    ) -> bool:
        """配置构建"""
        self.build_dir.mkdir(parents=True, exist_ok=True)
        
        cmd = ["qmake"]
        
        if build_type == BuildType.DEBUG:
            cmd.append("CONFIG+=debug")
        else:
            cmd.append("CONFIG+=release")
        
        cmd.extend(self.qmake_options)
        cmd.append(str(self.pro_file))
        
        env = os.environ.copy()
        if qt_dir:
            env["PATH"] = f"{qt_dir}/bin:{env.get('PATH', '')}"
        
        result = subprocess.run(cmd, cwd=self.build_dir, capture_output=True, text=True, env=env)
        return result.returncode == 0
    
    def build(self, parallel_jobs: int = 4) -> BuildResult:
        """执行构建"""
        import time
        start_time = time.time()
        
        # 检测make工具
        make_cmd = "make"
        if shutil.which("nmake"):
            make_cmd = "nmake"
        elif shutil.which("jom"):
            make_cmd = "jom"
        
        cmd = [make_cmd, f"-j{parallel_jobs}"]
        
        result = subprocess.run(cmd, cwd=self.build_dir, capture_output=True, text=True)
        
        warnings = []
        errors = []
        
        for line in result.stderr.split("\n"):
            if "warning:" in line.lower():
                warnings.append(line)
            elif "error:" in line.lower():
                errors.append(line)
        
        artifacts = self._find_artifacts()
        
        return BuildResult(
            success=result.returncode == 0,
            build_type="Release",  # qmake通常在.pro文件中指定
            output_dir=self.build_dir,
            artifacts=artifacts,
            warnings=warnings,
            errors=errors,
            duration=time.time() - start_time
        )
    
    def _find_artifacts(self) -> List[Path]:
        "查找构建产物"
        artifacts = []
        
        for ext in ["", ".exe", ".app", ".so", ".dll", ".dylib"]:
            for path in self.build_dir.rglob(f"*{ext}"):
                if path.is_file() and os.access(path, os.X_OK):
                    artifacts.append(path)
        
        return artifacts


class BuildManager:
    "构建管理器"""
    
    def __init__(self, project_config):
        self.config = project_config
        self.builder = None
    
    def create_builder(self, source_dir: Path, build_dir: Path) -> Any:
        "创建适当的构建器"""
        build_system = self.config.build.build_system
        
        if build_system == "cmake":
            self.builder = CMakeBuilder(source_dir, build_dir)
        elif build_system == "qmake":
            # 查找.pro文件
            pro_files = list(source_dir.glob("*.pro"))
            if pro_files:
                self.builder = QMakeBuilder(pro_files[0], build_dir)
        
        return self.builder
    
    def build_all(self, source_dir: Path, build_dir: Path) -> Dict[str, BuildResult]:
        "构建所有配置"""
        results = {}
        
        for build_type in self.config.build.build_types:
            type_dir = build_dir / build_type.lower()
            builder = self.create_builder(source_dir, type_dir)
            
            if builder:
                # 配置
                qt_dir = Path(os.environ.get("QT_DIR", "/usr/local/Qt"))
                builder.configure(BuildType(build_type), qt_dir)
                
                # 构建
                result = builder.build(self.config.test.parallel_jobs)
                results[build_type] = result
        
        return results
