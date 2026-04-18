"""
部署器 - 自动部署到各种目标环境
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum


class DeployTargetType(Enum):
    LOCAL = "local"
    SSH = "ssh"
    DOCKER = "docker"
    CLOUD = "cloud"
    PACKAGE = "package"


@dataclass
class DeploymentTarget:
    """部署目标"""
    name: str
    type: DeployTargetType
    host: str
    path: str
    user: Optional[str] = None
    port: int = 22
    options: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.options is None:
            self.options = {}


class Deployer:
    """部署器"""
    
    def __init__(self, project_name: str, version: str):
        self.project_name = project_name
        self.version = version
        self.targets: List[DeploymentTarget] = []
    
    def add_target(self, target: DeploymentTarget) -> None:
        """添加部署目标"""
        self.targets.append(target)
    
    def deploy(
        self, 
        artifacts: List[Path], 
        target: DeploymentTarget
    ) -> bool:
        """部署到指定目标
        
        Args:
            artifacts: 部署文件列表
            target: 部署目标
            
        Returns:
            是否成功
        """
        if target.type == DeployTargetType.LOCAL:
            return self._deploy_local(artifacts, target)
        elif target.type == DeployTargetType.SSH:
            return self._deploy_ssh(artifacts, target)
        elif target.type == DeployTargetType.DOCKER:
            return self._deploy_docker(artifacts, target)
        elif target.type == DeployTargetType.PACKAGE:
            return self._create_package(artifacts, target)
        else:
            raise ValueError(f"不支持的部署类型: {target.type}")
    
    def _deploy_local(self, artifacts: List[Path], target: DeploymentTarget) -> bool:
        "本地部署"""
        deploy_dir = Path(target.path)
        deploy_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建版本子目录
        version_dir = deploy_dir / self.version
        version_dir.mkdir(exist_ok=True)
        
        for artifact in artifacts:
            if artifact.is_file():
                shutil.copy2(artifact, version_dir)
            elif artifact.is_dir():
                shutil.copytree(artifact, version_dir / artifact.name, dirs_exist_ok=True)
        
        return True
    
    def _deploy_ssh(self, artifacts: List[Path], target: DeploymentTarget) -> bool:
        "SSH部署"""
        user_prefix = f"{target.user}@" if target.user else ""
        remote_path = f"{user_prefix}{target.host}:{target.path}"
        
        for artifact in artifacts:
            cmd = [
                "scp",
                "-P", str(target.port),
                str(artifact),
                remote_path
            ]
            result = subprocess.run(cmd, capture_output=True)
            if result.returncode != 0:
                return False
        
        return True
    
    def _deploy_docker(
        self, 
        artifacts: List[Path], 
        target: DeploymentTarget
    ) -> bool:
        "Docker部署"""
        image_name = target.options.get("image", f"{self.project_name}:{self.version}")
        
        # 创建Dockerfile
        dockerfile_content = f"""FROM {target.options.get('base_image', 'ubuntu:22.04')}

# 安装Qt依赖
RUN apt-get update && apt-get install -y \\
    libqt6core6 \\
    libqt6gui6 \\
    libqt6widgets6 \\
    && rm -rf /var/lib/apt/lists/*

# 复制应用程序
COPY . /app/
WORKDIR /app

# 设置启动命令
CMD ["./{self.project_name}"]
"""
        
        build_dir = Path("/tmp/docker_build")
        build_dir.mkdir(exist_ok=True)
        
        # 写入Dockerfile
        dockerfile_path = build_dir / "Dockerfile"
        dockerfile_path.write_text(dockerfile_content)
        
        # 复制构建产物
        for artifact in artifacts:
            shutil.copy2(artifact, build_dir)
        
        # 构建镜像
        cmd = ["docker", "build", "-t", image_name, str(build_dir)]
        result = subprocess.run(cmd, capture_output=True)
        
        if result.returncode == 0 and target.options.get("push", False):
            # 推送到仓库
            registry = target.options.get("registry", "")
            if registry:
                full_name = f"{registry}/{image_name}"
                subprocess.run(["docker", "tag", image_name, full_name])
                subprocess.run(["docker", "push", full_name])
        
        return result.returncode == 0
    
    def _create_package(
        self, 
        artifacts: List[Path], 
        target: DeploymentTarget
    ) -> bool:
        "创建安装包"""
        package_type = target.options.get("type", "zip")
        output_dir = Path(target.path)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        package_name = f"{self.project_name}-{self.version}"
        
        if package_type == "zip":
            # 创建ZIP包
            output_file = output_dir / f"{package_name}.zip"
            cmd = ["zip", "-r", str(output_file)]
            for artifact in artifacts:
                cmd.append(str(artifact))
            result = subprocess.run(cmd, capture_output=True)
            return result.returncode == 0
            
        elif package_type == "tar.gz":
            output_file = output_dir / f"{package_name}.tar.gz"
            cmd = ["tar", "-czf", str(output_file)]
            for artifact in artifacts:
                cmd.append(str(artifact))
            result = subprocess.run(cmd, capture_output=True)
            return result.returncode == 0
            
        elif package_type == "deb":
            return self._create_deb_package(artifacts, output_dir)
            
        elif package_type == "rpm":
            return self._create_rpm_package(artifacts, output_dir)
        
        return False
    
    def _create_deb_package(
        self, 
        artifacts: List[Path], 
        output_dir: Path
    ) -> bool:
        "创建Debian包"""
        package_name = f"{self.project_name}_{self.version}_amd64"
        deb_dir = output_dir / package_name
        deb_dir.mkdir(exist_ok=True)
        
        # 创建目录结构
        debian_dir = deb_dir / "DEBIAN"
        debian_dir.mkdir(exist_ok=True)
        
        usr_bin = deb_dir / "usr/bin"
        usr_bin.mkdir(parents=True, exist_ok=True)
        
        # 创建control文件
        control_content = f"""Package: {self.project_name}
Version: {self.version}
Section: devel
Priority: optional
Architecture: amd64
Maintainer: DevOps Team <devops@example.com>
Description: {self.project_name} application
"""
        (debian_dir / "control").write_text(control_content)
        
        # 复制文件
        for artifact in artifacts:
            if artifact.is_file():
                shutil.copy2(artifact, usr_bin)
        
        # 构建包
        cmd = ["dpkg-deb", "--build", str(deb_dir)]
        result = subprocess.run(cmd, capture_output=True)
        
        return result.returncode == 0
    
    def _create_rpm_package(
        self, 
        artifacts: List[Path], 
        output_dir: Path
    ) -> bool:
        "创建RPM包"""
        # RPM包创建需要更复杂的设置
        # 这里是简化版本
        return False
