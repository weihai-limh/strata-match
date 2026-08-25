"""
Prompt服务模块
处理Prompt的CRUD操作
"""

from datetime import datetime
from typing import List, Optional

import structlog

from app.database import get_db
from app.models.schemas import (
    PromptCreate,
    PromptUpdate,
    PromptResponse,
    PromptListResponse,
)

logger = structlog.get_logger()


class PromptService:
    """Prompt服务类"""
    
    async def list_prompts(
        self,
        prompt_type: str,
        tag: Optional[str] = None,
        subtypes: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> PromptListResponse:
        """
        获取Prompt列表
        
        Args:
            prompt_type: Prompt类型
            tag: 按标签过滤
            subtypes: 按子类型过滤
            page: 页码
            page_size: 每页数量
        
        Returns:
            Prompt列表响应
        """
        db = await get_db()
        
        # 构建查询条件
        conditions = ["type = ?"]
        params = [prompt_type]
        
        if tag:
            conditions.append("(',' || tag || ',' LIKE ?)")
            params.append(f"%,{tag},%")
        
        if subtypes:
            conditions.append("subtypes = ?")
            params.append(subtypes)
        
        where_clause = " AND ".join(conditions)
        
        # 查询总数
        count_query = f"SELECT COUNT(*) FROM prompts_{prompt_type} WHERE {where_clause}"
        cursor = await db.execute(count_query, params)
        total = (await cursor.fetchone())[0]
        
        # 查询分页数据
        offset = (page - 1) * page_size
        data_query = f"""
            SELECT * FROM prompts_{prompt_type}
            WHERE {where_clause}
            ORDER BY weight DESC, updated_at DESC
            LIMIT ? OFFSET ?
        """
        params.extend([page_size, offset])
        
        cursor = await db.execute(data_query, params)
        rows = await cursor.fetchall()
        
        # 转换为响应模型
        columns = [description[0] for description in cursor.description]
        items = []
        for row in rows:
            item = dict(zip(columns, row))
            item["type"] = prompt_type
            items.append(PromptResponse(**item))
        
        return PromptListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size
        )
    
    async def get_prompt(
        self,
        prompt_type: str,
        prompt_id: int
    ) -> Optional[PromptResponse]:
        """
        获取单个Prompt
        
        Args:
            prompt_type: Prompt类型
            prompt_id: Prompt ID
        
        Returns:
            Prompt响应
        """
        db = await get_db()
        
        query = f"SELECT * FROM prompts_{prompt_type} WHERE id = ?"
        cursor = await db.execute(query, [prompt_id])
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        item = dict(zip(columns, row))
        item["type"] = prompt_type
        
        return PromptResponse(**item)
    
    async def get_prompt_by_name(
        self,
        prompt_type: str,
        name: str
    ) -> Optional[PromptResponse]:
        """
        根据名称获取Prompt
        
        Args:
            prompt_type: Prompt类型
            name: Prompt名称
        
        Returns:
            Prompt响应
        """
        db = await get_db()
        
        query = f"SELECT * FROM prompts_{prompt_type} WHERE name = ?"
        cursor = await db.execute(query, [name])
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        item = dict(zip(columns, row))
        item["type"] = prompt_type
        
        return PromptResponse(**item)
    
    async def get_prompt_by_id_or_name(
        self,
        prompt_type: str,
        id_or_name: str
    ) -> Optional[PromptResponse]:
        """
        根据ID或名称获取Prompt（name优先）
        
        Args:
            prompt_type: Prompt类型
            id_or_name: Prompt ID或名称
        
        Returns:
            Prompt响应
        """
        # 优先按name查询
        result = await self.get_prompt_by_name(prompt_type, id_or_name)
        if result:
            return result
        
        # 如果name查不到，尝试按id查询（仅当参数是数字时）
        try:
            prompt_id = int(id_or_name)
            return await self.get_prompt(prompt_type, prompt_id)
        except (ValueError, TypeError):
            return None
    
    async def create_prompt(
        self,
        prompt_type: str,
        prompt: PromptCreate
    ) -> PromptResponse:
        """
        创建Prompt
        
        Args:
            prompt_type: Prompt类型
            prompt: Prompt创建数据
        
        Returns:
            创建的Prompt响应
        """
        db = await get_db()
        
        now = datetime.utcnow()
        
        query = f"""
            INSERT INTO prompts_{prompt_type}
            (type, tag, subtypes, skills_tags, name, name_lang, described, described_lang,
             prompt, prompt_lang, user_ask, user_ask_lang, weight, is_fallback,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        params = [
            prompt_type,
            prompt.tag,
            prompt.subtypes,
            prompt.skills_tags,
            prompt.name,
            prompt.name_lang,
            prompt.described,
            prompt.described_lang,
            prompt.prompt,
            prompt.prompt_lang,
            prompt.user_ask,
            prompt.user_ask_lang,
            prompt.weight,
            prompt.is_fallback,
            now,
            now
        ]
        
        cursor = await db.execute(query, params)
        await db.commit()
        
        # 获取插入的ID
        prompt_id = cursor.lastrowid
        
        logger.info("Prompt创建成功", type=prompt_type, id=prompt_id)
        
        # 返回创建的记录
        return await self.get_prompt(prompt_type, prompt_id)
    
    async def update_prompt(
        self,
        prompt_type: str,
        prompt_id: int,
        prompt: PromptUpdate
    ) -> Optional[PromptResponse]:
        """
        更新Prompt
        
        Args:
            prompt_type: Prompt类型
            prompt_id: Prompt ID
            prompt: Prompt更新数据
        
        Returns:
            更新后的Prompt响应
        """
        db = await get_db()
        
        # 检查记录是否存在
        existing = await self.get_prompt(prompt_type, prompt_id)
        if not existing:
            return None
        
        # 检查版本号（乐观锁）
        if prompt.expected_version is not None:
            if existing.version != prompt.expected_version:
                raise ValueError(
                    f"Version conflict: expected version {prompt.expected_version}, "
                    f"actual version {existing.version}"
                )
        
        # 构建更新语句
        update_fields = []
        params = []
        
        if prompt.tag is not None:
            update_fields.append("tag = ?")
            params.append(prompt.tag)
        
        if prompt.subtypes is not None:
            update_fields.append("subtypes = ?")
            params.append(prompt.subtypes)
        
        if prompt.skills_tags is not None:
            update_fields.append("skills_tags = ?")
            params.append(prompt.skills_tags)
        
        if prompt.name is not None:
            update_fields.append("name = ?")
            params.append(prompt.name)
        
        if prompt.name_lang is not None:
            update_fields.append("name_lang = ?")
            params.append(prompt.name_lang)
        
        if prompt.described is not None:
            update_fields.append("described = ?")
            params.append(prompt.described)
        
        if prompt.described_lang is not None:
            update_fields.append("described_lang = ?")
            params.append(prompt.described_lang)
        
        if prompt.prompt is not None:
            update_fields.append("prompt = ?")
            params.append(prompt.prompt)
        
        if prompt.prompt_lang is not None:
            update_fields.append("prompt_lang = ?")
            params.append(prompt.prompt_lang)
        
        if prompt.user_ask is not None:
            update_fields.append("user_ask = ?")
            params.append(prompt.user_ask)
        
        if prompt.user_ask_lang is not None:
            update_fields.append("user_ask_lang = ?")
            params.append(prompt.user_ask_lang)
        
        if prompt.weight is not None:
            update_fields.append("weight = ?")
            params.append(prompt.weight)
        
        if prompt.is_fallback is not None:
            update_fields.append("is_fallback = ?")
            params.append(prompt.is_fallback)
        
        if not update_fields:
            return existing
        
        # 更新版本号和更新时间
        update_fields.append("version = version + 1")
        update_fields.append("updated_at = ?")
        params.append(datetime.utcnow())
        
        # 添加WHERE条件
        params.append(prompt_id)
        
        query = f"""
            UPDATE prompts_{prompt_type}
            SET {', '.join(update_fields)}
            WHERE id = ?
        """
        
        await db.execute(query, params)
        await db.commit()
        
        logger.info("Prompt更新成功", type=prompt_type, id=prompt_id)
        
        # 返回更新后的记录
        return await self.get_prompt(prompt_type, prompt_id)
    
    async def delete_prompt(
        self,
        prompt_type: str,
        prompt_id: int
    ) -> bool:
        """
        删除Prompt
        
        Args:
            prompt_type: Prompt类型
            prompt_id: Prompt ID
        
        Returns:
            是否删除成功
        """
        db = await get_db()
        
        # 检查记录是否存在
        existing = await self.get_prompt(prompt_type, prompt_id)
        if not existing:
            return False
        
        # 执行删除
        query = f"DELETE FROM prompts_{prompt_type} WHERE id = ?"
        await db.execute(query, [prompt_id])
        await db.commit()
        
        logger.info("Prompt删除成功", type=prompt_type, id=prompt_id)
        
        return True


# 全局Prompt服务实例
prompt_service = PromptService()
