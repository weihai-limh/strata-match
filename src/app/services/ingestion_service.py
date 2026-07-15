"""v0_1_1 Phase 3: JSONL 行解析器 — 逐行解析 + 表路由 + DB 写入"""
import json
import logging
from typing import Any, Optional

import aiosqlite
from app.database import get_db

logger = logging.getLogger(__name__)

PROMPT_TABLES = {"prompts_role_play", "prompts_tool", "prompts_multimodal"}


def parse_line(line: str) -> Optional[dict[str, Any]]:
    """解析单行 JSONL，返回 entry dict 或 None（跳过）"""
    line = line.strip()
    if not line:
        return None
    try:
        entry = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not all(k in entry for k in ("type", "table", "fields")):
        return None
    return entry


def route_table(entry: dict) -> Optional[str]:
    """路由到目标表名"""
    table = entry.get("table", "")
    if table in PROMPT_TABLES or table == "skills_prompt":
        return table
    return None


async def ingest_line(entry: dict) -> dict[str, Any]:
    """将单条 JSONL entry 写入 DB（UPSERT by key）"""
    db = await get_db()
    table = entry["table"]
    key = entry.get("key", "")
    fields = entry.get("fields", {})

    if table in PROMPT_TABLES:
        return await _upsert_prompt(db, table, key, fields)
    elif table == "skills_prompt":
        return await _upsert_skill(db, key, fields)
    else:
        raise ValueError(f"Unknown table: {table}")


async def _upsert_prompt(db: aiosqlite.Connection, table: str, key: str, fields: dict) -> dict:
    """UPSERT prompt（按 tag 去重）"""
    tag = fields.get("tag", fields.get("key", key))
    existing = await db.execute(f"SELECT id FROM {table} WHERE tag = ?", (tag,))
    row = await existing.fetchone()

    if row:
        # UPDATE existing
        sets = []
        params = []
        for k, v in fields.items():
            if k in ("tag",):
                continue
            sets.append(f"{k} = ?")
            params.append(v)
        if sets:
            params.append(row[0])
            await db.execute(f"UPDATE {table} SET {', '.join(sets)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?", params)
            await db.commit()
            return {"id": row[0], "action": "updated"}
        return {"id": row[0], "action": "skipped"}

    # INSERT
    columns = list(fields.keys())
    values = list(fields.values())
    placeholders = ", ".join(["?"] * len(columns))
    await db.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})", values)
    await db.commit()
    cursor = await db.execute("SELECT last_insert_rowid()")
    new_id = (await cursor.fetchone())[0]
    return {"id": new_id, "action": "created"}


async def _upsert_skill(db: aiosqlite.Connection, key: str, fields: dict) -> dict:
    """UPSERT skill（按 key 去重）"""
    existing = await db.execute("SELECT id FROM skills_prompt WHERE key = ?", (key,))
    row = await existing.fetchone()

    if row:
        sets = []
        params = []
        for k, v in fields.items():
            if k == "key":
                continue
            sets.append(f"{k} = ?")
            params.append(v)
        if sets:
            params.append(row[0])
            await db.execute(f"UPDATE skills_prompt SET {', '.join(sets)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?", params)
            await db.commit()
            return {"id": row[0], "action": "updated"}
        return {"id": row[0], "action": "skipped"}

    columns = list(fields.keys())
    values = list(fields.values())
    placeholders = ", ".join(["?"] * len(columns))
    await db.execute(f"INSERT INTO skills_prompt ({', '.join(columns)}) VALUES ({placeholders})", values)
    await db.commit()
    cursor = await db.execute("SELECT last_insert_rowid()")
    new_id = (await cursor.fetchone())[0]
    return {"id": new_id, "action": "created"}
