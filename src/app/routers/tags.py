"""
标签管理路由
处理标签的CRUD操作
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import TagCreate, TagUpdate, TagResponse, ErrorResponse
from app.services.tag_service import TagService

router = APIRouter()


@router.get(
    "",
    response_model=list[TagResponse],
    summary="获取标签列表",
    description="获取所有标签，支持按类别过滤"
)
async def list_tags(
    category: Optional[str] = Query(None, description="按类别过滤：role_play/tool/multimodal"),
    subcategory: Optional[str] = Query(None, description="按子类别过滤"),
    is_active: Optional[int] = Query(None, ge=0, le=1, description="按启用状态过滤")
):
    """
    获取标签列表
    
    - **category**: 按类别过滤（可选）
    - **subcategory**: 按子类别过滤（可选）
    - **is_active**: 按启用状态过滤（可选，1=启用，0=禁用）
    """
    try:
        tag_service = TagService()
        result = await tag_service.list_tags(
            category=category,
            subcategory=subcategory,
            is_active=is_active
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/{tag_id_or_name}",
    response_model=TagResponse,
    responses={404: {"model": ErrorResponse}},
    summary="获取单个标签",
    description="根据ID或名称获取标签（name优先）"
)
async def get_tag(tag_id_or_name: str):
    """
    获取单个标签
    
    - **tag_id_or_name**: 标签ID或名称（优先按name查询）
    """
    try:
        tag_service = TagService()
        result = await tag_service.get_tag_by_id_or_name(tag_id_or_name)
        if not result:
            raise HTTPException(status_code=404, detail="Tag not found")
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "",
    response_model=TagResponse,
    status_code=201,
    responses={409: {"model": ErrorResponse, "description": "Tag name already exists"}},
    summary="创建标签",
    description="创建新标签"
)
async def create_tag(tag: TagCreate):
    """
    创建标签
    
    - **tag**: 标签数据
    """
    try:
        tag_service = TagService()
        result = await tag_service.create_tag(tag)
        return result
    except ValueError as e:
        if "已存在" in str(e):
            raise HTTPException(status_code=409, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch(
    "/{tag_id}",
    response_model=TagResponse,
    responses={404: {"model": ErrorResponse}},
    summary="更新标签",
    description="更新标签信息"
)
async def update_tag(tag_id: int, tag: TagUpdate):
    """
    更新标签
    
    - **tag_id**: 标签ID
    - **tag**: 更新数据（支持部分更新）
    """
    try:
        tag_service = TagService()
        result = await tag_service.update_tag(tag_id, tag)
        if not result:
            raise HTTPException(status_code=404, detail="Tag not found")
        return result
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete(
    "/{tag_id}",
    status_code=204,
    responses={404: {"model": ErrorResponse}},
    summary="删除标签",
    description="软删除标签（设置is_active=0）"
)
async def delete_tag(tag_id: int):
    """
    删除标签（软删除）
    
    - **tag_id**: 标签ID
    """
    try:
        tag_service = TagService()
        success = await tag_service.delete_tag(tag_id)
        if not success:
            raise HTTPException(status_code=404, detail="Tag not found")
        return None
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
