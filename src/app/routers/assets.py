"""
Assets路由
处理Assets资源的CRUD操作
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import (
    AssetResponse, AssetCreate, AssetUpdate, AssetListResponse, ErrorResponse
)
from app.services.asset_service import asset_service

router = APIRouter()


@router.get(
    "",
    response_model=AssetListResponse,
    summary="列出Assets",
    description="获取Assets资源列表，支持按子类型过滤和分页"
)
async def list_assets(
    subtype: Optional[str] = Query(None, description="子类型过滤：image_pose/image_depth/image_style"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """
    列出Assets资源
    
    - **subtype**: 子类型过滤，可选值：image_pose/image_depth/image_style
    - **page**: 页码，默认1
    - **page_size**: 每页数量，默认20，最大100
    """
    return await asset_service.list_assets(
        subtype=subtype,
        page=page,
        page_size=page_size
    )


@router.get(
    "/{asset_id_or_name}",
    response_model=AssetResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Asset not found"}
    },
    summary="获取单个Asset",
    description="根据ID或名称获取Asset资源详情（name优先）"
)
async def get_asset(asset_id_or_name: str):
    """
    获取单个Asset资源
    
    - **asset_id_or_name**: Asset ID或名称（优先按name查询）
    """
    asset = await asset_service.get_asset_by_id_or_name(asset_id_or_name)
    if not asset:
        raise HTTPException(
            status_code=404,
            detail=f"Asset not found: {asset_id_or_name}"
        )
    return asset


@router.post(
    "",
    response_model=AssetResponse,
    status_code=201,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid request parameters"}
    },
    summary="创建Asset",
    description="创建新的Assets资源"
)
async def create_asset(asset: AssetCreate):
    """
    创建Assets资源
    
    - **name**: 资源名称（必填）
    - **name_lang**: 语言→内容完整字典（可选，如 {"zh":"中文名"}）
    - **subtype**: 子类型（必填）：image_pose/image_depth/image_style
    - **tags**: 标签列表（必填）
    - **url**: 资源URL（必填）
    - **icon**: 图标/缩略图URL（可选）
    - **metadata**: 扩展元数据（可选）
    - **weight**: 权重，默认1.0
    """
    return await asset_service.create_asset(asset)


@router.patch(
    "/{asset_id}",
    response_model=AssetResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Asset not found"},
        409: {"model": ErrorResponse, "description": "Version conflict"}
    },
    summary="更新Asset",
    description="更新Assets资源信息（支持乐观锁）"
)
async def update_asset(asset_id: int, asset: AssetUpdate):
    """
    更新Assets资源
    
    - **asset_id**: Asset ID
    - 支持部分更新，只需传入需要更新的字段
    - 支持乐观锁：传入 expected_version 进行版本校验
    """
    result = await asset_service.update_asset(asset_id, asset)
    if not result:
        raise HTTPException(
            status_code=404,
            detail=f"Asset not found or version conflict: {asset_id}"
        )
    return result


@router.delete(
    "/{asset_id}",
    responses={
        404: {"model": ErrorResponse, "description": "Asset not found"}
    },
    summary="删除Asset",
    description="删除Assets资源（软删除）"
)
async def delete_asset(asset_id: int):
    """
    删除Assets资源（软删除）
    
    - **asset_id**: Asset ID
    """
    success = await asset_service.delete_asset(asset_id)
    if not success:
        raise HTTPException(
            status_code=404,
            detail=f"Asset not found: {asset_id}"
        )
    return {"message": "删除成功", "id": asset_id}
