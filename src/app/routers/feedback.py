"""v0_1_1 Phase 5: 质量反馈 API — 非阻塞记录"""
import logging
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from app.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/api/v1/feedback", summary="质量反馈记录", status_code=201)
async def record_feedback(payload: dict[str, Any]):
    """非阻塞写入 feedback 表。v0_1_1 仅记录，v0.2 分析。"""
    prompt_id = payload.get("prompt_id")
    skills_used = payload.get("skills_used", [])
    task_success = payload.get("task_success")
    session_id = payload.get("session_id", "")

    if prompt_id is None or task_success is None:
        raise HTTPException(status_code=400, detail="prompt_id and task_success are required")

    fb_id = f"fb-{uuid4().hex[:8]}"
    skills_json = ",".join(skills_used) if isinstance(skills_used, list) else str(skills_used)

    db = await get_db()
    await db.execute(
        "INSERT INTO feedback (id, prompt_id, skills_used, task_success, session_id) VALUES (?, ?, ?, ?, ?)",
        (fb_id, int(prompt_id), skills_json, int(task_success), session_id),
    )
    await db.commit()
    logger.info(f"Feedback recorded: {fb_id}, task_success={task_success}")
    return {"id": fb_id, "status": "recorded"}
