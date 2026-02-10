"""
AutoGLM API Server - 主入口
集中管理 AI API Key，为客户端提供安全代理服务

核心功能：
1. AI API 代理 - 客户端无需持有 API Key
2. 设备管理 - 注册和认证设备
3. 任务管理 - 记录和追踪自动化任务
4. 使用统计 - 监控 API 使用量
"""

import logging
import sys
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import get_settings
from database import init_db
from routers import device, proxy, task

# 配置日志
settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("autoglm.server")

# 创建 FastAPI 应用
app = FastAPI(
    title="AutoGLM API Server",
    description=(
        "AutoGLM 中心化 API 服务器\n\n"
        "- AI API Key 安全存储在服务端\n"
        "- 客户端通过设备令牌认证\n"
        "- 支持 OpenAI 兼容的聊天补全代理\n"
        "- 任务管理和使用量统计"
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================
# 生命周期事件
# ==========================

@app.on_event("startup")
async def startup():
    """应用启动时初始化"""
    logger.info("=" * 60)
    logger.info("  AutoGLM API Server 启动中...")
    logger.info("=" * 60)

    # 初始化数据库
    init_db()
    logger.info("数据库初始化完成")

    # 检查 AI API Key 配置
    if settings.ai_api_key and settings.ai_api_key != "your_ai_api_key_here":
        logger.info(f"AI API 已配置: {settings.ai_api_base_url}")
        logger.info(f"默认模型: {settings.ai_api_model}")
    else:
        logger.warning("⚠️  AI API Key 未配置！请在 .env 文件中设置 AI_API_KEY")

    logger.info(f"服务器地址: http://{settings.server_host}:{settings.server_port}")
    logger.info(f"API 文档: http://{settings.server_host}:{settings.server_port}/docs")
    logger.info("=" * 60)


@app.on_event("shutdown")
async def shutdown():
    """应用关闭时清理"""
    logger.info("AutoGLM API Server 关闭")


# ==========================
# 全局异常处理
# ==========================

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理"""
    logger.error(f"未处理的异常: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": f"服务器内部错误: {str(exc)}"}
    )


# ==========================
# 注册路由
# ==========================

app.include_router(device.router)
app.include_router(proxy.router)
app.include_router(task.router)


# ==========================
# 基础端点
# ==========================

@app.get("/", tags=["基础"])
async def root():
    """服务器根路径"""
    return {
        "service": "AutoGLM API Server",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running",
    }


@app.get("/health", tags=["基础"])
async def health_check():
    """健康检查"""
    has_key = bool(settings.ai_api_key and settings.ai_api_key != "your_ai_api_key_here")
    return {
        "status": "healthy",
        "ai_api_configured": has_key,
        "ai_api_base_url": settings.ai_api_base_url if has_key else None,
        "default_model": settings.ai_api_model if has_key else None,
    }


@app.get("/api/v1/config", tags=["基础"])
async def get_client_config():
    """
    获取客户端配置（公开接口）
    客户端据此知道应该连哪个服务器、支持哪些功能
    """
    return {
        "server_version": "1.0.0",
        "ai_proxy_enabled": bool(settings.ai_api_key),
        "endpoints": {
            "chat_completions": "/api/v1/ai/chat/completions",
            "simple_completion": "/api/v1/ai/simple",
            "models": "/api/v1/ai/models",
            "device_register": "/api/v1/devices/register",
            "device_info": "/api/v1/devices/me",
            "tasks": "/api/v1/tasks/",
        }
    }


# ==========================
# 启动入口
# ==========================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=True,
        log_level=settings.log_level.lower(),
    )
