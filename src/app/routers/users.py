"""v0_1_1 Phase 2: users CRUD — 内部使用，synth-loop 联动注册"""
import logging
from typing import Any

import aiosqlite
from fastapi import APIRouter, HTTPException

from app.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter()


async def _query_user(user_id: str) -> dict[str, Any] | None:
    db = await get_db()
    db.row_factory = aiosqlite.Row
    cursor = await db.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    row = await cursor.fetchone()
    return dict(row) if row else None


@router.get("/api/v1/users", summary="用户列表")
async def list_users() -> list[dict[str, Any]]:
    db = await get_db()
    db.row_factory = aiosqlite.Row
    cursor = await db.execute("SELECT * FROM users ORDER BY created_at DESC")
    rows = await cursor.fetchall()
    return [{"id": r["id"], "enabled": bool(r["enabled"]), "display_name": r.get("display_name", ""),
             "created_at": r.get("created_at")} for r in rows]


@router.post("/api/v1/users", summary="创建用户")
async def create_user(payload: dict[str, Any]):
    user_id = payload.get("id", "")
    if not user_id.startswith("sm-"):
        raise HTTPException(status_code=400, detail="User ID must start with 'sm-'")

    display_name = payload.get("display_name", "")
    enabled = payload.get("enabled", True)
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO users (id, enabled, display_name, created_at, updated_at) VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (user_id, int(enabled), display_name),
        )
        await db.commit()
    except Exception as e:
        raise HTTPException(status_code=409, detail=f"User creation failed: {e}")

    logger.info(f"User created: {user_id}")
    return {"id": user_id, "enabled": enabled, "display_name": display_name}


@router.get("/api/v1/users/{user_id}", summary="查询用户")
async def get_user(user_id: str):
    user = await _query_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User not found: {user_id}")
    return {"id": user["id"], "enabled": bool(user["enabled"]), "display_name": user.get("display_name", "")}


@router.put("/api/v1/users/{user_id}/enable", summary="启用用户")
async def enable_user(user_id: str):
    user = await _query_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User not found: {user_id}")
    db = await get_db()
    await db.execute("UPDATE users SET enabled = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (user_id,))
    await db.commit()
    return {"id": user_id, "enabled": True}


@router.put("/api/v1/users/{user_id}/disable", summary="禁用用户")
async def disable_user(user_id: str):
    user = await _query_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User not found: {user_id}")
    db = await get_db()
    await db.execute("UPDATE users SET enabled = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (user_id,))
    await db.commit()
    return {"id": user_id, "enabled": False}


@router.delete("/api/v1/users/{user_id}", summary="删除用户")
async def delete_user(user_id: str):
    db = await get_db()
    cursor = await db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    await db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail=f"User not found: {user_id}")
    return {"id": user_id, "status": "deleted"}
