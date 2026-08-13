"""
LLM服务模块
处理外部LLM API调用
"""

import json
import re
from typing import List, Optional

import httpx
import structlog

from app.config import settings

logger = structlog.get_logger()


# _a 升级：支持 {word} 与 {a.b.c} 点路径与 {a[0]} 数组索引（平面键语义，调用方展平）
_VAR_RE = re.compile(r"\{([A-Za-z_][\w\.\[\]]*)\}")


def fill_template(template: str, slots: dict) -> str:
    """
    V0.1.2_a: 多槽位正则模板引擎（平面键语义）。
    {key} / {a.b.c} / {a[0]} → slots[捕获键]（引擎不做递归解析，调用方展平）；
    未匹配 slot 留空字符串 + WARNING，不抛错。

    Args:
        template: 含 {key} 占位符的模板字符串
        slots: 键值对字典（平面键）

    Returns:
        填充后的字符串
    """
    def _replacer(m):
        key = m.group(1)
        val = slots.get(key)
        if val is None:
            logger.warning("fill_template 未匹配占位符", key=key)
            return ""
        return str(val)
    return _VAR_RE.sub(_replacer, template)


class LLMService:
    """LLM服务类"""
    
    def __init__(self):
        self.api_base = settings.llm.api_base
        self.api_key = settings.llm.api_key
        self.timeout = settings.llm.timeout
        self.max_retries = settings.llm.max_retries
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """获取或创建复用的 HTTP 客户端"""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self.timeout)
        return self._client
    
    async def close(self):
        """关闭 HTTP 客户端"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
    
    async def tag_user_intent(
        self,
        user_ask: str,
        tags: List[dict],
        model: Optional[str] = None
    ) -> List[str]:
        """
        调用LLM识别用户意图，返回匹配的标签列表
        
        Args:
            user_ask: 用户原始意图
            tags: 标签列表，格式 [{"name": "标签名", "description": "描述"}, ...]
            model: 使用的模型，默认使用配置中的tag_model
        
        Returns:
            匹配的标签名列表
        """
        if not self.api_key:
            logger.warning("LLM API Key未配置，返回空标签")
            return []
        
        model = model or settings.llm.tag_model
        
        # 构造标签集字符串
        tags_str = json.dumps(tags, ensure_ascii=False)
        
        # 构造system prompt
        system_prompt = f"""You are an intent tag classifier. Based on the following tag set, identify the tags that best match the user's intent and return them as a JSON array.
Only use the given tag names; do not invent new tags. If none match, return an empty array [].

Tag set: {tags_str}

