"""
Qt项目管理 - 管理C++/Qt6项目的构建、测试和分析"""

import os
import subprocess
from pathlib import Path
from typing import List, Optional, Dict, Any, Callable
from dataclasses import dataclass, field
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .config import QtProjectConfig
from .events import EventEmitter


console = Console()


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


@dataclass
class AnalysisResult:
    """代码分析结果"""
    files_analyzed: int
    issues_found: int
    issues_by_category: Dict[str, int] = field(default_factory=dict)
    suggestions: List[Dict[str, Any]] = field(default_factory=list)


class QtProject:
    """Qt项目管理类"""
    
    def __init__(self, config: QtProjectConfig):
        self.config = config
        self.root_dir = Path(config.root_dir).resolve()
        self.events = EventEmitter()
        
    def detect_build_system(self) -> str:
        """检测项目使用的构建系统"""
        if (self.root_dir / "CMakeLists.txt").exists():
            return "cmake"
        elif (self.root_dir / ".pro").exists() or (self.root_dir / "*.pro").exists():
            return "qmake"
        elif (self.root_dir / "meson.build").exists():
            return "meson"
        return "unknown"
    
    def detect_qt_modules(self) -> List[str]:
        """检测项目使用的Qt模块"""
        modules = set()
        
        for header in self.config.get_header_files():
            content = header.read_text(encoding="utf-8", errors="ignore")
            # 检查Qt头文件引用
            for line in content.split("\n"):
                if line.strip().startswith("#include <Q"):
                    # 提取类名并映射到模块
                    class_name = line.strip().replace("#include <", "").replace(">", "").strip()
                    module = self._map_class_to_module(class_name)
                    if module:
                        modules.add(module)
                elif "QT +=" in line:
                    # qmake .pro文件中的模块宣告
                    parts = line.split("QT +=")
                    if len(parts) > 1:
                        for mod in parts[1].split():
                            modules.add(mod.strip())
        
        return sorted(list(modules))
    
    def _map_class_to_module(self, class_name: str) -> Optional[str]:
        "将Qt类名映射到模块名"
        module_mapping = {
            # QtCore
            "QObject": "Core",
            "QString": "Core",
            "QList": "Core",
            "QVector": "Core",
            "QMap": "Core",
            "QHash": "Core",
            "QVariant": "Core",
            "QSettings": "Core",
            "QTimer": "Core",
            "QThread": "Core",
            "QDebug": "Core",
            "QFile": "Core",
            "QDir": "Core",
            "QIODevice": "Core",
            "QByteArray": "Core",
            "QDate": "Core",
            "QTime": "Core",
            "QDateTime": "Core",
            # QtGui
            "QImage": "Gui",
            "QPixmap": "Gui",
            "QColor": "Gui",
            "QFont": "Gui",
            "QPainter": "Gui",
            "QIcon": "Gui",
            "QCursor": "Gui",
            "QKeyEvent": "Gui",
            "QMouseEvent": "Gui",
            # QtWidgets
            "QApplication": "Widgets",
            "QWidget": "Widgets",
            "QMainWindow": "Widgets",
            "QDialog": "Widgets",
            "QPushButton": "Widgets",
            "QLabel": "Widgets",
            "QLineEdit": "Widgets",
            "QTextEdit": "Widgets",
            "QComboBox": "Widgets",
            "QListWidget": "Widgets",
            "QTreeWidget": "Widgets",
            "QTableWidget": "Widgets",
            "QVBoxLayout": "Widgets",
            "QHBoxLayout": "Widgets",
            "QGridLayout": "Widgets",
            "QMenu": "Widgets",
            "QToolBar": "Widgets",
            "QStatusBar": "Widgets",
            # QtNetwork
            "QTcpSocket": "Network",
            "QTcpServer": "Network",
            "QUdpSocket": "Network",
            "QNetworkAccessManager": "Network",
            "QNetworkReply": "Network",
            "QNetworkRequest": "Network",
            # QtSql
            "QSqlDatabase": "Sql",
            "QSqlQuery": "Sql",
            "QSqlTableModel": "Sql",
            # QtXml
            "QDomDocument": "Xml",
            "QDomElement": "Xml",
            # QtJson (QtCore中)
            "QJsonDocument": "Core",
            "QJsonObject": "Core",
            "QJsonArray": "Core",
            # QtConcurrent
            "QtConcurrent": "Concurrent",
            # QtTest
            "QTest": "Test",
        }
        
        # 移除Q前缀进行查找
        base_name = class_name
        if base_name.startswith("Q"):
            base_name = base_name[1:]
        
        for key, module in module_mapping.items():
            if class_name == key or (class_name.startswith("Q") and key.endswith(class_name[1:])):
                return module
        
        return None
    
    def run_command(
        self, 
        cmd: List[str], 
        cwd: Optional[Path] = None,
        env: Optional[Dict[str, str]] = None,
        capture_output: bool = True
    ) -> subprocess.CompletedProcess:
        """运行命令并返回结果"""
        working_dir = cwd or self.root_dir
        
        # 设置Qt环境变量
        run_env = os.environ.copy()
        if env:
            run_env.update(env)
        
        # 添加Qt到PATH
        qt_dir = run_env.get("QT_DIR", "")
        if qt_dir:
            run_env["PATH"] = f"{qt_dir}/bin:{run_env.get('PATH', '')}"
        
        self.events.emit("command.start", {"cmd": cmd, "cwd": str(working_dir)})
        
        result = subprocess.run(
            cmd,
            cwd=working_dir,
            env=run_env,
            capture_output=capture_output,
            text=True
        )
        
        self.events.emit("command.end", {
            "cmd": cmd,
            "returncode": result.returncode,
            "stdout": result.stdout if capture_output else "",
            "stderr": result.stderr if capture_output else ""
        })
        
        return result
    
    def find_executables(self) -> List[Path]:
        """查找构建产生的可执行文件"""
        build_dir = self.root_dir / self.config.build.build_dir
        executables = []
        
        if not build_dir.exists():
            return executables
        
        # 在各平台上查找可执行文件
        for ext in ["", ".exe", ".app"]:
            for path in build_dir.rglob(f"*{ext}"):
                if path.is_file() and os.access(path, os.X_OK):
                    executables.append(path)
        
        return executables
    
    def get_test_executables(self) -> List[Path]:
        """获取测试可执行文件"""
        all_execs = self.find_executables()
        test_execs = []
        
        for exe in all_execs:
            name = exe.stem.lower()
            # 检测测试命名模式
            if any(pattern in name for pattern in ["test", "_test", "unittest"]):
                test_execs.append(exe)
        
        return test_execs
