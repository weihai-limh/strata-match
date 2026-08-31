"""
strata-match 主入口
分层策略匹配引擎
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.middleware.auth import AuthMiddleware
from app.routers import query, prompts, tags, assets, tools, jobs, skills_prompt, admin, users, ingest, memories, feedback

# 配置structlog
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """应用生命周期管理"""
    # 启动时初始化数据库
    logger.info("正在初始化数据库...")
    await init_db()
    logger.info("数据库初始化完成")
    
    yield
    
    # 关闭时清理资源
    from app.services.llm_service import llm_service
    await llm_service.close()
    logger.info("服务关闭")


def create_app() -> FastAPI:
    """创建FastAPI应用"""
    app = FastAPI(
        title="strata-match",
        description="分层策略匹配引擎",
        version="0.1.2",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan
    )
    
    # 配置CORS
    if settings.cors.enabled:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors.allow_origins,
            allow_credentials=False,
            allow_methods=settings.cors.allow_methods,
            allow_headers=settings.cors.allow_headers,
        )

    # v0_1_1 Phase 2: Auth 中间件
    app.add_middleware(AuthMiddleware)

    # 注册路由
    app.include_router(query.router, prefix="/api/v1", tags=["query"])
    app.include_router(prompts.router, prefix="/api/v1/prompts", tags=["prompts"])
    app.include_router(tags.router, prefix="/api/v1/tags", tags=["tags"])
    app.include_router(assets.router, prefix="/api/v1/assets", tags=["assets"])
    app.include_router(tools.router, prefix="/api/v1/tools", tags=["tools"])
    app.include_router(jobs.router, prefix="/api/v1", tags=["jobs"])
    app.include_router(skills_prompt.router, prefix="/api/v1", tags=["skills-prompt"])
    app.include_router(admin.router, prefix="", tags=["admin"])
    app.include_router(users.router, prefix="", tags=["users"])
    app.include_router(ingest.router, prefix="", tags=["ingest"])
    app.include_router(memories.router, prefix="", tags=["memories"])
    app.include_router(feedback.router, prefix="", tags=["feedback"])
    
    # 健康检查
    @app.get("/health", tags=["health"])
    async def health_check():
        """健康检查端点"""
        return {"status": "ok", "service": "strata-match"}
    
    return app


# 创建应用实例
app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.server.host,
        port=settings.server.port,
        reload=settings.server.reload,
        log_level="debug" if settings.server.debug else "info"
    )
