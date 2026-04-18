"""
CI/CD流水线 - GitHub Actions/GitLab CI配置生成
"""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional
from jinja2 import Template


class CICDPipeline:
    """CI/CD流水线生成器"""
    
    GITHUB_ACTIONS_TEMPLATE = '''name: CI/CD Pipeline

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main ]

env:
  QT_VERSION: {{ qt_version }}

jobs:
{% for platform in platforms %}
  build-{{ platform }}:
    runs-on: {{ platform }}
    
    steps:
    - uses: actions/checkout@v4
    
    - name: Setup Qt
      uses: jurplel/install-qt-action@v3
      with:
        version: ${% raw %}{{ env.QT_VERSION }}{% endraw %}
        modules: {{ qt_modules | join(',') }}
    
    - name: Configure CMake
      run: cmake -B build -S . -DCMAKE_BUILD_TYPE=Release
    
    - name: Build
      run: cmake --build build --config Release --parallel 4
    
    - name: Run Tests
      run: |
        cd build
        ctest --output-on-failure -j4
      env:
        QT_QPA_PLATFORM: offscreen
    
    {% if coverage %}
    - name: Coverage
      run: |
        lcov --capture --directory build --output-file coverage.info
        lcov --remove coverage.info '/usr/*' --output-file coverage.info
        genhtml coverage.info --output-directory coverage_report
    
    - name: Upload Coverage
      uses: codecov/codecov-action@v3
      with:
        files: coverage.info
    {% endif %}
    
    - name: Upload Artifacts
      uses: actions/upload-artifact@v3
      with:
        name: build-{{ platform }}
        path: build/bin

{% endfor %}
{% if deploy %}
  deploy:
    needs: [{% for platform in platforms %}build-{{ platform }}{% if not loop.last %}, {% endif %}{% endfor %}]
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    
    steps:
    - name: Download Artifacts
      uses: actions/download-artifact@v3
    
    - name: Deploy
      run: |
        # 添加部署脚本
        echo "Deploying..."
{% endif %}
'''

    GITLAB_CI_TEMPLATE = '''stages:
  - build
  - test
  - deploy

variables:
  QT_VERSION: "{{ qt_version }}"

{% for platform in platforms %}
build:{{ platform }}:
  stage: build
  image: ubuntu:22.04
  script:
    - apt-get update && apt-get install -y build-essential cmake qt6-base-dev
    - cmake -B build -S . -DCMAKE_BUILD_TYPE=Release
    - cmake --build build --parallel 4
  artifacts:
    paths:
      - build/
    expire_in: 1 hour

{% endfor %}
test:
  stage: test
  needs: [build:ubuntu-latest]
  script:
    - cd build
    - ctest --output-on-failure
  coverage: '/TOTAL.*\\s+(\\d+%)$/'

deploy:
  stage: deploy
  only:
    - main
  script:
    - echo "Deploying application..."
'''

    def __init__(self, config):
        self.config = config
    
    def generate_github_actions(self, output_path: Path) -> Path:
        """生成GitHub Actions配置"""
        template = Template(self.GITHUB_ACTIONS_TEMPLATE)
        
        content = template.render(
            qt_version=self.config.build.qt_version,
            qt_modules=self.config.build.qt_modules,
            platforms=self.config.cicd.platforms,
            coverage=self.config.test.coverage_enabled,
            deploy=len(self.config.cicd.deploy_targets) > 0
        )
        
        # 创建目录
        workflow_dir = output_path / ".github" / "workflows"
        workflow_dir.mkdir(parents=True, exist_ok=True)
        
        # 写入文件
        workflow_file = workflow_dir / "ci.yml"
        workflow_file.write_text(content, encoding="utf-8")
        
        return workflow_file
    
    def generate_gitlab_ci(self, output_path: Path) -> Path:
        """生成GitLab CI配置"""
        template = Template(self.GITLAB_CI_TEMPLATE)
        
        content = template.render(
            qt_version=self.config.build.qt_version,
            qt_modules=self.config.build.qt_modules,
            platforms=self.config.cicd.platforms
        )
        
        ci_file = output_path / ".gitlab-ci.yml"
        ci_file.write_text(content, encoding="utf-8")
        
        return ci_file
    
    def generate_dockerfile(self, output_path: Path, build_target: str = "app") -> Path:
        """生成Dockerfile"""
        dockerfile_content = f'''# 多阶段构建Dockerfile
FROM ubuntu:22.04 AS builder

# 安装构建依赖
RUN apt-get update && apt-get install -y \\
    build-essential \\
    cmake \\
    ninja-build \\
    qt6-base-dev \\
    qt6-tools-dev \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY . .

# 构建
RUN cmake -B build -S . -G Ninja -DCMAKE_BUILD_TYPE=Release \\
    && cmake --build build --parallel

# 运行时镜像
FROM ubuntu:22.04 AS runtime

RUN apt-get update && apt-get install -y \\
    libqt6core6 \\
    libqt6gui6 \\
    libqt6widgets6 \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=builder /build/build/bin/{build_target} .

CMD ["./{build_target}"]
'''
        dockerfile = output_path / "Dockerfile"
        dockerfile.write_text(dockerfile_content, encoding="utf-8")
        
        return dockerfile
    
    def generate_all(self, output_path: Path) -> Dict[str, Path]:
        """生成所有CI/CD配置"""
        generated = {}
        
        # GitHub Actions
        if (output_path / ".git").exists() or os.environ.get("GITHUB_ACTIONS"):
            generated["github_actions"] = self.generate_github_actions(output_path)
        
        # GitLab CI
        if os.environ.get("GITLAB_CI"):
            generated["gitlab_ci"] = self.generate_gitlab_ci(output_path)
        
        # Dockerfile
        generated["dockerfile"] = self.generate_dockerfile(output_path)
        
        return generated
