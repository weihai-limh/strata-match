"""
配置管理模块
支持从config.yaml和环境变量加载配置
"""

import os
from pathlib import Path
from typing import List, Optional

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings

# ── 项目路径常量 ──────────────────────────────────────────
# src/app/config.py → .parent=src/app/ → .parent.parent=src/ → .parent.parent.parent=项目根
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
SRC_DIR = PROJECT_ROOT / "src"
DATA_DIR = SRC_DIR / "data"


class ServerSettings(BaseSettings):
    """服务器配置"""
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    reload: bool = False


class DatabaseSettings(BaseSettings):
    """数据库配置"""
    path: str = "data/strata_match.db"
    wal_mode: bool = True


class LLMSettings(BaseSettings):
    """LLM配置"""
    api_base: str = "https://api.openai.com/v1"
    api_key: str = ""
    tag_model: str = "gpt-4o-mini"
    compose_model: str = "gpt-4o-mini"
    timeout: int = 5
    max_retries: int = 1
    max_tokens: int = 200
    temperature: float = 0


class MatchingSettings(BaseSettings):
    """匹配配置"""
    top_n: int = 3
    fallback_strategy: str = "per_type"
    assets_limit: int = 3
    tools_limit: int = 5


class CacheSettings(BaseSettings):
    """缓存配置"""
    enabled: bool = True
    max_size: int = 1000
    ttl: int = 3600


class LoggingSettings(BaseSettings):
    """日志配置"""
    level: str = "INFO"
    file: str = "logs/app.log"
    format: str = "json"


class CORSSettings(BaseSettings):
    """CORS配置"""
    enabled: bool = True
    allow_origins: List[str] = ["*"]
    allow_methods: List[str] = ["*"]
    allow_headers: List[str] = ["*"]


class AuthSettings(BaseSettings):
    """v0_1_1: 用户认证配置（_a: query 移出豁免——token 启用后校验）"""
    enabled: bool = True   # 不假设内网，默认开启
    required: bool = False
    exempt_paths: List[str] = [
        "/api/v1/jobs", "/api/v1/users",
        "/api/v1/prompts", "/api/v1/skills-prompt", "/api/v1/tools",
        "/api/v1/assets", "/api/v1/tags", "/health",
    ]


class TCEndpointSeed(BaseSettings):
    """_a B 线：tc 端点种子"""
    kind: str = "runtime"
    name: str = ""
    alias: str = ""
    url: str = ""
    bind_priority: int = 0


class TCSettings(BaseSettings):
    """_a B 线：多 tc 聚合目录配置"""
    endpoints: List[TCEndpointSeed] = []
    discovery: bool = False      # B 线总开关（C1 主动拉取同引用）
    cache_ttl: int = 60          # 聚合缓存 TTL（秒），yaml 可配


class Settings(BaseSettings):
    """应用配置"""
    server: ServerSettings = ServerSettings()
    database: DatabaseSettings = DatabaseSettings()
    llm: LLMSettings = LLMSettings()
    matching: MatchingSettings = MatchingSettings()
    cache: CacheSettings = CacheSettings()
    logging: LoggingSettings = LoggingSettings()
    cors: CORSSettings = CORSSettings()
    auth: AuthSettings = AuthSettings()
    tc: TCSettings = TCSettings()

    class Config:
        env_prefix = "STRATA_MATCH_"
        env_nested_delimiter = "__"


def load_config() -> Settings:
    """加载配置。从 SRC_DIR/config.yaml 读取"""
    # 尝试从config.yaml加载
    config_path = SRC_DIR / "config.yaml"
    config_data = {}
    
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config_data = yaml.safe_load(f) or {}
    
    # 处理环境变量替换
    def replace_env_vars(value):
        """替换配置中的环境变量"""
        if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
            env_var = value[2:-1]
            return os.getenv(env_var, value)
        return value
    
    # 递归替换环境变量
    def replace_nested(data):
        if isinstance(data, dict):
            return {k: replace_nested(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [replace_nested(item) for item in data]
        else:
            return replace_env_vars(data)
    
    config_data = replace_nested(config_data)
    
    # 创建Settings实例，环境变量优先
    settings = Settings(**config_data)
    
    # 覆盖LLM API Key（如果环境变量存在）
    # 优先 DEEPSEEK_API_KEY，回退 OPENAI_API_KEY（兼容旧配置）
    env_api_key = os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY")
    if env_api_key:
        settings.llm.api_key = env_api_key
    
    return settings


# 全局配置实例
settings = load_config()
