"""v0_1_1 Phase 4: 记忆查询服务"""
import logging
from typing import Any, Optional
from uuid import uuid4

import aiosqlite
from app.database import get_db

logger = logging.getLogger(__name__)


async def get_memories_by_user(user_id: str) -> list[dict[str, Any]]:
    """查询用户所有记忆"""
    db = await get_db()
    db.row_factory = aiosqlite.Row
    cursor = await db.execute(
        "SELECT * FROM user_memories WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,),
    )
    rows = await cursor.fetchall()
    return [{"id": r["id"], "user_id": r["user_id"], "content": r["content"],
             "tags": r.get("tags", ""), "created_at": r.get("created_at"),
             "updated_at": r.get("updated_at")} for r in rows]


async def get_memory_by_id(mem_id: str) -> Optional[dict[str, Any]]:
    """查询单条记忆"""
    db = await get_db()
    db.row_factory = aiosqlite.Row
    cursor = await db.execute("SELECT * FROM user_memories WHERE id = ?", (mem_id,))
    row = await cursor.fetchone()
    if row is None:
        return None
    return {"id": row["id"], "user_id": row["user_id"], "content": row["content"],
            "tags": row.get("tags", ""), "created_at": row.get("created_at"),
            "updated_at": row.get("updated_at")}


async def create_memory(user_id: str, content: str, tags: str = "") -> dict[str, Any]:
    """创建记忆"""
    mem_id = f"mem-{uuid4().hex[:12]}"
    db = await get_db()
    await db.execute(
        "INSERT INTO user_memories (id, user_id, content, tags) VALUES (?, ?, ?, ?)",
        (mem_id, user_id, content, tags),
    )
    await db.commit()
    logger.info(f"Memory created: {mem_id} for user {user_id}")
    return {"id": mem_id, "user_id": user_id, "content": content, "tags": tags}


async def update_memory(mem_id: str, content: str) -> bool:
    """更新记忆内容"""
    db = await get_db()
    cursor = await db.execute(
        "UPDATE user_memories SET content = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (content, mem_id),
    )
    await db.commit()
    return cursor.rowcount > 0


async def delete_memory(mem_id: str) -> bool:
    """删除记忆"""
    db = await get_db()
    cursor = await db.execute("DELETE FROM user_memories WHERE id = ?", (mem_id,))
    await db.commit()
    return cursor.rowcount > 0
