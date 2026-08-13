"""v0_1_1 Phase 2: auth 中间件 — x-stratamatch-user-id 校验 + exempt_paths（_a: 统一 token 双轨）"""
import logging
import time

import aiosqlite
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import settings

logger = logging.getLogger(__name__)

USER_HEADER = "x-stratamatch-user-id"
TOKEN_HEADER = "x-stratamatch-token"
SYNTHLOOP_USER_HEADER = "x-synthloop-user-id"
CACHE_TTL = 300


class AuthMiddleware(BaseHTTPMiddleware):
    """用户认证中间件 — 三层行为 + exempt_paths（_a: token 双轨——先验权、再归身份）"""

    def __init__(self, app):
        super().__init__(app)
        self._cache: dict[str, float] = {}

    async def dispatch(self, request: Request, call_next):
        auth = settings.auth

        # enabled=false → 跳过（向后兼容，开箱即用）
        if not auth.enabled:
            return await call_next(request)

        # exempt_paths 豁免（_a: /api/v1/query 已移出）
        if request.url.path in auth.exempt_paths:
            return await call_next(request)

        # _a: token 双轨——先验权（x-stratamatch-token，user/service scope）
        from app.services.token_service import verify_token
        token = request.headers.get(TOKEN_HEADER)
        if not token:
            if auth.required:
                return JSONResponse(status_code=401, content={"error": "Missing x-stratamatch-token header"})
            return await call_next(request)

        user_id = await verify_token("sm", token, "user") or await verify_token("sm", token, "service")
        if user_id is None:
            return JSONResponse(status_code=401, content={"error": "Invalid or unauthorized token"})

        # 再归身份（_a: sl→sm 透传映射）
        incoming = request.headers.get(SYNTHLOOP_USER_HEADER) or request.headers.get(USER_HEADER)
        if incoming:
            from app.services.token_service import map_user_id
            user_id = map_user_id(incoming)
        request.state.stratamatch_user_id = user_id
        return await call_next(request)

    async def _validate_user(self, user_id: str) -> bool:
        cached_at = self._cache.get(user_id)
        if cached_at and (time.time() - cached_at < CACHE_TTL):
            return True

        try:
            import aiosqlite
            from app.database import get_db
            db = await get_db()
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT id, enabled FROM users WHERE id = ?", (user_id,))
            row = await cursor.fetchone()
            if row and row["enabled"]:
                self._cache[user_id] = time.time()
                return True
        except Exception as e:
            logger.error(f"Auth DB query failed: {e}")

        return False
