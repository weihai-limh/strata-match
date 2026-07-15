"""
Job 管理路由 - Phase 3: Job体系
提供 sg-/sm- 前缀 Job 的 CRUD 和生命周期管理。
"""
from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import JobResponse, JobListResponse, ErrorResponse
from app.services.job_service import job_service

router = APIRouter()


@router.get(
    "/jobs",
    response_model=JobListResponse,
    summary="查询Job列表",
    description="按 source_type / status 过滤 Job 列表"
)
async def list_jobs(
    source_type: str = Query(None, description="来源类型：gateway / strata-match"),
    status: str = Query(None, description="状态：active / closed"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
):
    return await job_service.list_jobs(source_type=source_type, status=status, page=page, page_size=page_size)


@router.get(
    "/jobs/{job_id}",
    response_model=JobResponse,
    responses={404: {"model": ErrorResponse}},
    summary="获取Job详情"
)
async def get_job(job_id: str):
    job = await job_service.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return JobResponse(**job)


@router.post(
    "/jobs/{job_id}/close",
    response_model=JobResponse,
    responses={404: {"model": ErrorResponse}},
    summary="关闭Job"
)
async def close_job(job_id: str):
    await job_service.close(job_id)
    job = await job_service.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return JobResponse(**job)