Reply in the same language as the user's request."""
        
        # 构造请求消息
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_ask}
        ]
        
        try:
            # 调用LLM API
            response = await self._call_llm(
                model=model,
                messages=messages,
                max_tokens=settings.llm.max_tokens,
                temperature=settings.llm.temperature
            )
            
            # 解析响应
            tags_result = self._parse_tags_response(response)
            
            # 校验标签有效性
            valid_tags = self._validate_tags(tags_result, tags)
            
            logger.info(
                "标签化完成",
                user_ask=user_ask[:50],
                raw_tags=tags_result,
                valid_tags=valid_tags
            )
            
            return valid_tags
            
        except Exception as e:
            logger.error("标签化LLM调用失败", error=str(e))
            return []
    
    async def select_skills_tags(
        self,
        user_ask: str,
        skill_candidates: List[dict],
        max_skills: int = 3,
        model: Optional[str] = None
    ) -> List[str]:
        """
        二级 LLM 匹配：从 skills_tags 候选中选出与用户意图最相关的 N 个 skill

        Args:
            user_ask: 用户原始意图
            skill_candidates: 候选 skill 列表，格式 [{"key": "...", "name_cn": "...", "tags": "..."}, ...]
            max_skills: 最多选出 N 个 skill
            model: 使用的模型（默认 4B 轻量模型）

        Returns:
            选中的 skill key 列表
        """
        if not self.api_key:
            logger.warning("LLM API Key未配置，跳过skills匹配")
            return []

        if not skill_candidates:
            return []

        model = model or settings.llm.tag_model  # 复用标签模型（轻量）

        # 构造候选集字符串
        candidates_str = json.dumps(skill_candidates, ensure_ascii=False)

        system_prompt = f"""You are a skill matcher. Based on the user's intent, select the most relevant skills from the candidate set (at most {max_skills}), and return their keys as a JSON array.
If none are relevant, return an empty array []. Only use the given keys; do not invent new ones.

Candidate skills: {candidates_str}

Reply in the same language as the user's request."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_ask}
        ]

        try:
            response = await self._call_llm(
                model=model,
                messages=messages,
                max_tokens=200,
                temperature=0
            )

            result = self._parse_tags_response(response)

            # 校验返回的 key 是否在候选集中
            valid_keys = {s["key"] for s in skill_candidates}
            filtered = [k for k in result if k in valid_keys][:max_skills]

            logger.info(
                "Skills匹配完成",
                user_ask=user_ask[:50],
                candidates_count=len(skill_candidates),
                selected=filtered
            )

            return filtered

        except Exception as e:
            logger.error("Skills匹配LLM调用失败", error=str(e))
            return []

    async def compose_multimodal_prompt(
        self,
        template: str,
        user_ask: str,
        model: Optional[str] = None
    ) -> Optional[str]:
        """
        对多模态模板进行二次LLM整合
        
        Args:
            template: 模板内容，包含 {user_ask} 占位符
            user_ask: 用户原始意图
            model: 使用的模型，默认使用配置中的compose_model
        
        Returns:
            整合后的Prompt，失败返回None
        """
        if not self.api_key:
            logger.warning("LLM API Key未配置，返回None")
            return None
        
        model = model or settings.llm.compose_model
        
        # V0.1.2: 使用 fill_template 替代硬编码 replace
        system_prompt = fill_template(template, {"user_ask": user_ask})
        
        # 构造请求消息
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": "请根据上述要求生成最终提示词"}
        ]
        
        try:
            # 调用LLM API
            response = await self._call_llm(
                model=model,
                messages=messages,
                max_tokens=1000,
                temperature=0.7
            )
            
            logger.info(
                "多模态整合完成",
                user_ask=user_ask[:50],
                response_length=len(response) if response else 0
            )
            
            return response
            
        except Exception as e:
            logger.error("多模态整合LLM调用失败", error=str(e))
            return None
    
    async def _call_llm(
        self,
        model: str,
        messages: List[dict],
        max_tokens: int = 200,
        temperature: float = 0
    ) -> Optional[str]:
        """
        调用LLM API
        
        Args:
            model: 模型名称
            messages: 消息列表
            max_tokens: 最大token数
            temperature: 温度参数
        
        Returns:
            LLM响应内容
        """
        url = f"{self.api_base}/chat/completions"
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature
        }
        
        client = await self._get_client()
        for attempt in range(self.max_retries + 1):
            try:
                response = await client.post(url, json=payload, headers=headers)
                
                if response.status_code != 200:
                    logger.error(
                        "LLM API调用失败",
                        status_code=response.status_code,
                        response=response.text[:200]
                    )
                    if attempt < self.max_retries:
                        continue
                    return None
                
                data = response.json()
                return data["choices"][0]["message"]["content"]
                    
            except httpx.TimeoutException:
                logger.warning(f"LLM API调用超时，重试 {attempt + 1}/{self.max_retries + 1}")
                if attempt < self.max_retries:
                    continue
                return None
            except Exception as e:
                logger.error(f"LLM API调用异常: {str(e)}")
                return None
        
        return None
    
    def _parse_tags_response(self, response: Optional[str]) -> List[str]:
        """
        解析LLM返回的标签响应
        
        Args:
            response: LLM响应内容
        
        Returns:
            标签名列表
        """
        if not response:
            return []
        
        try:
            # 尝试直接解析JSON
            result = json.loads(response)
            if isinstance(result, list):
                return [str(tag) for tag in result]
        except json.JSONDecodeError:
            pass
        
        # 尝试提取[...]片段
        match = re.search(r'\[.*\]', response, re.DOTALL)
        if match:
            try:
                result = json.loads(match.group())
                if isinstance(result, list):
                    return [str(tag) for tag in result]
            except json.JSONDecodeError:
                pass
        
        return []
    
    def _validate_tags(
        self,
        tags_result: List[str],
        valid_tags: List[dict]
    ) -> List[str]:
        """
        校验标签有效性，进行同义词归一化
        
        Args:
            tags_result: LLM返回的标签列表
            valid_tags: 有效标签列表
        
        Returns:
            有效的标签名列表
        """
        # 构建有效标签集合和同义词映射
        valid_tag_names = set()
        synonym_map = {}
        
        for tag in valid_tags:
            name = tag.get("name", "")
            valid_tag_names.add(name)
            
            # 处理同义词
            synonyms = tag.get("synonyms", "")
            if synonyms:
                for synonym in synonyms.split(","):
                    synonym = synonym.strip()
                    if synonym:
                        synonym_map[synonym] = name
        
        # 过滤和归一化标签
        result = []
        for tag in tags_result:
            # 直接匹配
            if tag in valid_tag_names:
                if tag not in result:
                    result.append(tag)
            # 同义词匹配
            elif tag in synonym_map:
                normalized = synonym_map[tag]
                if normalized not in result:
                    result.append(normalized)
        
        return result


# 全局LLM服务实例
llm_service = LLMService()
