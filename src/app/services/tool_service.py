"""
工具服务模块
处理工具资源的CRUD和匹配逻辑
"""

import json
import re
from typing import List, Optional

import structlog

from app.database import get_db
from app.models.schemas import (
    ToolResponse, ToolCreate, ToolUpdate, ToolListResponse,
    ToolCompactResponse
)
from app.services.lang_utils import resolve_lang_value  # _b: 多语言取值
from app.config import settings

logger = structlog.get_logger()


class ToolService:
    """工具服务类"""
    
    async def find_tools_by_tags(
        self,
        tags: List[str],
        subtypes: Optional[List[str]] = None,
        limit: Optional[int] = None
    ) -> List[ToolResponse]:
        """
        根据标签匹配工具
        
        Args:
            tags: 匹配的标签列表
            subtypes: 工具子类型过滤
            limit: 返回数量限制
        
        Returns:
            匹配的工具列表，按得分排序
        """
        if not tags:
            return []
        
        db = await get_db()
        
        # 使用配置的默认限制
        if limit is None:
            limit = settings.matching.tools_limit
        
        # 构建查询条件
        conditions = ["t.is_active = 1"]
        params = []
        
        # 子类型过滤
        if subtypes:
            placeholders = ", ".join(["?" for _ in subtypes])
            conditions.append(f"t.subtype IN ({placeholders})")
            params.extend(subtypes)
        
        # 标签匹配条件（通过tool_tags关联表）
        tag_conditions = []
        for tag in tags:
            tag_conditions.append("""
                EXISTS (
                    SELECT 1 FROM tool_tags tt
                    JOIN tags tg ON tt.tag_id = tg.id
                    WHERE tt.tool_id = t.id
                    AND (tg.name = ? OR tg.synonyms LIKE ?)
                )
            """)
            params.extend([tag, f"%{tag}%"])
        
        if tag_conditions:
            conditions.append(f"({' OR '.join(tag_conditions)})")
        
        # 构建SQL
        where_clause = " AND ".join(conditions)
        
        query = f"""
            SELECT DISTINCT t.* FROM tools t
            WHERE {where_clause}
            ORDER BY t.weight DESC, t.updated_at DESC
            LIMIT ?
        """
        params.append(limit)
        
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        
        # 转换为响应模型
        results = []
        for row in rows:
            columns = [description[0] for description in cursor.description]
            tool_dict = dict(zip(columns, row))
            
            # 获取工具的标签
            tool_tags = await self._get_tool_tags(tool_dict["id"])
            
            # 计算匹配得分
            score = self._calculate_score(tool_tags, tags)
            
            # 解析definition和examples字段
            definition = self._parse_json(tool_dict.get("definition", "{}"))
            examples = self._parse_json(tool_dict.get("examples", "[]"))
            
            results.append(ToolResponse(
                id=tool_dict["id"],
                name=tool_dict["name"],
                name_cn=tool_dict.get("name_cn"),
                name_lang=tool_dict.get("name_lang"),   # _b: 完整字典，供管理端看全量
                type=tool_dict["type"],
                subtype=tool_dict["subtype"],
                description=tool_dict.get("description"),
                description_cn=tool_dict.get("description_cn"),
                description_lang=tool_dict.get("description_lang"),  # _b: 完整字典
                lang_type=tool_dict.get("lang_type"),   # _b: 分号语种声明
                definition=definition,
                examples=examples,
                tags=tool_tags,
                weight=tool_dict.get("weight", 1.0),
                version=tool_dict.get("version", 1),
                is_active=tool_dict.get("is_active", 1),
                usage=tool_dict.get("usage"),
                endpoint_alias=tool_dict.get("endpoint_alias"),
                estimated_time=tool_dict.get("estimated_time"),
                is_async=False,
                created_at=tool_dict["created_at"],
                updated_at=tool_dict["updated_at"],
                score=score
            ))
        
        # 按得分排序
        results.sort(key=lambda x: (x.score, x.weight), reverse=True)
        
        return results
    
    async def list_tools(
        self,
        subtype: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> ToolListResponse:
        """
        列出工具
        
        Args:
            subtype: 子类型过滤
            page: 页码
            page_size: 每页数量
        
        Returns:
            工具列表响应
        """
        db = await get_db()
        
        # 构建查询条件
        conditions = ["is_active = 1"]
        params = []
        
        if subtype:
            conditions.append("subtype = ?")
            params.append(subtype)
        
        where_clause = " AND ".join(conditions)
        
        # 查询总数
        count_query = f"SELECT COUNT(*) FROM tools WHERE {where_clause}"
        cursor = await db.execute(count_query, params)
        total = (await cursor.fetchone())[0]
        
        # 查询分页数据
        offset = (page - 1) * page_size
        query = f"""
            SELECT * FROM tools
            WHERE {where_clause}
            ORDER BY weight DESC, updated_at DESC
            LIMIT ? OFFSET ?
        """
        params.extend([page_size, offset])
        
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        
        # 转换为响应模型
        items = []
        for row in rows:
            columns = [description[0] for description in cursor.description]
            tool_dict = dict(zip(columns, row))
            
            # 获取工具的标签
            tool_tags = await self._get_tool_tags(tool_dict["id"])
            
            # 解析definition和examples字段
            definition = self._parse_json(tool_dict.get("definition", "{}"))
            examples = self._parse_json(tool_dict.get("examples", "[]"))
            
            items.append(ToolResponse(
                id=tool_dict["id"],
                name=tool_dict["name"],
                name_cn=tool_dict.get("name_cn"),
                type=tool_dict["type"],
                subtype=tool_dict["subtype"],
                description=tool_dict.get("description"),
                description_cn=tool_dict.get("description_cn"),
                definition=definition,
                examples=examples,
                tags=tool_tags,
                weight=tool_dict.get("weight", 1.0),
                version=tool_dict.get("version", 1),
                is_active=tool_dict.get("is_active", 1),
                created_at=tool_dict["created_at"],
                updated_at=tool_dict["updated_at"]
            ))
        
        return ToolListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size
        )
    
    async def get_tool_by_id(self, tool_id: int) -> Optional[ToolResponse]:
        """
        根据ID获取工具
        
        Args:
            tool_id: 工具ID
        
        Returns:
            工具响应，不存在返回None
        """
        db = await get_db()
        
        cursor = await db.execute(
            "SELECT * FROM tools WHERE id = ? AND is_active = 1",
            [tool_id]
        )
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        tool_dict = dict(zip(columns, row))
        
        # 获取工具的标签
        tool_tags = await self._get_tool_tags(tool_dict["id"])
        
        # 解析definition和examples字段
        definition = self._parse_json(tool_dict.get("definition", "{}"))
        examples = self._parse_json(tool_dict.get("examples", "[]"))
        
        return ToolResponse(
            id=tool_dict["id"],
            name=tool_dict["name"],
            name_cn=tool_dict.get("name_cn"),
            type=tool_dict["type"],
            subtype=tool_dict["subtype"],
            description=tool_dict.get("description"),
            description_cn=tool_dict.get("description_cn"),
            definition=definition,
            examples=examples,
            tags=tool_tags,
            weight=tool_dict.get("weight", 1.0),
            version=tool_dict.get("version", 1),
            is_active=tool_dict.get("is_active", 1),
            created_at=tool_dict["created_at"],
            updated_at=tool_dict["updated_at"]
        )
    
    async def get_tool_by_name(self, name: str) -> Optional[ToolResponse]:
        """
        根据名称获取工具
        
        Args:
            name: 工具名称
        
        Returns:
            工具响应，不存在返回None
        """
        db = await get_db()
        
        cursor = await db.execute(
            "SELECT * FROM tools WHERE name = ? AND is_active = 1",
            [name]
        )
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        tool_dict = dict(zip(columns, row))
        
        # 获取工具的标签
        tool_tags = await self._get_tool_tags(tool_dict["id"])
        
        # 解析definition和examples字段
        definition = self._parse_json(tool_dict.get("definition", "{}"))
        examples = self._parse_json(tool_dict.get("examples", "[]"))
        
        return ToolResponse(
            id=tool_dict["id"],
            name=tool_dict["name"],
            name_cn=tool_dict.get("name_cn"),
            type=tool_dict["type"],
            subtype=tool_dict["subtype"],
            description=tool_dict.get("description"),
            description_cn=tool_dict.get("description_cn"),
            definition=definition,
            examples=examples,
            tags=tool_tags,
            weight=tool_dict.get("weight", 1.0),
            version=tool_dict.get("version", 1),
            is_active=tool_dict.get("is_active", 1),
            created_at=tool_dict["created_at"],
            updated_at=tool_dict["updated_at"]
        )
    
    async def get_tool_by_id_or_name(self, id_or_name: str) -> Optional[ToolResponse]:
        """
        根据ID或名称获取工具（name优先）
        
        Args:
            id_or_name: 工具ID或名称
        
        Returns:
            工具响应，不存在返回None
        """
        # 优先按name查询
        result = await self.get_tool_by_name(id_or_name)
        if result:
            return result
        
        # 如果name查不到，尝试按id查询（仅当参数是数字时）
        try:
            tool_id = int(id_or_name)
            return await self.get_tool_by_id(tool_id)
        except (ValueError, TypeError):
            return None
    
    async def create_tool(self, tool: ToolCreate) -> ToolResponse:
        """
        创建工具
        
        Args:
            tool: 创建工具请求
        
        Returns:
            创建的工具响应
        """
        db = await get_db()
        
        # 检查名称是否已存在
        cursor = await db.execute(
            "SELECT id FROM tools WHERE name = ?",
            [tool.name]
        )
        if await cursor.fetchone():
            raise ValueError(f"工具名称已存在: {tool.name}")
        
        # 序列化definition和examples
        definition_json = json.dumps(tool.definition, ensure_ascii=False)
        examples_json = json.dumps(tool.examples, ensure_ascii=False) if tool.examples else None
        
        # 插入工具记录
        cursor = await db.execute("""
            INSERT INTO tools (name, name_cn, type, subtype, description, description_cn, definition, examples, weight)
            VALUES (?, ?, 'tool', ?, ?, ?, ?, ?, ?)
        """, [
            tool.name,
            tool.name_cn,
            tool.subtype.value,
            tool.description,
            tool.description_cn,
            definition_json,
            examples_json,
            tool.weight
        ])
        
        tool_id = cursor.lastrowid
        
        # 处理标签关联
        await self._sync_tool_tags(tool_id, tool.tags)
        
        await db.commit()
        
        # 返回创建的工具
        return await self.get_tool_by_id(tool_id)
    
    async def update_tool(self, tool_id: int, tool: ToolUpdate) -> Optional[ToolResponse]:
        """
        更新工具
        
        Args:
            tool_id: 工具ID
            tool: 更新工具请求
        
        Returns:
            更新后的工具响应，不存在或版本冲突返回None
        """
        db = await get_db()
        
        # 获取当前工具
        cursor = await db.execute(
            "SELECT * FROM tools WHERE id = ? AND is_active = 1",
            [tool_id]
        )
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        current_tool = dict(zip(columns, row))
        
        # 乐观锁检查
        if tool.expected_version is not None and tool.expected_version != current_tool["version"]:
            return None
        
        # 构建更新字段
        update_fields = []
        params = []
        
        if tool.name is not None:
            update_fields.append("name = ?")
            params.append(tool.name)
        
        if tool.name_cn is not None:
            update_fields.append("name_cn = ?")
            params.append(tool.name_cn)
        
        if tool.subtype is not None:
            update_fields.append("subtype = ?")
            params.append(tool.subtype.value)
        
        if tool.description is not None:
            update_fields.append("description = ?")
            params.append(tool.description)
        
        if tool.description_cn is not None:
            update_fields.append("description_cn = ?")
            params.append(tool.description_cn)
        
        if tool.definition is not None:
            update_fields.append("definition = ?")
            params.append(json.dumps(tool.definition, ensure_ascii=False))
        
        if tool.examples is not None:
            update_fields.append("examples = ?")
            params.append(json.dumps(tool.examples, ensure_ascii=False))
        
        if tool.weight is not None:
            update_fields.append("weight = ?")
            params.append(tool.weight)
        
        if tool.is_active is not None:
            update_fields.append("is_active = ?")
            params.append(tool.is_active)
        
        # 更新版本号和时间
        update_fields.append("version = version + 1")
        update_fields.append("updated_at = CURRENT_TIMESTAMP")
        
        if not update_fields:
            return await self.get_tool_by_id(tool_id)
        
        # 执行更新
        set_clause = ", ".join(update_fields)
        params.append(tool_id)
        
        await db.execute(
            f"UPDATE tools SET {set_clause} WHERE id = ?",
            params
        )
        
        # 处理标签关联
        if tool.tags is not None:
            await self._sync_tool_tags(tool_id, tool.tags)
        
        await db.commit()
        
        return await self.get_tool_by_id(tool_id)
    
    async def delete_tool(self, tool_id: int) -> bool:
        """
        删除工具（软删除）
        
        Args:
            tool_id: 工具ID
        
        Returns:
            是否删除成功
        """
        db = await get_db()
        
        # 检查工具是否存在
        cursor = await db.execute(
            "SELECT id FROM tools WHERE id = ? AND is_active = 1",
            [tool_id]
        )
        if not await cursor.fetchone():
            return False
        
        # 软删除
        await db.execute(
            "UPDATE tools SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            [tool_id]
        )
        
        await db.commit()
        
        return True
    
    async def _get_tool_tags(self, tool_id: int) -> List[str]:
        """获取工具的标签列表"""
        db = await get_db()
        
        cursor = await db.execute("""
            SELECT tg.name FROM tool_tags tt
            JOIN tags tg ON tt.tag_id = tg.id
            WHERE tt.tool_id = ?
        """, [tool_id])
        
        rows = await cursor.fetchall()
        return [row[0] for row in rows]
    
    async def _sync_tool_tags(self, tool_id: int, tags: List[str]):
        """同步工具标签关联"""
        db = await get_db()
        
        # 删除现有关联
        await db.execute("DELETE FROM tool_tags WHERE tool_id = ?", [tool_id])
        
        # 获取标签ID
        for tag_name in tags:
            # 先精确匹配
            cursor = await db.execute(
                "SELECT id FROM tags WHERE name = ?",
                [tag_name]
            )
            tag_row = await cursor.fetchone()
            
            # 如果精确匹配不到，尝试模糊匹配
            if not tag_row:
                cursor = await db.execute(
                    "SELECT id FROM tags WHERE name LIKE ? OR synonyms LIKE ?",
                    [f"%{tag_name}%", f"%{tag_name}%"]
                )
                tag_row = await cursor.fetchone()
            
            if tag_row:
                tag_id = tag_row[0]
                await db.execute(
                    "INSERT INTO tool_tags (tool_id, tag_id) VALUES (?, ?)",
                    [tool_id, tag_id]
                )
    
    def _calculate_score(self, tool_tags: List[str], matched_tags: List[str]) -> float:
        """
        计算匹配得分
        
        Args:
            tool_tags: 工具的标签列表
            matched_tags: 匹配的标签列表
        
        Returns:
            得分
        """
        tool_tag_set = set(tool_tags)
        matched_set = set(matched_tags)
        
        # 计算Jaccard相似度
        intersection = len(tool_tag_set & matched_set)
        union = len(tool_tag_set | matched_set)
        
        if union == 0:
            return 0.0
        
        return intersection / union
    
    def _parse_json(self, json_str: Optional[str]) -> any:
        """解析JSON字符串"""
        if not json_str:
            return None
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            return None
    
    def _extract_params_from_command(self, command: str) -> List[str]:
        """
        从command模板中提取参数
        
        Args:
            command: 命令模板，如 "AI:tc-math;eval,{expression}"
        
        Returns:
            参数列表，如 ["expression"]
        """
        if not command:
            return []
        # 匹配 {param_name} 格式的参数
        matches = re.findall(r'\{(\w+)\}', command)
        return list(set(matches))  # 去重
    
    def _to_compact_response(self, tool: ToolResponse, lang: str = "en") -> ToolCompactResponse:
        """
        将工具转换为精简响应格式
        
        Args:
            tool: 完整工具响应
            lang: 请求语言（V0.1.2_b，缺省默认 en）
        
        Returns:
            精简响应
        """
        definition = tool.definition or {}
        
        # textcli 工具：提取 command 和 params
        command = None
        params = None
        if tool.subtype == "textcli":
            command = definition.get("command", "")
            params = self._extract_params_from_command(command)
        
        # mcp/api/sdk 工具：保留完整 definition
        compact_definition = None
        if tool.subtype != "textcli":
            compact_definition = definition
        
        # _b: name_lang/description_lang 按 lang 从完整字典过滤单值（name/description 为兜底）
        name_lang = resolve_lang_value(
            tool.name, tool.lang_type, getattr(tool, "name_lang", None), lang,
        ) or tool.name
        description_lang = resolve_lang_value(
            tool.description, tool.lang_type, getattr(tool, "description_lang", None), lang,
        ) or tool.description

        return ToolCompactResponse(
            id=tool.id,
            name=tool.name,
            name_lang=name_lang,
            subtype=tool.subtype,
            description=tool.description,
            description_lang=description_lang,
            command=command,
            params=params,
            definition=compact_definition,
            examples=tool.examples,
            tags=tool.tags,
            weight=tool.weight,
            score=getattr(tool, 'score', 0.0),
            usage=getattr(tool, 'usage', None),
            endpoint_alias=getattr(tool, 'endpoint_alias', None),
            estimated_time=getattr(tool, 'estimated_time', None),
            is_async=bool(getattr(tool, 'is_async', False))
        )
    
    async def find_tools_by_tags_compact(
        self,
        tags: List[str],
        subtypes: Optional[List[str]] = None,
        limit: Optional[int] = None,
        lang: str = "en"
    ) -> List[ToolCompactResponse]:
        """
        根据标签匹配工具（返回精简格式）

        Args:
            tags: 匹配的标签列表
            subtypes: 工具子类型过滤
            limit: 返回数量限制
            lang: 请求语言（V0.1.2_b，缺省默认 en）

        Returns:
            匹配的工具列表（精简格式），按得分排序
        """
        # 获取完整工具列表
        tools = await self.find_tools_by_tags(tags, subtypes, limit)

        # _a B4：聚合发现值（tc_directives）优先——覆盖 usage/endpoint_alias/estimated_time
        aggregated = await self._merge_aggregated_tools(tools)

        # 转换为精简格式
        return [self._to_compact_response(tool, lang) for tool in aggregated]

    async def _merge_aggregated_tools(self, tools: List[ToolResponse]) -> List[ToolResponse]:
        """_a B4：从 tc_directives 聚合行覆盖工具元数据（usage 聚合优先 / alias / estimated_time / is_async）"""
        if not tools:
            return tools

        from app.config import settings
        if not settings.tc.discovery:
            return tools  # B 线休眠 → 本地副本（V0.1.2 行为）

        from app.database import get_db
        db = await get_db()
        # 缓存：domain;action 前缀 → tc_directives 行（is_available=1）
        directives_by_usage = {}
        cursor = await db.execute(
            "SELECT usage, usage_zh, description, endpoint_alias, estimated_time, is_async "
            "FROM tc_directives WHERE is_available = 1"
        )
        for row in await cursor.fetchall():
            usage_key = (row["usage"] or "").split(",")[0].strip()
            if usage_key:
                directives_by_usage[usage_key] = dict(row)

        result = []
        for tool in tools:
            # 从工具的 usage/command 提取 domain;action 前缀
            usage = getattr(tool, "usage", None) or ""
            if not usage:
                command = (tool.definition or {}).get("command", "") if tool.subtype == "textcli" else ""
                usage = command
                for prefix in ("AI:", "指令:"):
                    if usage.startswith(prefix):
                        usage = usage[len(prefix):]
                        break
            # 匹配 domain;action 前缀
            usage_key = usage.split(",")[0].strip()
            agg = directives_by_usage.get(usage_key)

            if agg:
                # 聚合优先：usage/endpoint_alias/estimated_time/is_async 覆盖
                tool.usage = agg.get("usage") or tool.usage
                tool.endpoint_alias = agg.get("endpoint_alias") or tool.endpoint_alias
                tool.estimated_time = agg.get("estimated_time") or tool.estimated_time
                tool.is_async = bool(agg.get("is_async"))
            result.append(tool)
        return result


# 创建全局服务实例
tool_service = ToolService()
