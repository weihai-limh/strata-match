"""
Assets服务模块
处理Assets资源的CRUD和匹配逻辑
"""

import json
from typing import List, Optional

import structlog

from app.database import get_db
from app.models.schemas import (
    AssetResponse, AssetCreate, AssetUpdate, AssetListResponse
)
from app.services.lang_utils import resolve_lang_value  # _b: 多语言取值
from app.config import settings

logger = structlog.get_logger()


class AssetService:
    """Assets服务类"""
    
    async def find_assets_by_tags(
        self,
        tags: List[str],
        subtypes: Optional[List[str]] = None,
        limit: Optional[int] = None,
        lang: str = "en"
    ) -> List[AssetResponse]:
        """
        根据标签匹配Assets
        
        Args:
            tags: 匹配的标签列表
            subtypes: Assets子类型过滤
            limit: 返回数量限制
            lang: 请求语言（V0.1.2_b，缺省默认 en）
        
        Returns:
            匹配的Assets列表，按得分排序
        """
        if not tags:
            return []
        
        db = await get_db()
        
        # 使用配置的默认限制
        if limit is None:
            limit = settings.matching.assets_limit
        
        # 构建查询条件
        conditions = ["is_active = 1"]
        params = []
        
        # 子类型过滤
        if subtypes:
            placeholders = ", ".join(["?" for _ in subtypes])
            conditions.append(f"subtype IN ({placeholders})")
            params.extend(subtypes)
        
        # 标签匹配条件（使用LIKE查询）
        tag_conditions = []
        for tag in tags:
            tag_conditions.append(f"(',' || tags || ',' LIKE ?)")
            params.append(f"%,{tag},%")
        
        if tag_conditions:
            conditions.append(f"({' OR '.join(tag_conditions)})")
        
        # 构建SQL
        where_clause = " AND ".join(conditions)
        
        query = f"""
            SELECT * FROM assets
            WHERE {where_clause}
            ORDER BY weight DESC, updated_at DESC
            LIMIT ?
        """
        params.append(limit)
        
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        
        # 转换为响应模型
        results = []
        for row in rows:
            columns = [description[0] for description in cursor.description]
            asset_dict = dict(zip(columns, row))
            
            # 计算匹配得分
            score = self._calculate_score(asset_dict, tags)
            
            # 解析tags字段
            asset_dict["tags"] = self._parse_tags(asset_dict.get("tags", ""))
            
            # 解析metadata字段
            asset_dict["metadata"] = self._parse_metadata(asset_dict.get("metadata"))
            
            # _b: name_lang/described_lang 按 lang 从完整字典过滤单值（name/described 为兜底）
            name_lang = resolve_lang_value(
                asset_dict.get("name"), asset_dict.get("lang_type"),
                asset_dict.get("name_lang"), lang,
            ) or asset_dict.get("name")
            described_lang = resolve_lang_value(
                asset_dict.get("described"), asset_dict.get("lang_type"),
                asset_dict.get("described_lang"), lang,
            ) or asset_dict.get("described")

            results.append(AssetResponse(
                id=asset_dict["id"],
                name=asset_dict["name"],
                name_cn=asset_dict.get("name_cn"),
                name_lang=name_lang,
                type=asset_dict["type"],
                subtype=asset_dict["subtype"],
                described=asset_dict.get("described"),
                described_cn=asset_dict.get("described_cn"),
                described_lang=described_lang,
                lang_type=asset_dict.get("lang_type"),
                tags=asset_dict["tags"],
                url=asset_dict["url"],
                icon=asset_dict.get("icon"),
                metadata=asset_dict["metadata"],
                weight=asset_dict.get("weight", 1.0),
                version=asset_dict.get("version", 1),
                score=score
            ))
        
        # 按得分排序
        results.sort(key=lambda x: (x.score, x.weight), reverse=True)
        
        return results
    
    def _calculate_score(self, asset: dict, matched_tags: List[str]) -> float:
        """
        计算匹配得分
        
        Args:
            asset: Asset记录
            matched_tags: 匹配的标签列表
        
        Returns:
            得分
        """
        asset_tags = set(self._parse_tags(asset.get("tags", "")))
        matched_set = set(matched_tags)
        
        # 计算Jaccard相似度
        intersection = len(asset_tags & matched_set)
        union = len(asset_tags | matched_set)
        
        if union == 0:
            return 0.0
        
        jaccard = intersection / union
        
        # 结合权重
        weight = asset.get("weight", 1.0)
        
        return jaccard * weight
    
    def _parse_tags(self, tags_str: str) -> List[str]:
        """解析标签字符串"""
        if not tags_str:
            return []
        return [tag.strip() for tag in tags_str.split(",") if tag.strip()]
    
    def _parse_metadata(self, metadata_str: Optional[str]) -> Optional[dict]:
        """解析metadata JSON字符串"""
        if not metadata_str:
            return None
        try:
            return json.loads(metadata_str)
        except json.JSONDecodeError:
            return None
    
    async def get_asset_by_id(self, asset_id: int) -> Optional[AssetResponse]:
        """
        根据ID获取Asset
        
        Args:
            asset_id: Asset ID
        
        Returns:
            Asset响应，不存在返回None
        """
        db = await get_db()
        
        cursor = await db.execute(
            "SELECT * FROM assets WHERE id = ? AND is_active = 1",
            [asset_id]
        )
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        asset_dict = dict(zip(columns, row))
        
        return AssetResponse(
            id=asset_dict["id"],
            name=asset_dict["name"],
            name_cn=asset_dict.get("name_cn"),
            type=asset_dict["type"],
            subtype=asset_dict["subtype"],
            described=asset_dict.get("described"),
            described_cn=asset_dict.get("described_cn"),
            tags=self._parse_tags(asset_dict.get("tags", "")),
            url=asset_dict["url"],
            icon=asset_dict.get("icon"),
            metadata=self._parse_metadata(asset_dict.get("metadata")),
            weight=asset_dict.get("weight", 1.0),
            version=asset_dict.get("version", 1),
            score=0.0
        )
    
    async def get_asset_by_name(self, name: str) -> Optional[AssetResponse]:
        """
        根据名称获取Asset
        
        Args:
            name: Asset名称
        
        Returns:
            Asset响应，不存在返回None
        """
        db = await get_db()
        
        cursor = await db.execute(
            "SELECT * FROM assets WHERE name = ? AND is_active = 1",
            [name]
        )
        row = await cursor.fetchone()
        
        if not row:
            return None
        
        columns = [description[0] for description in cursor.description]
        asset_dict = dict(zip(columns, row))
        
        return AssetResponse(
            id=asset_dict["id"],
            name=asset_dict["name"],
            name_cn=asset_dict.get("name_cn"),
            type=asset_dict["type"],
            subtype=asset_dict["subtype"],
            described=asset_dict.get("described"),
            described_cn=asset_dict.get("described_cn"),
            tags=self._parse_tags(asset_dict.get("tags", "")),
            url=asset_dict["url"],
            icon=asset_dict.get("icon"),
            metadata=self._parse_metadata(asset_dict.get("metadata")),
            weight=asset_dict.get("weight", 1.0),
            version=asset_dict.get("version", 1),
            score=0.0
        )
    
    async def get_asset_by_id_or_name(self, id_or_name: str) -> Optional[AssetResponse]:
        """
        根据ID或名称获取Asset（name优先）
        
        Args:
            id_or_name: Asset ID或名称
        
        Returns:
            Asset响应，不存在返回None
        """
        # 优先按name查询
        result = await self.get_asset_by_name(id_or_name)
        if result:
            return result
        
        # 如果name查不到，尝试按id查询（仅当参数是数字时）
        try:
            asset_id = int(id_or_name)
            return await self.get_asset_by_id(asset_id)
        except (ValueError, TypeError):
            return None
    
    async def list_assets(
        self,
        subtype: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> AssetListResponse:
        """
        列出Assets
        
        Args:
            subtype: 子类型过滤
            page: 页码
            page_size: 每页数量
        
        Returns:
            Asset列表响应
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
        count_query = f"SELECT COUNT(*) FROM assets WHERE {where_clause}"
        cursor = await db.execute(count_query, params)
        total = (await cursor.fetchone())[0]
        
        # 查询分页数据
        offset = (page - 1) * page_size
        query = f"""
            SELECT * FROM assets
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
            asset_dict = dict(zip(columns, row))
            
            items.append(AssetResponse(
                id=asset_dict["id"],
                name=asset_dict["name"],
                name_cn=asset_dict.get("name_cn"),
                type=asset_dict["type"],
                subtype=asset_dict["subtype"],
                described=asset_dict.get("described"),
                described_cn=asset_dict.get("described_cn"),
                tags=self._parse_tags(asset_dict.get("tags", "")),
                url=asset_dict["url"],
                icon=asset_dict.get("icon"),
                metadata=self._parse_metadata(asset_dict.get("metadata")),
                weight=asset_dict.get("weight", 1.0),
                version=asset_dict.get("version", 1),
                score=0.0
            ))
        
        return AssetListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size
        )
    
    async def create_asset(self, asset: AssetCreate) -> AssetResponse:
        """
        创建Asset
        
        Args:
            asset: 创建请求
        
        Returns:
            创建的Asset响应
        """
        db = await get_db()
        
        # 转换tags列表为逗号分隔字符串
        tags_str = ",".join(asset.tags)
        
        # 转换metadata为JSON字符串
        metadata_str = json.dumps(asset.metadata) if asset.metadata else None
        
        cursor = await db.execute("""
            INSERT INTO assets (name, name_cn, type, subtype, described, described_cn, tags, url, icon, metadata, weight)
            VALUES (?, ?, 'assets', ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            asset.name, asset.name_cn, asset.subtype,
            asset.described, asset.described_cn,
            tags_str, asset.url, asset.icon,
            metadata_str, asset.weight
        ))
        
        await db.commit()
        
        # 返回创建的Asset
        asset_id = cursor.lastrowid
        return await self.get_asset_by_id(asset_id)
    
    async def update_asset(
        self,
        asset_id: int,
        asset: AssetUpdate
    ) -> Optional[AssetResponse]:
        """
        更新Asset（乐观锁）
        
        Args:
            asset_id: Asset ID
            asset: 更新请求
        
        Returns:
            更新后的Asset响应，失败返回None
        """
        db = await get_db()
        
        # 检查Asset是否存在
        existing = await self.get_asset_by_id(asset_id)
        if not existing:
            return None
        
        # 乐观锁检查
        if asset.expected_version is not None:
            cursor = await db.execute(
                "SELECT version FROM assets WHERE id = ?",
                [asset_id]
            )
            row = await cursor.fetchone()
            if not row or row[0] != asset.expected_version:
                logger.warning("版本冲突", asset_id=asset_id, expected=asset.expected_version)
                return None
        
        # 构建更新语句
        update_fields = []
        params = []
        
        if asset.name is not None:
            update_fields.append("name = ?")
            params.append(asset.name)
        
        if asset.name_cn is not None:
            update_fields.append("name_cn = ?")
            params.append(asset.name_cn)
        
        if asset.subtype is not None:
            update_fields.append("subtype = ?")
            params.append(asset.subtype)
        
        if asset.described is not None:
            update_fields.append("described = ?")
            params.append(asset.described)
        
        if asset.described_cn is not None:
            update_fields.append("described_cn = ?")
            params.append(asset.described_cn)
        
        if asset.tags is not None:
            update_fields.append("tags = ?")
            params.append(",".join(asset.tags))
        
        if asset.url is not None:
            update_fields.append("url = ?")
            params.append(asset.url)
        
        if asset.icon is not None:
            update_fields.append("icon = ?")
            params.append(asset.icon)
        
        if asset.metadata is not None:
            update_fields.append("metadata = ?")
            params.append(json.dumps(asset.metadata))
        
        if asset.weight is not None:
            update_fields.append("weight = ?")
            params.append(asset.weight)
        
        if asset.is_active is not None:
            update_fields.append("is_active = ?")
            params.append(asset.is_active)
        
        if not update_fields:
            return existing
        
        # 添加版本号递增和更新时间
        update_fields.append("version = version + 1")
        update_fields.append("updated_at = CURRENT_TIMESTAMP")
        
        # 执行更新
        query = f"""
            UPDATE assets
            SET {', '.join(update_fields)}
            WHERE id = ? AND is_active = 1
        """
        params.append(asset_id)
        
        await db.execute(query, params)
        await db.commit()
        
        return await self.get_asset_by_id(asset_id)
    
    async def delete_asset(self, asset_id: int) -> bool:
        """
        删除Asset（软删除）
        
        Args:
            asset_id: Asset ID
        
        Returns:
            是否删除成功
        """
        db = await get_db()
        
        cursor = await db.execute(
            "UPDATE assets SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND is_active = 1",
            [asset_id]
        )
        await db.commit()
        
        return cursor.rowcount > 0


# 全局Assets服务实例
asset_service = AssetService()
