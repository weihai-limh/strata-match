"""
Skills-Prompt CRUD 服务 - Phase 3
"""
from datetime import datetime
from typing import Optional

import structlog

from app.database import get_db
from app.models.schemas import (
    SkillsPromptCreate, SkillsPromptUpdate,
    SkillsPromptResponse, SkillsPromptListResponse
)

logger = structlog.get_logger()


class SkillsPromptService:

    async def list(self, tag: str = None, page: int = 1, page_size: int = 20) -> SkillsPromptListResponse:
        db = await get_db()
        conditions = ["is_active = 1"]
        params = []

        if tag:
            conditions.append("(',' || tags || ',' LIKE ?)")
            params.append(f"%,{tag},%")

        where = " AND ".join(conditions)
        cursor = await db.execute(f"SELECT COUNT(*) FROM skills_prompt WHERE {where}", params)
        total = (await cursor.fetchone())[0]

        offset = (page - 1) * page_size
        cursor = await db.execute(
            f"SELECT * FROM skills_prompt WHERE {where} ORDER BY weight DESC, updated_at DESC LIMIT ? OFFSET ?",
            params + [page_size, offset]
        )
        rows = await cursor.fetchall()
        columns = [desc[0] for desc in cursor.description]
        items = [SkillsPromptResponse(**dict(zip(columns, row))) for row in rows]

        return SkillsPromptListResponse(items=items, total=total, page=page, page_size=page_size)

    async def get(self, sp_id: int) -> Optional[SkillsPromptResponse]:
        db = await get_db()
        cursor = await db.execute("SELECT * FROM skills_prompt WHERE id = ?", (sp_id,))
        row = await cursor.fetchone()
        if not row:
            return None
        columns = [desc[0] for desc in cursor.description]
        return SkillsPromptResponse(**dict(zip(columns, row)))

    async def create(self, data: SkillsPromptCreate) -> SkillsPromptResponse:
        db = await get_db()
        now = datetime.utcnow().isoformat()
        cursor = await db.execute(
            """INSERT INTO skills_prompt (key, name_lang, name_en, content, content_lang, applicable_subtypes, tags, weight, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (data.key, data.name_lang, data.name_en, data.content, data.content_lang,
             data.applicable_subtypes, data.tags, data.weight, now, now)
        )
        await db.commit()
        return await self.get(cursor.lastrowid)

    async def update(self, sp_id: int, data: SkillsPromptUpdate) -> Optional[SkillsPromptResponse]:
        db = await get_db()
        existing = await self.get(sp_id)
        if not existing:
            return None

        if data.expected_version is not None and existing.version != data.expected_version:
            raise ValueError(f"Version conflict: expected {data.expected_version}, actual {existing.version}")

        fields = []
        params = []
        for k in ["key", "name_lang", "name_en", "content", "content_lang", "applicable_subtypes", "tags", "weight", "is_active"]:
            val = getattr(data, k, None)
            if val is not None:
                fields.append(f"{k} = ?")
                params.append(val)

        if not fields:
            return existing

        fields.append("version = version + 1")
        fields.append("updated_at = ?")
        params.append(datetime.utcnow().isoformat())
        params.append(sp_id)

        await db.execute(f"UPDATE skills_prompt SET {', '.join(fields)} WHERE id = ?", params)
        await db.commit()
        return await self.get(sp_id)

    async def delete(self, sp_id: int) -> bool:
        db = await get_db()
        cursor = await db.execute("DELETE FROM skills_prompt WHERE id = ?", (sp_id,))
        await db.commit()
        return cursor.rowcount > 0


sp_service = SkillsPromptService()
