"""
AutoGLM API Server - 设备管理路由
处理设备注册、状态查询、管理等
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List

import database as db
from auth import get_current_device, verify_admin_token

router = APIRouter(prefix="/api/v1/devices", tags=["设备管理"])


# ==========================
# 请求/响应模型
# ==========================

class DeviceRegisterRequest(BaseModel):
    """设备注册请求"""
    name: str
    platform: str = "android"


class DeviceRegisterResponse(BaseModel):
    """设备注册响应（包含 Token，仅在注册时返回一次）"""
    id: str
    name: str
    device_token: str
    platform: str
    message: str = "注册成功，请妥善保管 device_token"


class DeviceInfo(BaseModel):
    """设备信息（不含 Token）"""
    id: str
    name: str
    platform: str
    status: str
    last_seen: Optional[float] = None
    created_at: float


class DeviceStatusUpdate(BaseModel):
    """设备状态更新"""
    status: str  # online / offline / busy


# ==========================
# 管理员接口
# ==========================

@router.post("/register", response_model=DeviceRegisterResponse, summary="注册新设备（需管理员权限）")
async def register_device(
    req: DeviceRegisterRequest,
    _: bool = Depends(verify_admin_token)
):
    """
    注册一个新的设备并返回设备令牌。
    设备令牌用于后续所有 API 调用的认证。
    此接口需要管理员令牌。
    """
    device = db.create_device(name=req.name, platform=req.platform)

    return DeviceRegisterResponse(
        id=device["id"],
        name=device["name"],
        device_token=device["device_token"],
        platform=device["platform"],
    )


@router.get("/", response_model=List[DeviceInfo], summary="列出所有设备（需管理员权限）")
async def list_devices(_: bool = Depends(verify_admin_token)):
    """列出所有已注册的设备"""
    devices = db.list_devices()
    return [
        DeviceInfo(
            id=d["id"],
            name=d["name"],
            platform=d["platform"],
            status=d["status"],
            last_seen=d["last_seen"],
            created_at=d["created_at"],
        )
        for d in devices
    ]


@router.delete("/{device_id}", summary="删除设备（需管理员权限）")
async def delete_device(device_id: str, _: bool = Depends(verify_admin_token)):
    """删除指定设备"""
    success = db.delete_device(device_id)
    if not success:
        raise HTTPException(status_code=404, detail="设备不存在")
    return {"message": "设备已删除", "device_id": device_id}


# ==========================
# 设备自身接口
# ==========================

@router.get("/me", response_model=DeviceInfo, summary="获取当前设备信息")
async def get_current_device_info(device=Depends(get_current_device)):
    """获取当前设备的信息"""
    return DeviceInfo(
        id=device["id"],
        name=device["name"],
        platform=device["platform"],
        status=device["status"],
        last_seen=device["last_seen"],
        created_at=device["created_at"],
    )


@router.put("/me/status", summary="更新当前设备状态")
async def update_my_status(
    req: DeviceStatusUpdate,
    device=Depends(get_current_device)
):
    """更新当前设备的在线状态"""
    db.update_device_status(device["id"], req.status)
    return {"message": "状态已更新", "status": req.status}
