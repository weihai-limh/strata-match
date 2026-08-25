"""
匹配服务模块
处理Prompt匹配和排序逻辑
"""

import json
from typing import List, Optional

import structlog

from app.database import get_db
from app.models.schemas import QueryResponse, ComposeInfo, AssetResponse, ToolCompactResponse, QueryRequest, SkillsCompactResponse
from app.services.llm_service import llm_service, fill_template
from app.services.asset_service import asset_service
from app.services.tool_service import tool_service
from app.config import settings

logger = structlog.get_logger()

# V0.1.2: 相位策略生成提示词模板
PHASE_STRATEGY_TEMPLATE = """You are a strategy generator. Based on the following information, generate a System Prompt suitable for the current work phase.

[Current Phase]
Name: {phase_name}
Description: {phase_description}
Mode: {phase_mode}
Gates: {phase_gates}

[User Intent] {user_ask}
[Available Tools] {available_tools}
[Reference Prior] {best_match_prompt}

Generate a directly usable System Prompt that includes:
1. Role definition and current phase objective
2. Step breakdown (coordinated with gate conditions)
3. Guidance on using available tools
4. Output format requirements

Reply in the same language as the user's request.
Reply in language code: {lang}."""


# V0.1.2_b: 多语言取值工具函数（lang_type 分号语种集合 + *_lang 字符串字典，lang 作 key 过滤）
def _resolve_lang_value(
    fallback: Optional[str],
    lang_type: Optional[str],
    lang_dict: Optional[str],
    lang: str = "en",
) -> str:
    """按 lang 从 *_lang 字符串字典过滤取值；未命中/lang_type 缺失/字典损坏 → 回退 fallback。

    - lang_type: 分号分隔的语种集合（如 "ja;zh"）
    - lang_dict: 语言→内容字符串字典（如 '{"ja":"...","zh":"..."}'）
    - lang: 请求语言（缺省默认 en）
    - lang 在 lang_type 集合内且 lang_dict[lang] 存在 → 取之；否则回退 fallback
    """
    if lang_type and lang_dict:
        try:
            langs = {x.strip() for x in lang_type.split(";") if x.strip()}
            if lang in langs:
                d = json.loads(lang_dict)
                if isinstance(d, dict) and d.get(lang):
                    return d[lang]
        except (json.JSONDecodeError, TypeError):
            pass
    return fallback or ""


def _skills_to_compact(skills: List[dict], lang: str = "en") -> List[SkillsCompactResponse]:
    """_b: 将 skills_prompt 行转成结构化 SkillsCompactResponse（按 lang 解析 name/content）。"""
    result = []
    for s in skills or []:
        result.append(SkillsCompactResponse(
            key=s.get("key", ""),
            name=_resolve_lang_value(
                s.get("name_en", s.get("key")), s.get("lang_type"),
                s.get("name_lang"), lang,
            ) or s.get("key"),
            content=_resolve_lang_value(
                s.get("content"), s.get("lang_type"),
                s.get("content_lang"), lang,
            ) or s.get("content", ""),
            tags=s.get("tags"),
        ))
    return result


