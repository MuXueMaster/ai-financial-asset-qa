@echo off
echo 启动 FinAsset QA 系统后端...
echo.

REM 激活 conda 环境并启动后端
call conda activate finasset-qa
if errorlevel 1 (
    echo 错误: 无法激活 conda 环境 'finasset-qa'
    echo 请确保已正确安装 Miniconda/Anaconda
    pause
    exit /b 1
)

echo 环境已激活，正在启动后端服务...
echo Python 版本:
python --version
echo.

cd backend
if not exist .env (
    echo 警告: 未找到 .env 文件，请从 .env.example 复制并配置
    pause
)

python main.py

pause