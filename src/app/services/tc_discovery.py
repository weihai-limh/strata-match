"""tc 多端点聚合目录——sync 冷路径（_a B 线）

职责：
- 遍历 tc_endpoints（is_active=1）→ 优先 GET /text-cli/skills（静态清单，成本低）
  → text-cli;query 补充（可选）
- 解析 domain/action/usage/description/estimated_time/is_async → UPSERT tc_directives（幂等）
- UNIQUE(domain, action) 冲突 → bind_priority 大者胜出（选完即唯一）
- 端点不可达 → 跳过该端点，其 tc_directives 行 is_available=0（不跨 provider 切换）
- 缓存 TTL（tc.cache_ttl，懒刷新）+ last_synced_at

红线：sm 只查询不执行——本模块只发起 GET /skills（发现），不发起任何执行调用。
"""

import logging
import time
import uuid
from typing import Optional

import httpx
import structlog

from app.database import get_db

logger = structlog.get_logger()


class TCDiscoveryService:
    """多 tc 端点聚合发现（B 线 sync 冷路径）"""

    def __init__(self, cache_ttl: Optional[int] = None):
        from app.config import settings
        self.cache_ttl = cache_ttl if cache_ttl is not None else settings.tc.cache_ttl
        self._last_sync_at: Optional[float] = None

    def _cache_fresh(self) -> bool:
        """缓存 TTL 判断（懒刷新）"""
        if self._last_sync_at is None:
            return False
        return (time.time() - self._last_sync_at) < self.cache_ttl

    async def _fetch_skills(self, base_url: str) -> list[dict]:
        """GET /text-cli/skills → directives[]（静态清单，Endpoint 聚合后端 Service 的唯一数据源）"""
        # base_url 形如 http://host/text-cli/cli → skills 端点为 http://host/text-cli/skills
        skills_url = base_url.rsplit("/cli", 1)[0] + "/skills"
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(skills_url)
            resp.raise_for_status()
            data = resp.json()
            return data.get("directives", [])

    async def aggregate(self, force: bool = False) -> dict:
        """sync 冷路径：遍历端点 → 聚合 → UPSERT tc_directives（幂等）

        Returns:
            {"endpoints": n, "directives_upserted": n, "unavailable": [names]}
        """
        from app.config import settings

        if not settings.tc.discovery:
            return {"endpoints": 0, "directives_upserted": 0, "unavailable": []}

        if not force and self._cache_fresh():
            return {"endpoints": 0, "directives_upserted": 0, "unavailable": [], "cached": True}

        db = await get_db()

        # 1. 取活跃端点
        cursor = await db.execute(
            "SELECT id, name, alias, url, bind_priority FROM tc_endpoints WHERE is_active = 1"
        )
        endpoints = await cursor.fetchall()

        upserted = 0
        unavailable = []

        for ep in endpoints:
            alias = ep["alias"]
            bind_priority = ep["bind_priority"] or 0
            try:
                directives = await self._fetch_skills(ep["url"])
            except Exception as e:
                # 端点不可达 → 跳过，其 tc_directives 行 is_available=0（不跨 provider 切换）
                logger.warning("tc 端点不可达，标记 is_available=0", name=ep["name"], error=str(e))
                unavailable.append(ep["name"])
                await db.execute(
                    "UPDATE tc_directives SET is_available = 0 WHERE endpoint_alias = ?",
                    (alias,),
                )
                continue

            for d in directives:
                domain = d.get("domain")
                action = d.get("action")
                if not domain or not action:
                    continue

                usage = d.get("usage") or f"{domain};{action}"
                upserted += await self._upsert_directive(
                    db, alias, bind_priority, domain, action, d
                )

        await db.commit()
        self._last_sync_at = time.time()

        logger.info("tc sync 完成", endpoints=len(endpoints), upserted=upserted,
                     unavailable=unavailable)
        return {
            "endpoints": len(endpoints),
            "directives_upserted": upserted,
            "unavailable": unavailable,
        }

    async def _upsert_directive(self, db, alias: str, bind_priority: int,
                                domain: str, action: str, d: dict) -> int:
        """UPSERT 单条 directive；UNIQUE(domain, action) 冲突时 bind_priority 大者胜出。

        Returns:
            1 = 插入/更新，0 = 冲突且败出（跳过）
        """
        # 冲突检测（bind_priority 属 tc_endpoints，经 alias 关联查）
        cursor = await db.execute(
            "SELECT id, endpoint_alias FROM tc_directives WHERE domain = ? AND action = ?",
            (domain, action),
        )
        existing = await cursor.fetchone()

        if existing:
            existing_alias = existing["endpoint_alias"]
            existing_priority = await self._get_endpoint_priority(db, existing_alias)
            if existing_priority >= bind_priority:
                # 既有绑定优先级 >= 候选 → 保留既有（选完即唯一），不覆盖
                return 0
            # 候选胜出 → 更新绑定
            await db.execute(
                """UPDATE tc_directives
                   SET endpoint_alias = ?, usage = ?, description = ?,
                       estimated_time = ?, is_async = ?, is_available = 1, last_synced_at = ?
                   WHERE domain = ? AND action = ?""",
                (alias, d.get("usage") or f"{domain};{action}",
                 d.get("description", ""), d.get("estimated_time", ""),
                 1 if d.get("is_async") else 0, _now(),
                 domain, action),
            )
            return 1

        # 新插入
        await db.execute(
            """INSERT INTO tc_directives
               (id, domain, action, usage, usage_zh, description, description_zh,
                params, params_desc, outputs, estimated_time, is_async,
                endpoint_alias, runtime, is_available, last_synced_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
            (str(uuid.uuid4()), domain, action,
             d.get("usage") or f"{domain};{action}", d.get("usage_zh", ""),
             d.get("description", ""), d.get("description_zh", ""),
             _to_json(d.get("params")), _to_json(d.get("params_desc")),
             _to_json(d.get("outputs")), d.get("estimated_time", ""),
             1 if d.get("is_async") else 0,
             alias, d.get("runtime", ""), _now()),
        )
        return 1

    async def _get_endpoint_priority(self, db, alias: str) -> int:
        """查 alias 对应端点的 bind_priority（同 alias 多行取最大）"""
        cursor = await db.execute(
            "SELECT MAX(bind_priority) AS p FROM tc_endpoints WHERE alias = ?",
            (alias,),
        )
        row = await cursor.fetchone()
        return row["p"] if row and row["p"] is not None else 0


def _now() -> str:
    import datetime
    return datetime.datetime.now().isoformat()


def _to_json(value) -> str:
    import json
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False)
    except Exception:
        return str(value)


# 全局实例
tc_discovery_service = TCDiscoveryService()
