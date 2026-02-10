"""
AutoGLM API Server - 任务管理路由
管理自动化任务的创建、查询、更新
"""

import json
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import database as db
from auth import get_current_device, verify_admin_token

router = APIRouter(prefix="/api/v1/tasks", tags=["任务管理"])


# ==========================
# 请求/响应模型
# ==========================

class TaskCreateRequest(BaseModel):
    """创建任务请求"""
    instruction: str  # 任务指令，如 "打开淘宝搜索蓝牙耳机"


class TaskUpdateRequest(BaseModel):
    """更新任务请求"""
    status: Optional[str] = None  # pending / running / completed / failed
    result: Optional[str] = None
    steps: Optional[str] = None  # JSON 字符串，记录执行步骤


class TaskInfo(BaseModel):
    """任务信息"""
    id: str
    device_id: str
    instruction: str
    status: str
    result: str
    steps: str
    created_at: float
    updated_at: float


# ==========================
# API 端点
# ==========================

@router.post("/", response_model=TaskInfo, summary="创建任务")
async def create_task(
    req: TaskCreateRequest,
    device=Depends(get_current_device)
):
    """
    创建一个新的自动化任务。
    任务会与当前设备关联。
    """
    task = db.create_task(
        device_id=device["id"],
        instruction=req.instruction
    )

    return TaskInfo(
        id=task["id"],
        device_id=task["device_id"],
        instruction=task["instruction"],
        status=task["status"],
        result="",
        steps="[]",
        created_at=task["created_at"],
        updated_at=task["created_at"],
    )


@router.get("/", response_model=List[TaskInfo], summary="列出任务")
async def list_tasks(
    limit: int = 50,
    device=Depends(get_current_device)
):
    """列出当前设备的任务"""
    tasks = db.list_tasks(device_id=device["id"], limit=limit)
    return [
        TaskInfo(**t) for t in tasks
    ]


@router.get("/{task_id}", response_model=TaskInfo, summary="获取任务详情")
async def get_task(
    task_id: str,
    device=Depends(get_current_device)
):
    """获取指定任务的详细信息"""
    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    # 确保任务属于当前设备
    if task["device_id"] != device["id"]:
        raise HTTPException(status_code=403, detail="无权访问此任务")

    return TaskInfo(**task)


@router.put("/{task_id}", response_model=TaskInfo, summary="更新任务状态")
async def update_task(
    task_id: str,
    req: TaskUpdateRequest,
    device=Depends(get_current_device)
):
    """更新任务的状态、结果、执行步骤"""
    task = db.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task["device_id"] != device["id"]:
        raise HTTPException(status_code=403, detail="无权访问此任务")

    # 构建更新参数
    update_fields = {}
    if req.status is not None:
        update_fields["status"] = req.status
    if req.result is not None:
        update_fields["result"] = req.result
    if req.steps is not None:
        update_fields["steps"] = req.steps

    if update_fields:
        db.update_task(task_id, **update_fields)

    # 返回更新后的任务
    updated = db.get_task(task_id)
    return TaskInfo(**updated)


# ==========================
# 管理员接口
# ==========================

@router.get("/admin/all", response_model=List[TaskInfo], summary="列出所有任务（管理员）")
async def admin_list_all_tasks(
    limit: int = 100,
    _: bool = Depends(verify_admin_token)
):
    """管理员接口：列出所有设备的任务"""
    tasks = db.list_tasks(limit=limit)
    return [TaskInfo(**t) for t in tasks]
