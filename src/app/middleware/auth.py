"""v0_1_1 Phase 2: auth 中间件 — x-stratamatch-user-id 校验 + exempt_paths"""
import logging
import time

import aiosqlite
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import settings

logger = logging.getLogger(__name__)

USER_HEADER = "x-stratamatch-user-id"
CACHE_TTL = 300


class AuthMiddleware(BaseHTTPMiddleware):
    """用户认证中间件 — 三层行为 + exempt_paths"""

    def __init__(self, app):
        super().__init__(app)
        self._cache: dict[str, float] = {}

    async def dispatch(self, request: Request, call_next):
        auth = settings.auth

        # enabled=false → 跳过
        if not auth.enabled:
            return await call_next(request)

        # exempt_paths 豁免
        if request.url.path in auth.exempt_paths:
            return await call_next(request)

        user_id = request.headers.get(USER_HEADER)

        if not user_id:
            if auth.required:
                return JSONResponse(status_code=401, content={"error": "Missing x-stratamatch-user-id header"})
            return await call_next(request)

        if not await self._validate_user(user_id):
            return JSONResponse(status_code=401, content={"error": f"Invalid or disabled user: {user_id}"})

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
