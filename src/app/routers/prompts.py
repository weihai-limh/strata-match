"""
Prompt管理路由
处理Prompt的CRUD操作
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import (
    PromptType,
    PromptCreate,
    PromptUpdate,
    PromptResponse,
    PromptListResponse,
    ErrorResponse,
)
from app.services.prompt_service import PromptService

router = APIRouter()


@router.get(
    "/{prompt_type}",
    response_model=PromptListResponse,
    summary="获取Prompt列表",
    description="获取指定类型的Prompt列表，支持分页和过滤"
)
async def list_prompts(
    prompt_type: PromptType,
    tag: Optional[str] = Query(None, description="按标签过滤"),
    subtypes: Optional[str] = Query(None, description="按子类型过滤"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """
    获取Prompt列表
    
    - **prompt_type**: Prompt类型（role_play/tool/multimodal）
    - **tag**: 按标签过滤（可选）
    - **subtypes**: 按子类型过滤（可选）
    - **page**: 页码，默认1
    - **page_size**: 每页数量，默认20
    """
    try:
        prompt_service = PromptService()
        result = await prompt_service.list_prompts(
            prompt_type=prompt_type.value,
            tag=tag,
            subtypes=subtypes,
            page=page,
            page_size=page_size
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/{prompt_type}/{prompt_id_or_name}",
    response_model=PromptResponse,
    responses={404: {"model": ErrorResponse}},
    summary="获取单个Prompt",
    description="根据ID或名称获取指定类型的Prompt（name优先）"
)
async def get_prompt(prompt_type: PromptType, prompt_id_or_name: str):
    """
    获取单个Prompt
    
    - **prompt_type**: Prompt类型
    - **prompt_id_or_name**: Prompt ID或名称（优先按name查询）
    """
    try:
        prompt_service = PromptService()
        result = await prompt_service.get_prompt_by_id_or_name(prompt_type.value, prompt_id_or_name)
        if not result:
            raise HTTPException(status_code=404, detail="Prompt not found")
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/{prompt_type}",
    response_model=PromptResponse,
    status_code=201,
    summary="创建Prompt",
    description="创建新的Prompt"
)
async def create_prompt(prompt_type: PromptType, prompt: PromptCreate):
    """
    创建Prompt
    
    - **prompt_type**: Prompt类型
    - **prompt**: Prompt数据
    """
    try:
        prompt_service = PromptService()
        result = await prompt_service.create_prompt(prompt_type.value, prompt)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch(
    "/{prompt_type}/{prompt_id}",
    response_model=PromptResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse, "description": "Version conflict"}
    },
    summary="更新Prompt",
    description="更新指定Prompt，支持乐观锁"
)
async def update_prompt(
    prompt_type: PromptType,
    prompt_id: int,
    prompt: PromptUpdate
):
    """
    更新Prompt
    
    - **prompt_type**: Prompt类型
    - **prompt_id**: Prompt ID
    - **prompt**: 更新数据（支持部分更新）
    - **expected_version**: 期望版本号（可选，用于乐观锁）
    """
    try:
        prompt_service = PromptService()
        result = await prompt_service.update_prompt(
            prompt_type.value,
            prompt_id,
            prompt
        )
        if not result:
            raise HTTPException(status_code=404, detail="Prompt not found")
        return result
    except ValueError as e:
        if "Version conflict" in str(e):
            raise HTTPException(status_code=409, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete(
    "/{prompt_type}/{prompt_id}",
    status_code=204,
    responses={404: {"model": ErrorResponse}},
    summary="删除Prompt",
    description="删除指定Prompt"
)
async def delete_prompt(prompt_type: PromptType, prompt_id: int):
    """
    删除Prompt
    
    - **prompt_type**: Prompt类型
    - **prompt_id**: Prompt ID
    """
    try:
        prompt_service = PromptService()
        success = await prompt_service.delete_prompt(prompt_type.value, prompt_id)
        if not success:
            raise HTTPException(status_code=404, detail="Prompt not found")
        return None
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
