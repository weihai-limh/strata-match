"""
标签服务模块
处理标签的CRUD操作
"""

from datetime import datetime
from typing import List, Optional

import structlog

from app.database import get_db
from app.models.schemas import TagCreate, TagUpdate, TagResponse

logger = structlog.get_logger()


class TagService:
    """标签服务类"""
    
    async def list_tags(
        self,
        category: Optional[str] = None,
        subcategory: Optional[str] = None,
        is_active: Optional[int] = None
    ) -> List[TagResponse]:
        """
        获取标签列表
        
        Args:
            category: 按类别过滤
            subcategory: 按子类别过滤
            is_active: 按启用状态过滤
        
        Returns:
            标签响应列表
        """
        db = await get_db()
        
        # 构建查询条件
        conditions = []
        params = []
        
        if category:
            conditions.append("category = ?")
            params.append(category)
        
        if subcategory:
            conditions.append("subcategory = ?")
            params.append(subcategory)
        
        if is_active is not None:
            conditions.append("is_active = ?")
            params.append(is_active)
        
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        
        query = f"""
            SELECT * FROM tags
            WHERE {where_clause}
            ORDER BY category, name
        """
        
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        
        # 转换为响应模型
        columns = [description[0] for description in cursor.description]
        result = []
        for row in rows:
            item = dict(zip(columns, row))
            result.append(TagResponse(**item))
        
        return result
    
    async def get_tag(self, tag_id: int) -> Optional[TagResponse]:
        """
        获取单个标签
        
        Args:
            tag_id: 标签ID
        
        Returns:
            标签响应
        """
        db = await get_db()
        
        query = "SELECT * FROM tags WHERE id = ?"
        cursor = await db.execute(query, [tag_id])
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        item = dict(zip(columns, row))
        
        return TagResponse(**item)
    
    async def get_tag_by_name(self, name: str) -> Optional[TagResponse]:
        """
        根据名称获取标签
        
        Args:
            name: 标签名称
        
        Returns:
            标签响应
        """
        db = await get_db()
        
        query = "SELECT * FROM tags WHERE name = ?"
        cursor = await db.execute(query, [name])
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        item = dict(zip(columns, row))
        
        return TagResponse(**item)
    
    async def get_tag_by_id_or_name(self, id_or_name: str) -> Optional[TagResponse]:
        """
        根据ID或名称获取标签（name优先）
        
        Args:
            id_or_name: 标签ID或名称
        
        Returns:
            标签响应
        """
        # 优先按name查询
        result = await self.get_tag_by_name(id_or_name)
        if result:
            return result
        
        # 如果name查不到，尝试按id查询（仅当参数是数字时）
        try:
            tag_id = int(id_or_name)
            return await self.get_tag(tag_id)
        except (ValueError, TypeError):
            return None
    
    async def create_tag(self, tag: TagCreate) -> TagResponse:
        """
        创建标签
        
        Args:
            tag: 标签创建数据
        
        Returns:
            创建的标签响应
        """
        db = await get_db()
        
        # 检查标签名是否已存在
        existing = await self._get_tag_by_name(tag.name)
        if existing:
            raise ValueError(f"标签名 '{tag.name}' 已存在")
        
        now = datetime.utcnow()
        
        query = """
            INSERT INTO tags
            (name, description, category, subcategory, synonyms, is_active,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 1, ?, ?)
        """
        
        params = [
            tag.name,
            tag.description,
            tag.category,
            tag.subcategory,
            tag.synonyms,
            now,
            now
        ]
        
        cursor = await db.execute(query, params)
        await db.commit()
        
        tag_id = cursor.lastrowid
        
        logger.info("标签创建成功", id=tag_id, name=tag.name)
        
        return await self.get_tag(tag_id)
    
    async def update_tag(
        self,
        tag_id: int,
        tag: TagUpdate
    ) -> Optional[TagResponse]:
        """
        更新标签
        
        Args:
            tag_id: 标签ID
            tag: 标签更新数据
        
        Returns:
            更新后的标签响应
        """
        db = await get_db()
        
        # 检查记录是否存在
        existing = await self.get_tag(tag_id)
        if not existing:
            return None
        
        # 如果更新名称，检查是否重复
        if tag.name and tag.name != existing.name:
            duplicate = await self._get_tag_by_name(tag.name)
            if duplicate:
                raise ValueError(f"标签名 '{tag.name}' 已存在")
        
        # 构建更新语句
        update_fields = []
        params = []
        
        if tag.name is not None:
            update_fields.append("name = ?")
            params.append(tag.name)
        
        if tag.description is not None:
            update_fields.append("description = ?")
            params.append(tag.description)
        
        if tag.category is not None:
            update_fields.append("category = ?")
            params.append(tag.category)
        
        if tag.subcategory is not None:
            update_fields.append("subcategory = ?")
            params.append(tag.subcategory)
        
        if tag.synonyms is not None:
            update_fields.append("synonyms = ?")
            params.append(tag.synonyms)
        
        if tag.is_active is not None:
            update_fields.append("is_active = ?")
            params.append(tag.is_active)
        
        if not update_fields:
            return existing
        
        # 更新更新时间
        update_fields.append("updated_at = ?")
        params.append(datetime.utcnow())
        
        # 添加WHERE条件
        params.append(tag_id)
        
        query = f"""
            UPDATE tags
            SET {', '.join(update_fields)}
            WHERE id = ?
        """
        
        await db.execute(query, params)
        await db.commit()
        
        logger.info("标签更新成功", id=tag_id)
        
        return await self.get_tag(tag_id)
    
    async def delete_tag(self, tag_id: int) -> bool:
        """
        删除标签（软删除）
        
        Args:
            tag_id: 标签ID
        
        Returns:
            是否删除成功
        """
        db = await get_db()
        
        # 检查记录是否存在
        existing = await self.get_tag(tag_id)
        if not existing:
            return False
        
        # 软删除：设置is_active=0
        query = """
            UPDATE tags
            SET is_active = 0, updated_at = ?
            WHERE id = ?
        """
        
        await db.execute(query, [datetime.utcnow(), tag_id])
        await db.commit()
        
        logger.info("标签删除成功（软删除）", id=tag_id)
        
        return True
    
    async def _get_tag_by_name(self, name: str) -> Optional[dict]:
        """
        根据名称获取标签
        
        Args:
            name: 标签名
        
        Returns:
            标签字典
        """
        db = await get_db()
        
        query = "SELECT * FROM tags WHERE name = ?"
        cursor = await db.execute(query, [name])
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        return dict(zip(columns, row))


# 全局标签服务实例
tag_service = TagService()
