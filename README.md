# Qt DevOps Automation

C++/Qt6项目智能化开发运维自动化工具链

## 功能特性

### 1. 自动化测试 (AutoTest)
- 智能分析C++头文件生成Qt Test单元测试
- 支持Google Test集成测试
- 自动发现潜在Bug（静态分析）
- 测试覆盖率统计报告

### 2. CI/CD流水线 (CICD)
- CMake/qmake构建自动化
- 自动生成GitHub Actions/GitLab CI配置
- 多平台编译（Windows/Linux/macOS）
- Docker镜像构建和部署

### 3. 文档自动生成 (DocGen)
- Doxygen API文档自动生成
- Qt Help文件(.qhp)生成
- 用户手册自动生成
- 文档覆盖率检查

### 4. 智能代码重构 (Refactor)
- Clang-Tidy集成（C++最佳实践检查）
- Clazy集成（Qt特定检查）
- 自动应用代码现代化转换
- 性能优化建议

## 安装

```bash
# 克隆仓库
git clone https://github.com/example/qt-devops-automation.git
cd qt-devops-automation

# 安装依赖
pip install -e ".[dev]"

# 安装系统依赖
# Ubuntu/Debian
sudo apt-get install -y clang clang-tidy doxygen lcov

# macOS
brew install clang-format doxygen lcov
```

## 快速开始

### 1. 初始化项目

```bash
qtdo init --name MyQtProject --qt-version 6.6.0 --build-system cmake
```

这会创建 `qt-devops.yaml` 配置文件。

### 2. 自动生成测试

```bash
# 分析头文件并生成Qt Test测试
qtdo generate-tests --framework qttest --output-dir tests/auto

# 或Google Test
qtdo generate-tests --framework gtest
```

### 3. 运行测试

```bash
# 构建项目后
qtdo run-tests --test-dir build/tests --framework qttest
```

### 4. 设置CI/CD

```bash
# 生成GitHub Actions配置
qtdo setup-ci --platform ubuntu-latest --platform windows-latest --platform macos-latest

# 生成Dockerfile
qtdo setup-ci --deploy
```

### 5. 生成文档

```bash
# 生成Doxygen文档
qtdo generate-docs --tool doxygen

# 生成并启动预览服务器
qtdo generate-docs --tool doxygen --serve
```

### 6. 代码重构分析

```bash
# 仅分析
qtdo refactor --check

# 分析并应用自动修复
qtdo refactor --apply
```

### 7. 执行完整流水线

```bash
qtdo pipeline
```

## 配置文件

示例 `qt-devops.yaml`:

```yaml
name: MyQtProject
version: 1.0.0
description: 我的Qt6项目

source_dirs:
  - src
header_dirs:
  - include

build:
  build_system: cmake
  qt_version: "6.6.0"
  qt_modules:
    - Core
    - Gui
    - Widgets
    - Network
  cmake_min_version: "3.16"
  cpp_standard: "20"
  build_types:
    - Debug
    - Release

test:
  test_framework: qttest
  auto_generate_tests: true
  coverage_enabled: true

cicd:
  enabled: true
  platforms:
    - ubuntu-latest
    - windows-latest
    - macos-latest

doc:
  tool: doxygen
  auto_generate: true
  generate_qhp: true

refactor:
  enabled: true
  clang_tidy_enabled: true
  clazy_enabled: true
  auto_apply_safe_fixes: false
```

## 目录结构

```
qt-devops-automation/
├── src/
│   └── qt_devops_automation/
│       ├── autotest/      # 自动化测试
│       ├── cicd/          # CI/CD流水线
│       ├── core/          # 核心框架
│       ├── docgen/        # 文档生成
│       ├── refactor/      # 代码重构
│       ├── utils/         # 工具函数
│       └── cli.py         # CLI入口
├── tests/             # 测试套件
├── examples/          # 示例项目
├── docs/              # 文档
├── pyproject.toml     # 项目配置
└── README.md          # 本文件
```

## 常见问题

### Q: 如何与现有项目集成？

A: 在现有Qt项目根目录运行 `qtdo init`，然后根据需要选择性地运行其他命令。

### Q: 支持哪些Qt版本？

A: 主要支持Qt6，部分功能也支持Qt5。

### Q: 是否支持Windows？

A: 支持，但部分功能（如lcov覆盖率）需要Windows版本的工具。

## 贡献

欢迎提交Issue和Pull Request！

## 许可证

MIT License
