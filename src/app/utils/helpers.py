"""
工具函数模块
"""

import hashlib
import json
from typing import Any, Optional


def hash_string(text: str) -> str:
    """
    计算字符串的MD5哈希值
    
    Args:
        text: 输入字符串
    
    Returns:
        MD5哈希值
    """
    return hashlib.md5(text.encode('utf-8')).hexdigest()


def safe_json_loads(text: str, default: Any = None) -> Any:
    """
    安全的JSON解析
    
    Args:
        text: JSON字符串
        default: 解析失败时的默认值
    
    Returns:
        解析结果或默认值
    """
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return default


def truncate_string(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    截断字符串
    
    Args:
        text: 输入字符串
        max_length: 最大长度
        suffix: 截断后缀
    
    Returns:
        截断后的字符串
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def normalize_tag(tag: str) -> str:
    """
    规范化标签名
    
    Args:
        tag: 原始标签名
    
    Returns:
        规范化后的标签名
    """
    return tag.strip().lower()


def parse_tags_string(tags_str: str) -> list:
    """
    解析逗号分隔的标签字符串
    
    Args:
        tags_str: 逗号分隔的标签字符串
    
    Returns:
        标签列表
    """
    if not tags_str:
        return []
    return [tag.strip() for tag in tags_str.split(",") if tag.strip()]


def format_tags_string(tags: list) -> str:
    """
    格式化标签列表为逗号分隔字符串
    
    Args:
        tags: 标签列表
    
    Returns:
        逗号分隔的标签字符串
    """
    return ",".join(tags)
