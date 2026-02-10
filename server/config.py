"""
AutoGLM API Server - 配置管理
所有敏感配置（如 AI API Key）集中在服务端管理
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """服务器配置 - 从环境变量或 .env 文件加载"""

    # --- 服务器配置 ---
    server_host: str = "0.0.0.0"
    server_port: int = 9000

    # --- AI API 配置（核心：服务端安全存储） ---
    ai_api_base_url: str = "https://api.grsai.com/v1"
    ai_api_key: str = ""
    ai_api_model: str = "gpt-4-vision-preview"

    # --- JWT 认证配置 ---
    jwt_secret_key: str = "change-this-to-a-random-secret-key"
    jwt_algorithm: str = "HS256"
    access_token_expire_hours: int = 720  # 30 天

    # --- 管理员配置 ---
    admin_token: str = "change-this-to-admin-token"

    # --- 数据库配置 ---
    database_url: str = "sqlite:///./autoglm.db"

    # --- 日志级别 ---
    log_level: str = "INFO"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """获取全局配置（缓存单例）"""
    return Settings()
