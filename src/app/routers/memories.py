"""v0_1_1 Phase 4: memories CRUD API — synth-loop 调用查询，管理页面操作"""
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.services.memory_service import (
    create_memory, delete_memory, get_memories_by_user,
    get_memory_by_id, update_memory,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/memories", tags=["memories"])


@router.get("", summary="查询用户记忆")
async def list_memories(user_id: str = Query(..., description="sm-{uuid}")):
    """synth-loop 调用：GET /api/v1/memories?user_id=sm-xxx"""
    memories = await get_memories_by_user(user_id)
    return [{"id": m["id"], "user_id": m["user_id"], "content": m["content"],
             "tags": m.get("tags", ""), "created_at": m.get("created_at")} for m in memories]


@router.get("/{mem_id}", summary="查询单条记忆")
async def get_memory(mem_id: str):
    mem = await get_memory_by_id(mem_id)
    if not mem:
        raise HTTPException(status_code=404, detail=f"Memory not found: {mem_id}")
    return mem


@router.post("", summary="创建记忆")
async def create_mem(payload: dict[str, Any]):
    user_id = payload.get("user_id", "")
    content = payload.get("content", "")
    tags = payload.get("tags", "")
    if not user_id or not content:
        raise HTTPException(status_code=400, detail="user_id and content are required")
    result = await create_memory(user_id, content, tags)
    return result


@router.patch("/{mem_id}", summary="更新记忆")
async def update_mem(mem_id: str, payload: dict[str, Any]):
    content = payload.get("content", "")
    if not content:
        raise HTTPException(status_code=400, detail="content is required")
    success = await update_memory(mem_id, content)
    if not success:
        raise HTTPException(status_code=404, detail=f"Memory not found: {mem_id}")
    return {"id": mem_id, "status": "updated"}


@router.delete("/{mem_id}", summary="删除记忆")
async def delete_mem(mem_id: str):
    success = await delete_memory(mem_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Memory not found: {mem_id}")
    return {"id": mem_id, "status": "deleted"}
