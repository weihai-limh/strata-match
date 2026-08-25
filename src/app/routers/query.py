"""
查询路由
处理Prompt智能匹配查询 + Phase 3: Job集成 + V0.1.2: 相位驱动策略生成
"""

from fastapi import APIRouter, HTTPException

from app.models.schemas import QueryRequest, QueryResponse, ErrorResponse
from app.services.match_service import MatchService
from app.services.llm_service import LLMService
from app.services.job_service import job_service

router = APIRouter()


@router.post(
    "/query",
    response_model=QueryResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid request parameters"},
        422: {"model": ErrorResponse, "description": "Parameter validation failed"},
        500: {"model": ErrorResponse, "description": "Internal server error"}
    },
    summary="智能查询Prompt",
    description="根据用户意图智能匹配最合适的System Prompt"
)
async def query_prompt(request: QueryRequest):
    """
    主查询接口
    
    - **user_ask**: 用户原始意图（必填）
    - **types**: Prompt类型，可选值：role_play/tool/multimodal
    - **subtypes**: 子类型，与types配合使用
    - **context**: Phase 3 上下文感知参数（job_id/step/previous_queries/conversation_stage）
    - **phase**: V0.1.2 工作流相位信息——非空时进入相位驱动策略生成
    - **available_tools**: V0.1.2 可用工具列表——domain;action 格式
    """
    try:
        # Phase 3: Job 上下文感知
        ctx = request.context or {}
        job_id = ctx.get("job_id")
        step = ctx.get("step", 1)
        source_type = "gateway" if (job_id and job_id.startswith("sg-")) else "strata-match"

        # 自动创建/获取 Job
        if job_id:
            await job_service.get_or_create(job_id, source_type, request.user_ask)

        # 执行匹配
        match_service = MatchService()

        # V0.1.2: 相位路由分支
        if request.phase is not None and request.phase.description:
            result = await match_service.query_with_phase(request)
        else:
            result = await match_service.find_best_prompt(
                user_ask=request.user_ask,
                prompt_type=request.types.value if request.types else None,
                subtypes=request.subtypes,
                asset_subtypes=request.asset_subtypes,
                assets_limit=request.assets_limit,
                tool_subtypes=request.tool_subtypes,
                tools_limit=request.tools_limit,
                lang=request.lang or "en"
            )

        # Phase 3: 记录步骤到 Job
        if job_id:
            await job_service.append_step(
                job_id=job_id,
                step=step,
                query=request.user_ask,
                result=result.primary_prompt[:500],
                matched_tags=result.matched_tags
            )

        return result
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Query processing failed: {str(e)}"
        )
