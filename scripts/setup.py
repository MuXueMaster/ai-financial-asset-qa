#!/usr/bin/env python3
"""
项目初始化脚本
自动配置开发环境和依赖
"""
import os
import sys
import subprocess
import shutil
from pathlib import Path


def run_command(command, description):
    """执行命令并处理结果"""
    print(f"🔧 {description}")
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, check=True)
        print(f"✅ {description} - 成功")
        return result.stdout
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} - 失败: {e.stderr}")
        return None


def check_python_version():
    """检查 Python 版本"""
    print("🐍 检查 Python 版本...")
    version = sys.version_info
    if version.major == 3 and version.minor >= 11:
        print(f"✅ Python 版本: {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"❌ Python 版本过低: {version.major}.{version.minor}.{version.micro}")
        print("需要 Python 3.11 或更高版本")
        return False


def setup_virtual_env():
    """设置虚拟环境"""
    print("🌱 设置虚拟环境...")
    
    # 检查是否在 conda 环境中
    if 'CONDA_DEFAULT_ENV' in os.environ:
        print("✅ 已在 Conda 环境中")
        return True
    
    # 创建虚拟环境
    if not os.path.exists("venv"):
        run_command("python -m venv venv", "创建虚拟环境")
    
    print("💡 激活虚拟环境: source venv/bin/activate (Linux/Mac) 或 venv\\Scripts\\activate (Windows)")
    return True


def install_dependencies():
    """安装依赖包"""
    print("📦 安装依赖包...")
    
    # 安装后端依赖
    if os.path.exists("backend/requirements.txt"):
        run_command(
            "pip install -r backend/requirements.txt",
            "安装后端依赖"
        )
    
    # 安装前端依赖
    if os.path.exists("frontend/package.json"):
        run_command(
            "cd frontend && npm install",
            "安装前端依赖"
        )
    
    return True


def setup_environment():
    """设置环境配置"""
    print("⚙️ 设置环境配置...")
    
    env_file = Path("backend/.env")
    env_example = Path("backend/config/.env.example")
    
    if not env_file.exists():
        if env_example.exists():
            shutil.copy(env_example, env_file)
            print("✅ 已创建 .env 配置文件")
            print("⚠️  请编辑 backend/.env 文件，填入你的 OpenAI API Key")
        else:
            print("❌ 未找到配置模板文件")
            return False
    else:
        print("✅ .env 配置文件已存在")
    
    return True


def create_directories():
    """创建必要的目录"""
    print("📁 创建项目目录...")
    
    directories = [
        "data",
        "data/chroma_db", 
        "data/knowledge_base",
        "logs",
        "docs",
        "tests"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        print(f"✅ 创建目录: {directory}")
    
    return True


def setup_git():
    """设置 Git 仓库"""
    print("🔧 设置 Git 仓库...")
    
    if not os.path.exists(".git"):
        run_command("git init", "初始化 Git 仓库")
        
        # 创建 .gitignore
        gitignore_content = """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg
MANIFEST

# Virtual environments
venv/
env/
ENV/

# IDEs
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db

# Project specific
.env
backend/chroma_db/
logs/
*.log

# Node.js
node_modules/
frontend/dist/
frontend/.nuxt/
frontend/.output/
"""
        
        with open(".gitignore", "w") as f:
            f.write(gitignore_content)
        
        print("✅ 已创建 .gitignore 文件")
    else:
        print("✅ Git 仓库已存在")
    
    return True


def run_tests():
    """运行测试"""
    print("🧪 运行测试...")
    
    # Python 测试
    if os.path.exists("tests"):
        run_command("python -m pytest tests/ -v", "运行后端测试")
    
    # 前端测试
    if os.path.exists("frontend/package.json"):
        run_command("cd frontend && npm test", "运行前端测试")
    
    return True


def main():
    """主函数"""
    print("🚀 Financial Asset QA System - 项目初始化")
    print("=" * 50)
    
    # 检查系统要求
    if not check_python_version():
        sys.exit(1)
    
    # 设置项目结构
    create_directories()
    setup_git()
    
    # 设置开发环境
    setup_virtual_env()
    install_dependencies()
    setup_environment()
    
    print("\n" + "=" * 50)
    print("🎉 项目初始化完成！")
    print("\n📋 下一步:")
    print("1. 编辑 backend/.env 文件，配置 OpenAI API Key")
    print("2. 激活虚拟环境:")
    print("   - Conda: conda activate finasset-qa")
    print("   - Python: source venv/bin/activate")
    print("3. 启动后端服务:")
    print("   python backend/main.py")
    print("4. 启动前端服务:")
    print("   cd frontend && npm run dev")
    print("5. 访问应用: http://localhost:5173")
    print("\n📖 更多信息请查看 README.md")


if __name__ == "__main__":
    main()