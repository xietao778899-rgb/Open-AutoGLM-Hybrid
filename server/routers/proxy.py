"""
AutoGLM API Server - AI API 代理路由
核心功能：代理 AI API 调用，客户端无需持有 API Key
"""

import json
import time
import logging
from typing import Optional, List, Dict, Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import database as db
from auth import get_current_device
from config import get_settings

logger = logging.getLogger("autoglm.proxy")

router = APIRouter(prefix="/api/v1/ai", tags=["AI API 代理"])


# ==========================
# 请求/响应模型
# ==========================

class ChatMessage(BaseModel):
    """聊天消息"""
    role: str  # system / user / assistant
    content: Any  # 字符串或包含 image 的数组


class ChatCompletionRequest(BaseModel):
    """聊天补全请求（OpenAI 兼容格式）"""
    model: Optional[str] = None  # 不填则使用服务端默认模型
    messages: List[ChatMessage]
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 4096
    top_p: Optional[float] = 1.0
    stream: Optional[bool] = False
    # 额外参数透传
    extra: Optional[Dict[str, Any]] = None


class SimpleCompletionRequest(BaseModel):
    """简化请求（只需提供指令和可选截图）"""
    instruction: str
    screenshot_base64: Optional[str] = None
    system_prompt: Optional[str] = None
    model: Optional[str] = None


class UsageStats(BaseModel):
    """使用统计"""
    total_calls: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int


# ==========================
# API 端点
# ==========================

@router.post("/chat/completions", summary="聊天补全（OpenAI 兼容代理）")
async def chat_completions(
    req: ChatCompletionRequest,
    device=Depends(get_current_device)
):
    """
    代理 OpenAI 兼容的聊天补全接口。
    
    - 客户端无需提供 API Key，服务端自动注入
    - 支持普通返回和流式返回（stream=true）
    - 模型参数可选，不填则使用服务端默认配置
    """
    settings = get_settings()

    if not settings.ai_api_key:
        raise HTTPException(
            status_code=503,
            detail="服务端 AI API Key 未配置"
        )

    # 构建请求体
    model = req.model or settings.ai_api_model
    body = {
        "model": model,
        "messages": [msg.model_dump() for msg in req.messages],
        "temperature": req.temperature,
        "max_tokens": req.max_tokens,
        "top_p": req.top_p,
        "stream": req.stream,
    }

    # 合并额外参数
    if req.extra:
        body.update(req.extra)

    headers = {
        "Authorization": f"Bearer {settings.ai_api_key}",
        "Content-Type": "application/json",
    }

    target_url = f"{settings.ai_api_base_url}/chat/completions"

    if req.stream:
        return await _stream_proxy(target_url, headers, body, device, model)
    else:
        return await _normal_proxy(target_url, headers, body, device, model)


@router.post("/simple", summary="简化 AI 调用（发送指令+截图）")
async def simple_completion(
    req: SimpleCompletionRequest,
    device=Depends(get_current_device)
):
    """
    简化的 AI 调用接口：
    - 只需提供文字指令和可选的截图
    - 服务端自动构建 OpenAI 兼容的消息格式
    - 适合手机控制场景
    """
    settings = get_settings()

    if not settings.ai_api_key:
        raise HTTPException(
            status_code=503,
            detail="服务端 AI API Key 未配置"
        )

    # 构建消息
    messages = []

    # 系统提示
    system_prompt = req.system_prompt or (
        "你是一个手机自动化助手。根据用户的指令和当前屏幕截图，"
        "分析屏幕内容并给出下一步操作。请以 JSON 格式返回操作指令。"
    )
    messages.append({"role": "system", "content": system_prompt})

    # 用户消息
    if req.screenshot_base64:
        # 包含截图的多模态消息
        messages.append({
            "role": "user",
            "content": [
                {"type": "text", "text": req.instruction},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{req.screenshot_base64}"
                    }
                }
            ]
        })
    else:
        messages.append({"role": "user", "content": req.instruction})

    model = req.model or settings.ai_api_model
    body = {
        "model": model,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": 2048,
    }

    headers = {
        "Authorization": f"Bearer {settings.ai_api_key}",
        "Content-Type": "application/json",
    }

    target_url = f"{settings.ai_api_base_url}/chat/completions"
    return await _normal_proxy(target_url, headers, body, device, model)


@router.get("/models", summary="获取可用模型列表")
async def list_models(device=Depends(get_current_device)):
    """获取服务端配置的可用模型信息"""
    settings = get_settings()
    return {
        "default_model": settings.ai_api_model,
        "api_base_url": "(由服务端代理，无需客户端配置)",
    }


@router.get("/usage", response_model=UsageStats, summary="获取 API 使用统计")
async def get_usage(device=Depends(get_current_device)):
    """获取当前设备的 API 使用统计"""
    stats = db.get_usage_stats(device["id"])
    return UsageStats(**stats)


# ==========================
# 内部函数
# ==========================

async def _normal_proxy(
    url: str, headers: dict, body: dict,
    device: dict, model: str
) -> dict:
    """普通代理请求"""
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, headers=headers, json=body)

        if resp.status_code != 200:
            logger.error(f"AI API 错误: {resp.status_code} - {resp.text}")
            raise HTTPException(
                status_code=resp.status_code,
                detail=f"AI API 返回错误: {resp.text}"
            )

        result = resp.json()

        # 记录使用量
        usage = result.get("usage", {})
        db.log_api_usage(
            device_id=device["id"],
            endpoint="chat/completions",
            model=model,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            total_tokens=usage.get("total_tokens", 0),
        )

        return result

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="AI API 请求超时")
    except httpx.ConnectError:
        raise HTTPException(status_code=502, detail="无法连接到 AI API 服务")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"代理请求失败: {e}")
        raise HTTPException(status_code=500, detail=f"代理请求失败: {str(e)}")


async def _stream_proxy(
    url: str, headers: dict, body: dict,
    device: dict, model: str
) -> StreamingResponse:
    """流式代理请求"""

    async def stream_generator():
        total_prompt_tokens = 0
        total_completion_tokens = 0

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream("POST", url, headers=headers, json=body) as resp:
                    if resp.status_code != 200:
                        error_body = await resp.aread()
                        yield f"data: {json.dumps({'error': error_body.decode()})}\n\n"
                        return

                    async for line in resp.aiter_lines():
                        if line.startswith("data: "):
                            yield f"{line}\n\n"

                            # 尝试解析 token 使用量（在 [DONE] 之前的最后一条消息中）
                            data_str = line[6:]
                            if data_str != "[DONE]":
                                try:
                                    chunk = json.loads(data_str)
                                    usage = chunk.get("usage", {})
                                    if usage:
                                        total_prompt_tokens = usage.get("prompt_tokens", total_prompt_tokens)
                                        total_completion_tokens = usage.get("completion_tokens", total_completion_tokens)
                                except (json.JSONDecodeError, KeyError):
                                    pass

        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

        # 记录使用量
        db.log_api_usage(
            device_id=device["id"],
            endpoint="chat/completions/stream",
            model=model,
            prompt_tokens=total_prompt_tokens,
            completion_tokens=total_completion_tokens,
            total_tokens=total_prompt_tokens + total_completion_tokens,
        )

    return StreamingResponse(
        stream_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )
