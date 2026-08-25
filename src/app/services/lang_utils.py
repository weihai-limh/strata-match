"""
V0.1.2_b: 多语言取值工具（lang_type 分号语种集合 + *_lang 字符串字典，lang 作 key 过滤）

独立模块，供 match_service / tool_service / asset_service 共用，避免循环依赖。
"""
import json
from typing import List, Optional

from app.models.schemas import SkillsCompactResponse


def resolve_lang_value(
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


def skills_to_compact(skills: List[dict], lang: str = "en") -> List[SkillsCompactResponse]:
    """将 skills_prompt 行转成结构化 SkillsCompactResponse（按 lang 解析 name/content）。"""
    result = []
    for s in skills or []:
        result.append(SkillsCompactResponse(
            key=s.get("key", ""),
            name=resolve_lang_value(
                s.get("name_en", s.get("key")), s.get("lang_type"),
                s.get("name_lang"), lang,
            ) or s.get("key"),
            content=resolve_lang_value(
                s.get("content"), s.get("lang_type"),
                s.get("content_lang"), lang,
            ) or s.get("content", ""),
            tags=s.get("tags"),
        ))
    return result
