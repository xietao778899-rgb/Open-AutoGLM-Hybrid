@echo off
chcp 65001 >nul
title AutoGLM API Server

echo ============================================================
echo   AutoGLM API Server
echo ============================================================
echo.

cd /d "%~dp0"

:: 检查 Python
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 未安装，请先安装 Python 3.8+
    pause
    exit /b 1
)

echo [INFO] 使用 Python:
python --version

:: 检查依赖
python -c "import fastapi" >nul 2>&1
if errorlevel 1 (
    echo [INFO] 安装依赖...
    pip install -r requirements.txt
)

:: 检查 .env 文件
if not exist ".env" (
    echo [WARNING] .env 文件不存在，从模板创建...
    copy .env.example .env
    echo [WARNING] 请编辑 .env 文件配置以下内容：
    echo   - AI_API_KEY: 你的 AI API 密钥
    echo   - JWT_SECRET_KEY: 随机密钥字符串
    echo   - ADMIN_TOKEN: 管理员令牌
    echo.
    echo 编辑完成后重新运行此脚本
    pause
    exit /b 0
)

:: 启动服务
echo [INFO] 启动 AutoGLM API Server...
echo.
python main.py

pause
