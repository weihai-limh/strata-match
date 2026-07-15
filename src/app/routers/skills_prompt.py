"""
Skills-Prompt CRUD 路由 - Phase 3
管理 skills_prompt 表的数据。
"""
from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import (
    SkillsPromptCreate, SkillsPromptUpdate,
    SkillsPromptResponse, SkillsPromptListResponse, ErrorResponse
)
from app.services.skills_prompt_service import sp_service

router = APIRouter()


@router.get(
    "/skills-prompt",
    response_model=SkillsPromptListResponse,
    summary="查询Skills-Prompt列表"
)
async def list_skills_prompts(
    tag: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
):
    return await sp_service.list(tag=tag, page=page, page_size=page_size)


@router.get(
    "/skills-prompt/{sp_id}",
    response_model=SkillsPromptResponse,
    responses={404: {"model": ErrorResponse}},
    summary="获取单个Skills-Prompt"
)
async def get_skills_prompt(sp_id: int):
    item = await sp_service.get(sp_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Skills-Prompt not found: {sp_id}")
    return item


@router.post(
    "/skills-prompt",
    response_model=SkillsPromptResponse,
    status_code=201,
    summary="创建Skills-Prompt"
)
async def create_skills_prompt(data: SkillsPromptCreate):
    return await sp_service.create(data)


@router.patch(
    "/skills-prompt/{sp_id}",
    response_model=SkillsPromptResponse,
    responses={404: {"model": ErrorResponse}},
    summary="更新Skills-Prompt"
)
async def update_skills_prompt(sp_id: int, data: SkillsPromptUpdate):
    item = await sp_service.update(sp_id, data)
    if not item:
        raise HTTPException(status_code=404, detail=f"Skills-Prompt not found: {sp_id}")
    return item


@router.delete(
    "/skills-prompt/{sp_id}",
    summary="删除Skills-Prompt"
)
async def delete_skills_prompt(sp_id: int):
    success = await sp_service.delete(sp_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Skills-Prompt not found: {sp_id}")
    return {"status": "deleted", "id": sp_id}
