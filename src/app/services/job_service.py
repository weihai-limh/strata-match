"""
Job 服务模块 - Phase 3: Job体系
管理 Gateway(sg-) 和 strata-match(sm-) 的 Job 生命周期。
"""
import json
from datetime import datetime
from typing import List, Optional

import structlog

from app.database import get_db
from app.models.schemas import JobResponse, JobStepRecord, JobListResponse

logger = structlog.get_logger()


class JobService:
    """Job 服务类"""

    async def get_or_create(
        self,
        job_id: str,
        source_type: str = "gateway",
        user_ask: Optional[str] = None
    ) -> dict:
        """获取或自动创建 Job"""
        db = await get_db()
        cursor = await db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        row = await cursor.fetchone()

        if row:
            columns = [desc[0] for desc in cursor.description]
            job = dict(zip(columns, row))
            job["step_history"] = json.loads(job.get("step_history", "[]"))
            return job

        # 自动创建
        now = datetime.utcnow().isoformat()
        await db.execute(
            """INSERT INTO jobs (id, source_type, status, user_ask, total_steps, step_history, created_at, updated_at)
               VALUES (?, ?, 'active', ?, 0, '[]', ?, ?)""",
            (job_id, source_type, user_ask or "", now, now)
        )
        await db.commit()
        logger.info("Job created", job_id=job_id, source_type=source_type)

        return {
            "id": job_id, "source_type": source_type, "status": "active",
            "user_ask": user_ask, "total_steps": 0, "step_history": [],
            "created_at": now, "updated_at": now
        }

    async def append_step(self, job_id: str, step: int, query: str = "",
                          result: str = "", matched_tags: List[str] = None) -> bool:
        """追加步骤到 Job"""
        db = await get_db()
        cursor = await db.execute("SELECT step_history FROM jobs WHERE id = ?", (job_id,))
        row = await cursor.fetchone()
        if not row:
            logger.warning("Job not found for append_step", job_id=job_id)
            return False

        history = json.loads(row[0] or "[]")
        now = datetime.utcnow().isoformat()
        history.append({
            "step": step,
            "query": query,
            "result": result,
            "matched_tags": matched_tags or [],
            "created_at": now,
        })

        await db.execute(
            "UPDATE jobs SET step_history = ?, total_steps = ?, updated_at = ? WHERE id = ?",
            (json.dumps(history, ensure_ascii=False), len(history), now, job_id)
        )
        await db.commit()
        logger.info("Step appended", job_id=job_id, step=step)
        return True

    async def close(self, job_id: str) -> bool:
        """关闭 Job"""
        db = await get_db()
        now = datetime.utcnow().isoformat()
        await db.execute(
            "UPDATE jobs SET status = 'closed', updated_at = ? WHERE id = ?",
            (now, job_id)
        )
        await db.commit()
        logger.info("Job closed", job_id=job_id)
        return True

    async def get(self, job_id: str) -> Optional[dict]:
        """获取 Job 详情"""
        db = await get_db()
        cursor = await db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        row = await cursor.fetchone()
        if not row:
            return None
        columns = [desc[0] for desc in cursor.description]
        job = dict(zip(columns, row))
        job["step_history"] = json.loads(job.get("step_history", "[]"))
        return job

    async def list_jobs(
        self,
        source_type: Optional[str] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> JobListResponse:
        """查询 Job 列表"""
        db = await get_db()
        conditions = ["1=1"]
        params = []

        if source_type:
            conditions.append("source_type = ?")
            params.append(source_type)
        if status:
            conditions.append("status = ?")
            params.append(status)

        where = " AND ".join(conditions)
        count_query = f"SELECT COUNT(*) FROM jobs WHERE {where}"
        cursor = await db.execute(count_query, params)
        total = (await cursor.fetchone())[0]

        offset = (page - 1) * page_size
        data_query = f"SELECT * FROM jobs WHERE {where} ORDER BY updated_at DESC LIMIT ? OFFSET ?"
        cursor = await db.execute(data_query, params + [page_size, offset])
        rows = await cursor.fetchall()

        columns = [desc[0] for desc in cursor.description]
        items = []
        for row in rows:
            job = dict(zip(columns, row))
            job["step_history"] = json.loads(job.get("step_history", "[]"))
            items.append(JobResponse(**job))

        return JobListResponse(items=items, total=total, page=page, page_size=page_size)


job_service = JobService()