class MatchService:
    """匹配服务类"""
    
    async def find_best_prompt(
        self,
        user_ask: str,
        prompt_type: Optional[str] = None,
        subtypes: Optional[str] = None,
        asset_subtypes: Optional[List[str]] = None,
        assets_limit: Optional[int] = None,
        tool_subtypes: Optional[List[str]] = None,
        tools_limit: Optional[int] = None,
        lang: str = "en"
    ) -> QueryResponse:
        """
        查找最佳匹配的Prompt
        
        Args:
            user_ask: 用户原始意图
            prompt_type: Prompt类型（role_play/tool/multimodal/assets）
            subtypes: 子类型
            asset_subtypes: Assets子类型过滤
            assets_limit: Assets返回数量限制
            tool_subtypes: 工具子类型过滤
            tools_limit: 工具返回数量限制
            lang: 请求语言（V0.1.2_b，缺省默认 en）
        
        Returns:
            查询响应
        """
        # 如果是纯Assets查询
        if prompt_type == "assets":
            return await self._handle_assets_only_query(
                user_ask=user_ask,
                asset_subtypes=asset_subtypes,
                assets_limit=assets_limit,
                lang=lang
            )
        
        # 如果是纯工具查询（主动匹配）
        if prompt_type == "tool":
            return await self._handle_tools_only_query(
                user_ask=user_ask,
                tool_subtypes=tool_subtypes,
                tools_limit=tools_limit,
                lang=lang
            )
        
        # 获取标签集
        tags = await self._get_tags(prompt_type, subtypes)
        
        # 调用LLM进行标签化
        matched_tags = await llm_service.tag_user_intent(user_ask, tags)
        
        # 如果标签为空，使用兜底
        if not matched_tags:
            logger.info("标签化结果为空，使用兜底Prompt")
            return await self._get_fallback_response(user_ask, prompt_type, lang)
        
        # 查询匹配的Prompt
        candidates = await self._find_matching_prompts(
            tags=matched_tags,
            prompt_type=prompt_type,
            subtypes=subtypes
        )
        
        # 如果没有匹配结果，使用兜底
        if not candidates:
            logger.info("匹配结果为空，使用兜底Prompt")
            return await self._get_fallback_response(user_ask, prompt_type, lang)
        
        # 获取最佳匹配
        best_match = candidates[0]
        
        # ====== Phase 2: skills-tags 二级匹配 ======
        matched_skills_tags = []
        skills_enhanced_prompt = None
        skills_response = []  # _b: 结构化 skills
        
        if best_match.get("skills_tags"):
            enhanced_result = await self._apply_skills_enhancement(
                user_ask=user_ask,
                candidates=candidates,
                best_match=best_match,
                lang=lang
            )
            if enhanced_result:
                matched_skills_tags = enhanced_result["skills_tags"]
                skills_enhanced_prompt = enhanced_result["enhanced_prompt"]
                skills_response = enhanced_result.get("skills", [])
        
        # 使用增强后的 Prompt（V0.1.2_b: 按 lang 从 *_lang 字典取，未命中回退 best_match["prompt"]）
        primary_prompt = skills_enhanced_prompt or _resolve_lang_value(
            best_match["prompt"],
            best_match.get("lang_type"),
            best_match.get("prompt_lang"),
            lang,
        )
        # ====== Phase 2 END ======
        
        # 匹配Assets
        assets = await self._find_matching_assets(
            tags=matched_tags,
            asset_subtypes=asset_subtypes,
            assets_limit=assets_limit
        )
        
        # 被动匹配工具
        tools = await self._find_matching_tools(
            tags=matched_tags,
            tool_subtypes=tool_subtypes,
            tools_limit=tools_limit
        )
        
        # 处理多模态类型
        if best_match["type"] == "multimodal" and best_match.get("is_template"):
            return await self._handle_multimodal(
                user_ask=user_ask,
                template=best_match,
                candidates=candidates,
                matched_tags=matched_tags,
                assets=assets,
                lang=lang
            )
        
        # 组装响应
        return QueryResponse(
            primary_prompt=primary_prompt,
            candidates=[_resolve_lang_value(c["prompt"], c.get("lang_type"), c.get("prompt_lang"), lang) for c in candidates[1:]],
            matched_tags=matched_tags,
            matched_skills_tags=matched_skills_tags,
            subtype=best_match.get("subtypes"),
            user_ask=user_ask,
            category=best_match["type"],
            compose_info=None,
            assets=assets,
            tools=tools,
            tool_tasks=self._build_tool_tasks(tools),
            skills=skills_response
        )
    
    async def _find_matching_tools(
        self,
        tags: List[str],
        tool_subtypes: Optional[List[str]] = None,
        tools_limit: Optional[int] = None
    ) -> List[ToolCompactResponse]:
        """
        查找匹配的工具
        
        Args:
            tags: 匹配的标签列表
            tool_subtypes: 工具子类型过滤
            tools_limit: 返回数量限制
        
        Returns:
            匹配的工具列表（精简格式）
        """
        if not tags:
            return []
        
        return await tool_service.find_tools_by_tags_compact(
            tags=tags,
            subtypes=tool_subtypes,
            limit=tools_limit
        )

    def _build_tool_tasks(self, tools: List[ToolCompactResponse]) -> Optional[List[dict]]:
        """_a C2：从 is_async 标记的工具生成 ToolTaskRef（仅表达异步属性，不触发编排）"""
        refs = []
        for tool in tools:
            if getattr(tool, "is_async", False):
                refs.append({
                    "task_id": f"{tool.name}-pending",
                    "poll_url": f"/text-cli/tasks/{{task_id}}",
                })
        return refs if refs else None

    async def _auto_inject_aggregated_tools(
        self,
        matched_tags: List[str],
        tool_subtypes: Optional[List[str]] = None,
        top_n: int = 200,
    ) -> List[str]:
        """_a C1：自动注入聚合工具相关子集（domain;action 列表）。

        - 复用 matched_tags 关联 tc_directives 工具（与 tools[] 推荐口径一致）
        - Top-N 上限（防几万行注入 LLM 提示词 token 爆炸）
        - 自动注入失败 → 回退空清单，不阻塞策略生成
        """
        try:
            tools = await self._find_matching_tools(
                tags=matched_tags,
                tool_subtypes=tool_subtypes,
                tools_limit=top_n,
            )
            return [t.usage for t in tools if t.usage]
        except Exception as e:
            logger.warning("C1 自动注入聚合工具失败，回退空清单", error=str(e))
            return []
    
    async def _handle_tools_only_query(
        self,
        user_ask: str,
        tool_subtypes: Optional[List[str]] = None,
        tools_limit: Optional[int] = None,
        lang: str = "en"
    ) -> QueryResponse:
        """
        处理纯工具查询（主动匹配）
        
        Args:
            user_ask: 用户原始意图
            tool_subtypes: 工具子类型过滤
            tools_limit: 工具返回数量限制
            lang: 请求语言（V0.1.2_b，缺省默认 en，透传备用）
        
        Returns:
            查询响应
        """
        # 获取标签集（包括工具标签）
        tags = await self._get_tags(prompt_type="tool")
        
        # 调用LLM进行标签化
        matched_tags = await llm_service.tag_user_intent(user_ask, tags)
        
        # 如果标签为空，返回空工具
        if not matched_tags:
            logger.info("标签化结果为空，返回空工具")
            return QueryResponse(
                primary_prompt="",
                candidates=[],
                matched_tags=[],
                matched_skills_tags=[],
                user_ask=user_ask,
                category="tool",
                compose_info=None,
                assets=[],
                tools=[]
            )
        
        # 查询匹配的工具
        tools = await self._find_matching_tools(
            tags=matched_tags,
            tool_subtypes=tool_subtypes,
            tools_limit=tools_limit
        )
        
        return QueryResponse(
            primary_prompt="",
            candidates=[],
            matched_tags=matched_tags,
            matched_skills_tags=[],
            user_ask=user_ask,
            category="tool",
            compose_info=None,
            assets=[],
            tools=tools,
            tool_tasks=self._build_tool_tasks(tools)
        )
    
    async def _find_matching_assets(
        self,
        tags: List[str],
        asset_subtypes: Optional[List[str]] = None,
        assets_limit: Optional[int] = None
    ) -> List[AssetResponse]:
        """
        查找匹配的Assets
        
        Args:
            tags: 匹配的标签列表
            asset_subtypes: Assets子类型过滤
            assets_limit: 返回数量限制
        
        Returns:
            匹配的Assets列表
        """
        if not tags:
            return []
        
        return await asset_service.find_assets_by_tags(
            tags=tags,
            subtypes=asset_subtypes,
            limit=assets_limit
        )
    
    async def _handle_assets_only_query(
        self,
        user_ask: str,
        asset_subtypes: Optional[List[str]] = None,
        assets_limit: Optional[int] = None,
        lang: str = "en"
    ) -> QueryResponse:
        """
        处理纯Assets查询
        
        Args:
            user_ask: 用户原始意图
            lang: 请求语言（V0.1.2_b，缺省默认 en，透传备用）
            asset_subtypes: Assets子类型过滤
            assets_limit: 返回数量限制
        
        Returns:
            查询响应
        """
        # 获取标签集（包括Assets标签）
        tags = await self._get_tags(prompt_type="assets")
        
        # 调用LLM进行标签化
        matched_tags = await llm_service.tag_user_intent(user_ask, tags)
        
        # 如果标签为空，返回空Assets
        if not matched_tags:
            logger.info("标签化结果为空，返回空Assets")
            return QueryResponse(
                primary_prompt="",
                candidates=[],
                matched_tags=[],
                matched_skills_tags=[],
                user_ask=user_ask,
                category="assets",
                compose_info=None,
                assets=[]
            )
        
        # 查询匹配的Assets
        assets = await self._find_matching_assets(
            tags=matched_tags,
            asset_subtypes=asset_subtypes,
            assets_limit=assets_limit
        )
        
        return QueryResponse(
            primary_prompt="",
            candidates=[],
            matched_tags=matched_tags,
            matched_skills_tags=[],
            user_ask=user_ask,
            category="assets",
            compose_info=None,
            assets=assets
        )
    
    async def query_with_phase(self, request: QueryRequest) -> QueryResponse:
        """
        V0.1.2: 相位驱动的动态策略生成。
        
        流程: tag → skills → find_best_prompt → fill_template → LLM 生成策略
        
        Args:
            request: 完整查询请求（含 phase 信息）
        
        Returns:
            查询响应（composed_by_llm=true）
        """
        phase = request.phase
        user_ask = request.user_ask
        # V0.1.2_b: 相位分支语言（缺省默认 en）
        lang = request.lang or "en"
        
        # 模糊相位兜底：description 过短 → 回退检索路径
        if not phase.description or len(phase.description) < 10:
            logger.info("相位描述过短，回退检索路径",
                         description_len=len(phase.description or ""))
            return await self.find_best_prompt(
                user_ask=user_ask,
                prompt_type=request.types.value if request.types else None,
                subtypes=request.subtypes,
                asset_subtypes=request.asset_subtypes,
                assets_limit=request.assets_limit,
                tool_subtypes=request.tool_subtypes,
                tools_limit=request.tools_limit,
                lang=lang
            )
        
        try:
            # Step 1: 标签化（同现有流程）
            tags = await self._get_tags(
                request.types.value if request.types else None,
                request.subtypes
            )
            matched_tags = await llm_service.tag_user_intent(user_ask, tags)
            
            if not matched_tags:
                return await self._get_fallback_response(user_ask, request.types.value if request.types else None, lang)
            
            # Step 2: 查找最佳匹配 Prompt
            candidates = await self._find_matching_prompts(
                tags=matched_tags,
                prompt_type=request.types.value if request.types else None,
                subtypes=request.subtypes
            )
            
            if not candidates:
                return await self._get_fallback_response(user_ask, request.types.value if request.types else None, lang)
            
            best_match = candidates[0]
            
            # Step 3: Skills 二级匹配
            matched_skills_tags = []
            skills_response = []  # _b: 结构化 skills
            if best_match.get("skills_tags"):
                enhanced_result = await self._apply_skills_enhancement(
                    user_ask=user_ask,
                    candidates=candidates,
                    best_match=best_match,
                    lang=lang
                )
                if enhanced_result:
                    matched_skills_tags = enhanced_result["skills_tags"]
                    skills_response = enhanced_result.get("skills", [])
            
            # Step 3.5: available_tools 解析（_a C1 双来源）
            #   - 调用方显式传 → 以调用方为准（覆盖）
            #   - 未传（None）且 tc.discovery=true → 自动注入聚合工具相关子集（Top-N 200）
            #   - 未传且 tc.discovery=false → 空（同 V0.1.2）
            available_tools = request.available_tools
            if available_tools is None and settings.tc.discovery:
                available_tools = await self._auto_inject_aggregated_tools(
                    matched_tags, tool_subtypes=request.tool_subtypes, top_n=200
                )
            available_tools = available_tools or []

            # Step 4: fill_template + LLM 生成策略
            # V0.1.2_b: best_match prompt 按 lang 取 + fill_template 传 lang
            reference_prompt = _resolve_lang_value(
                best_match.get("prompt", ""), best_match.get("lang_type"),
                best_match.get("prompt_lang"), lang,
            ) or best_match.get("prompt", "")
            filled = fill_template(PHASE_STRATEGY_TEMPLATE, {
                "phase_name": phase.name or "",
                "phase_description": phase.description or "",
                "phase_mode": phase.mode or "",
                "phase_gates": json.dumps(phase.gates) if phase.gates else "",
                "user_ask": user_ask,
                "available_tools": ", ".join(available_tools),
                "best_match_prompt": reference_prompt,
                "lang": lang
            })
            
            # Step 5: LLM 生成策略
            strategy_prompt = await llm_service._call_llm(
                model=settings.llm.compose_model,
                messages=[
                    {"role": "user", "content": filled}
                ],
                max_tokens=1000,
                temperature=0.7
            )
            
            if not strategy_prompt:
                logger.warning("相位策略LLM生成失败，回退检索路径")
                return await self.find_best_prompt(
                    user_ask=user_ask,
                    prompt_type=request.types.value if request.types else None,
                    subtypes=request.subtypes,
                    asset_subtypes=request.asset_subtypes,
                    assets_limit=request.assets_limit,
                    tool_subtypes=request.tool_subtypes,
                    tools_limit=request.tools_limit,
                    lang=lang
                )
            
            # 匹配 Assets / Tools
            assets = await self._find_matching_assets(
                tags=matched_tags,
                asset_subtypes=request.asset_subtypes,
                assets_limit=request.assets_limit
            )
            tools = await self._find_matching_tools(
                tags=matched_tags,
                tool_subtypes=request.tool_subtypes,
                tools_limit=request.tools_limit
            )
            
            logger.info("相位策略生成完成",
                         phase_name=phase.name,
                         description_len=len(phase.description),
                         strategy_len=len(strategy_prompt))
            
            return QueryResponse(
                primary_prompt=strategy_prompt,
                candidates=[_resolve_lang_value(c["prompt"], c.get("lang_type"), c.get("prompt_lang"), lang) for c in candidates[1:]],
                matched_tags=matched_tags,
                matched_skills_tags=matched_skills_tags,
                subtype=best_match.get("subtypes"),
                user_ask=user_ask,
                category=best_match["type"],
                compose_info=ComposeInfo(
                    template_id=None,
                    template_name=None,
                    composed_by_llm=True
                ),
                assets=assets,
                tools=tools,
                tool_tasks=self._build_tool_tasks(tools),
                skills=skills_response
            )
            
        except Exception as e:
            logger.error("相位策略生成异常，回退检索路径", error=str(e))
            return await self.find_best_prompt(
                user_ask=user_ask,
                prompt_type=request.types.value if request.types else None,
                subtypes=request.subtypes,
                asset_subtypes=request.asset_subtypes,
                assets_limit=request.assets_limit,
                tool_subtypes=request.tool_subtypes,
                tools_limit=request.tools_limit,
                lang=lang
            )
    
    async def _get_tags(
        self,
        prompt_type: Optional[str] = None,
        subtypes: Optional[str] = None
    ) -> List[dict]:
        """
        获取标签集
        
        Args:
            prompt_type: Prompt类型
            subtypes: 子类型
        
        Returns:
            标签列表
        """
        db = await get_db()
        
        query = "SELECT name, description, synonyms FROM tags WHERE is_active = 1"
        params = []
        
        if prompt_type:
            query += " AND category = ?"
            params.append(prompt_type)
        
        if subtypes:
            query += " AND subcategory = ?"
            params.append(subtypes)
        
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        
        return [
            {
                "name": row[0],
                "description": row[1],
                "synonyms": row[2] or ""
            }
            for row in rows
        ]
    
    async def _find_matching_prompts(
        self,
        tags: List[str],
        prompt_type: Optional[str] = None,
        subtypes: Optional[str] = None
    ) -> List[dict]:
        """
        查找匹配的Prompt
        
        Args:
            tags: 匹配的标签列表
            prompt_type: Prompt类型
            subtypes: 子类型
        
        Returns:
            匹配的Prompt列表，按得分排序
        """
        db = await get_db()
        
        # 构建查询条件
        conditions = []
        params = []
        
        # 标签匹配条件（使用LIKE查询）
        tag_conditions = []
        for tag in tags:
            tag_conditions.append(f"(',' || tag || ',' LIKE ?)")
            params.append(f"%,{tag},%")
        
        if tag_conditions:
            conditions.append(f"({' OR '.join(tag_conditions)})")
        
        # 类型过滤
        if prompt_type:
            conditions.append("type = ?")
            params.append(prompt_type)
        
        # 子类型过滤
        if subtypes:
            conditions.append("subtypes = ?")
            params.append(subtypes)
        
        # 排除兜底Prompt（除非是唯一结果）
        conditions.append("is_fallback = 0")
        
        # 构建SQL
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        
        query = f"""
            SELECT * FROM prompts_all
            WHERE {where_clause}
            ORDER BY weight DESC, updated_at DESC
            LIMIT ?
        """
        params.append(settings.matching.top_n)
        
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        
        # 转换为字典列表
        columns = [description[0] for description in cursor.description]
        results = []
        for row in rows:
            result = dict(zip(columns, row))
            # 计算匹配得分
            result["score"] = self._calculate_score(result, tags)
            results.append(result)
        
        # 按得分排序
        results.sort(key=lambda x: (x["score"], x["weight"]), reverse=True)
        
        return results
    
    def _calculate_score(self, prompt: dict, matched_tags: List[str]) -> float:
        """
        计算匹配得分
        
        Args:
            prompt: Prompt记录
            matched_tags: 匹配的标签列表
        
        Returns:
            得分
        """
        prompt_tags = set(prompt.get("tag", "").split(","))
        matched_set = set(matched_tags)
        
        # 计算Jaccard相似度
        intersection = len(prompt_tags & matched_set)
        union = len(prompt_tags | matched_set)
        
        if union == 0:
            return 0.0
        
        jaccard = intersection / union
        
        # 结合权重
        weight = prompt.get("weight", 1.0)
        
        return jaccard * weight
    
    # ====== Phase 2: skills-tags 二级匹配方法 ======

    def _extract_skills_candidates(self, candidates: List[dict]) -> List[dict]:
        """
        从匹配到的 Prompt 候选中提取所有 skills_tags

        Args:
            candidates: 匹配到的 Prompt 列表

        Returns:
            去重后的 skill 候选列表 [{"key": "...", "name_cn": "...", "tags": "..."}, ...]
        """
        seen_keys = set()
        skills = []

        for c in candidates:
            raw = c.get("skills_tags", "")
            if not raw:
                continue
            # skills_tags 存储为 JSON 数组字符串或逗号分隔
            try:
                tag_list = json.loads(raw) if raw.startswith("[") else [t.strip() for t in raw.split(",")]
            except (json.JSONDecodeError, Exception):
                tag_list = [t.strip() for t in raw.split(",")]

            for tag in tag_list:
                tag = tag.strip()
                if tag and tag not in seen_keys:
                    seen_keys.add(tag)
                    skills.append({"key": tag, "name_cn": "", "tags": c.get("tag", "")})

        return skills

    async def _query_skills_prompts(self, skill_keys: List[str], subtype: Optional[str] = None) -> List[dict]:
        """
        查询 skills_prompt 表，按 key + applicable_subtypes 过滤

        Args:
            skill_keys: 选中的 skill key 列表
            subtype: 当前 Prompt 的 subtype（用于过滤 applicable_subtypes）

        Returns:
            匹配的 skills_prompt 列表
        """
        if not skill_keys:
            return []

        db = await get_db()

        # 构建 IN 查询
        placeholders = ",".join(["?" for _ in skill_keys])
        query = f"SELECT * FROM skills_prompt WHERE is_active = 1 AND key IN ({placeholders})"
        params = list(skill_keys)

        if subtype:
            query += " AND (applicable_subtypes IS NULL OR applicable_subtypes = '' OR ',' || applicable_subtypes || ',' LIKE ?)"
            params.append(f"%,{subtype},%")

        query += " ORDER BY weight DESC"

        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()

        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in rows]

    async def _apply_skills_enhancement(
        self,
        user_ask: str,
        candidates: List[dict],
        best_match: dict,
        lang: str = "en"
    ) -> Optional[dict]:
        """
        执行 skills-tags 二级匹配全流程：
        1. 提取 skills_tags 候选
        2. LLM 选出相关 skills
        3. 查 skills_prompt 表
        4. 拼接增强 Prompt

        Args:
            user_ask: 用户意图
            candidates: 候选 Prompt 列表
            best_match: 最佳匹配 Prompt
            lang: 请求语言（V0.1.2_b，缺省默认 en）

        Returns:
            {"skills_tags": [...], "enhanced_prompt": "..."} 或 None
        """
        import json

        # 步骤1: 提取 skills_tags
        skill_candidates = self._extract_skills_candidates(candidates)
        if not skill_candidates:
            logger.info("skills_tags为空，跳过二级匹配")
            return None

        logger.info("提取skills_tags候选", count=len(skill_candidates),
                     keys=[s["key"] for s in skill_candidates[:5]])

        # 步骤2: LLM 二级匹配
        selected_keys = await llm_service.select_skills_tags(
            user_ask=user_ask,
            skill_candidates=skill_candidates,
            max_skills=3
        )

        # V0.1.2_b: 主 prompt 按 lang 取（_resolve_lang_value）
        base_prompt = _resolve_lang_value(
            best_match["prompt"], best_match.get("lang_type"),
            best_match.get("prompt_lang"), lang,
        )

        if not selected_keys:
            # skills_tags 不为空但无匹配 → 返回原始 Prompt（不报错）
            logger.info("LLM未选中任何skill，返回原始Prompt")
            return {"skills_tags": [], "enhanced_prompt": base_prompt, "skills": []}

        # 步骤3: 查询 skills_prompt 表
        subtype = best_match.get("subtypes", "")
        skills = await self._query_skills_prompts(selected_keys, subtype)

        if not skills:
            logger.info("skills_prompt查询为空，返回原始Prompt")
            return {"skills_tags": selected_keys, "enhanced_prompt": base_prompt, "skills": []}

        # 步骤4: 拼接 primary_prompt（V0.1.2_b: skill 名称/内容按 lang 取）
        parts = [base_prompt]
        for skill in skills:
            skill_name = _resolve_lang_value(
                skill.get("name_en", skill["key"]), skill.get("lang_type"),
                skill.get("name_lang"), lang,
            ) or skill["key"]
            skill_content = _resolve_lang_value(
                skill.get("content"), skill.get("lang_type"),
                skill.get("content_lang"), lang,
            ) or skill.get("content", "")
            parts.append(f"\n\n---\n## {skill_name}\n{skill_content}")

        enhanced = "\n".join(parts)

        logger.info("Skills增强完成",
                     selected_keys=selected_keys,
                     applied_skills=[s["key"] for s in skills],
                     prompt_len=len(enhanced))

        return {
            "skills_tags": selected_keys,
            "enhanced_prompt": enhanced,
            "skills": _skills_to_compact(skills, lang),
        }

    # ====== Phase 2 END ======

    async def _get_fallback_response(
        self,
        user_ask: str,
        prompt_type: Optional[str] = None,
        lang: str = "en"
    ) -> QueryResponse:
        """
        获取兜底响应
        
        Args:
            user_ask: 用户原始意图
            prompt_type: Prompt类型
            lang: 请求语言（V0.1.2_b，缺省默认 en）
        
        Returns:
            兜底响应
        """
        db = await get_db()
        
        # 优先使用指定类型的兜底Prompt
        if prompt_type:
            query = """
                SELECT * FROM prompts_all
                WHERE type = ? AND is_fallback = 1
                LIMIT 1
            """
            cursor = await db.execute(query, [prompt_type])
        else:
            # 使用默认的role_play兜底
            query = """
                SELECT * FROM prompts_all
                WHERE type = 'role_play' AND is_fallback = 1
                LIMIT 1
            """
            cursor = await db.execute(query)
        
        row = await cursor.fetchone()
        
        if row:
            columns = [description[0] for description in cursor.description]
            fallback = dict(zip(columns, row))
            # V0.1.2_b: 兜底按 lang 取 *_lang
            primary = _resolve_lang_value(
                fallback.get("prompt"), fallback.get("lang_type"),
                fallback.get("prompt_lang"), lang,
            ) or fallback["prompt"]
        else:
            # 内置兜底Prompt
            fallback = {
                "type": "role_play",
                "prompt": "You are a helpful assistant. Answer the user's request professionally.",
                "tag": "通用"
            }
            primary = fallback["prompt"]
        
        return QueryResponse(
            primary_prompt=primary,
            candidates=[],
            matched_tags=[],
            matched_skills_tags=[],
            user_ask=user_ask,
            category=fallback["type"],
            compose_info=None
        )
    
    async def _handle_multimodal(
        self,
        user_ask: str,
        template: dict,
        candidates: List[dict],
        matched_tags: List[str],
        assets: List[AssetResponse] = None,
        lang: str = "en"
    ) -> QueryResponse:
        """
        处理多模态类型
        
        Args:
            user_ask: 用户原始意图
            template: 模板记录
            candidates: 候选列表
            matched_tags: 匹配的标签
            assets: 匹配的Assets
            lang: 请求语言（V0.1.2_b，缺省默认 en）
        
        Returns:
            多模态响应
        """
        # V0.1.2_b: 模板 prompt 按 lang 取
        template_prompt = _resolve_lang_value(
            template["prompt"], template.get("lang_type"),
            template.get("prompt_lang"), lang,
        ) or template["prompt"]

        # 调用LLM进行二次整合
        composed_prompt = await llm_service.compose_multimodal_prompt(
            template=template_prompt,
            user_ask=user_ask
        )
        
        # 如果整合失败，使用降级方案
        if not composed_prompt:
            logger.warning("多模态整合失败，使用降级方案")
            composed_prompt = f"Generate an image prompt for: {user_ask}"
            composed_by_llm = False
        else:
            composed_by_llm = True
        
        return QueryResponse(
            primary_prompt=composed_prompt,
            candidates=[_resolve_lang_value(c["prompt"], c.get("lang_type"), c.get("prompt_lang"), lang) for c in candidates[1:]],
            matched_tags=matched_tags,
            matched_skills_tags=[],
            user_ask=user_ask,
            category="multimodal",
            compose_info=ComposeInfo(
                template_id=template.get("id"),
                template_name=template.get("name"),
                composed_by_llm=composed_by_llm
            ),
            assets=assets or []
        )

