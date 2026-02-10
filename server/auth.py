"""
AutoGLM API Server - 认证模块
设备通过 Token 认证访问服务端 API
"""

from fastapi import Depends, HTTPException, Header
from typing import Optional, Dict, Any

import database as db
from config import get_settings


def get_current_device(authorization: str = Header(..., description="设备令牌，格式: Bearer <device_token>")) -> Dict[str, Any]:
    """
    从请求头提取设备令牌并验证
    返回设备信息字典
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="无效的认证格式，应为: Bearer <device_token>"
        )

    token = authorization[7:]  # 去掉 "Bearer " 前缀

    device = db.get_device_by_token(token)
    if device is None:
        raise HTTPException(
            status_code=401,
            detail="无效的设备令牌"
        )

    # 更新设备最后活跃时间
    db.update_device_status(device["id"], "online")

    return device


def verify_admin_token(authorization: str = Header(..., description="管理员令牌，格式: Bearer <admin_token>")) -> bool:
    """
    验证管理员令牌
    """
    settings = get_settings()

    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="无效的认证格式"
        )

    token = authorization[7:]
    if token != settings.admin_token:
        raise HTTPException(
            status_code=403,
            detail="无管理员权限"
        )

    return True
