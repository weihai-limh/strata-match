"""v0_1_1 Phase 3: JSONL 批量入库 API"""
import logging
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.database import get_db
from app.services.ingestion_service import ingest_line, parse_line

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/api/v1/ingest", summary="JSONL 批量入库")
async def ingest_jsonl(file: UploadFile = File(...)):
    """
    上传 JSONL 文件，逐行解析并写入 DB。
    每一行包含 type/table/fields，按 key 做 UPSERT。
    """
    if not file.filename or not file.filename.endswith(".jsonl"):
        raise HTTPException(status_code=400, detail="Only .jsonl files are accepted")

    content = await file.read()
    text = content.decode("utf-8", errors="replace")
    lines = text.split("\n")

    job_id = f"ingest-{uuid4().hex[:8]}"
    total = 0
    imported = 0
    failed = 0
    errors: list[dict] = []

    db = await get_db()
    await db.execute(
        "INSERT INTO ingestion_jobs (id, filename, total_lines, status, created_at) VALUES (?, ?, ?, 'running', CURRENT_TIMESTAMP)",
        (job_id, file.filename, len(lines)),
    )
    await db.commit()

    for i, line in enumerate(lines):
        entry = parse_line(line)
        if entry is None:
            continue  # skip empty/invalid lines
        total += 1
        try:
            await ingest_line(entry)
            imported += 1
        except Exception as e:
            failed += 1
            errors.append({"line": i + 1, "error": str(e), "content": line[:100]})

    await db.execute(
        "UPDATE ingestion_jobs SET total_lines = ?, imported = ?, failed = ?, status = 'completed', created_at = CURRENT_TIMESTAMP WHERE id = ?",
        (total, imported, failed, job_id),
    )
    await db.commit()

    logger.info(f"Ingestion complete: {job_id} — {imported}/{total} imported, {failed} failed")
    return {"job_id": job_id, "total_lines": total, "imported": imported, "failed": failed, "errors": errors}
