#!/bin/bash

# AutoGLM API Server 启动脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "============================================================"
echo "  AutoGLM API Server"
echo "============================================================"
echo ""

# 检查 Python
if ! command -v python3 &> /dev/null && ! command -v python &> /dev/null; then
    echo "[ERROR] Python 未安装，请先安装 Python 3.8+"
    exit 1
fi

PYTHON=$(command -v python3 || command -v python)
echo "[INFO] 使用 Python: $($PYTHON --version)"

# 检查依赖
if ! $PYTHON -c "import fastapi" &> /dev/null; then
    echo "[INFO] 安装依赖..."
    $PYTHON -m pip install -r requirements.txt
fi

# 检查 .env 文件
if [ ! -f ".env" ]; then
    echo "[WARNING] .env 文件不存在，从模板创建..."
    cp .env.example .env
    echo "[WARNING] 请编辑 .env 文件配置以下内容："
    echo "  - AI_API_KEY: 你的 AI API 密钥"
    echo "  - JWT_SECRET_KEY: 随机密钥字符串"
    echo "  - ADMIN_TOKEN: 管理员令牌"
    echo ""
    echo "编辑完成后重新运行此脚本"
    exit 0
fi

# 启动服务
echo "[INFO] 启动 AutoGLM API Server..."
echo ""
$PYTHON main.py
