"""
工具路由
处理工具资源的CRUD操作
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import (
    ToolResponse, ToolCreate, ToolUpdate, ToolListResponse, ErrorResponse
)
from app.services.tool_service import tool_service

router = APIRouter()


@router.get(
    "",
    response_model=ToolListResponse,
    summary="列出工具",
    description="获取工具列表，支持按子类型过滤和分页"
)
async def list_tools(
    subtype: Optional[str] = Query(None, description="子类型过滤：textcli/mcp/api/sdk"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """
    列出工具
    
    - **subtype**: 子类型过滤，可选值：textcli/mcp/api/sdk
    - **page**: 页码，默认1
    - **page_size**: 每页数量，默认20，最大100
    """
    return await tool_service.list_tools(
        subtype=subtype,
        page=page,
        page_size=page_size
    )


@router.get(
    "/{tool_id_or_name}",
    response_model=ToolResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Tool not found"}
    },
    summary="获取单个工具",
    description="根据ID或名称获取工具详情（name优先）"
)
async def get_tool(tool_id_or_name: str):
    """
    获取单个工具
    
    - **tool_id_or_name**: 工具ID或名称（优先按name查询）
    """
    tool = await tool_service.get_tool_by_id_or_name(tool_id_or_name)
    if not tool:
        raise HTTPException(
            status_code=404,
            detail=f"Tool not found: {tool_id_or_name}"
        )
    return tool


@router.post(
    "",
    response_model=ToolResponse,
    status_code=201,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid request parameters"}
    },
    summary="创建工具",
    description="创建新的工具"
)
async def create_tool(tool: ToolCreate):
    """
    创建工具
    
    - **name**: 工具名称（必填，唯一）
    - **name_lang**: 语言→内容完整字典（可选，如 {"zh":"中文名"}）
    - **subtype**: 子类型（必填）：textcli/mcp/api/sdk
    - **description**: 描述（可选）
    - **description_lang**: 语言→内容完整字典（可选）
    - **definition**: 工具定义（必填，JSON对象）
    - **examples**: 使用示例（可选，字符串数组）
    - **tags**: 标签列表（必填）
    - **weight**: 权重，默认1.0
    """
    try:
        return await tool_service.create_tool(tool)
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


@router.patch(
    "/{tool_id}",
    response_model=ToolResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Tool not found"},
        409: {"model": ErrorResponse, "description": "Version conflict"}
    },
    summary="更新工具",
    description="更新工具信息（支持乐观锁）"
)
async def update_tool(tool_id: int, tool: ToolUpdate):
    """
    更新工具
    
    - **tool_id**: 工具ID
    - 支持部分更新，只需传入需要更新的字段
    - 支持乐观锁：传入 expected_version 进行版本校验
    """
    result = await tool_service.update_tool(tool_id, tool)
    if not result:
        raise HTTPException(
            status_code=404,
            detail=f"Tool not found or version conflict: {tool_id}"
        )
    return result


@router.delete(
    "/{tool_id}",
    responses={
        404: {"model": ErrorResponse, "description": "Tool not found"}
    },
    summary="删除工具",
    description="删除工具（软删除）"
)
async def delete_tool(tool_id: int):
    """
    删除工具（软删除）
    
    - **tool_id**: 工具ID
    """
    success = await tool_service.delete_tool(tool_id)
    if not success:
        raise HTTPException(
            status_code=404,
            detail=f"Tool not found: {tool_id}"
        )
    return {"message": "删除成功", "id": tool_id}
