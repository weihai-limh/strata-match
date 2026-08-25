"""
数据模型定义
Pydantic模型用于请求/响应验证
"""

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class PromptType(str, Enum):
    """Prompt类型枚举"""
    ROLE_PLAY = "role_play"
    TOOL = "tool"
    MULTIMODAL = "multimodal"
    ASSETS = "assets"


class PromptSubtype(str, Enum):
    """Prompt子类型枚举（领域分类）"""
    DOCUMENT_WRITING = "document_writing"
    CODE_GENERATION = "code_generation"
    CODE_REVIEW = "code_review"
    CREATIVE_WRITING = "creative_writing"
    DATA_ANALYSIS = "data_analysis"
    DESIGN_GENERATION = "design_generation"
    TRANSLATION = "translation"
    GENERAL_QA = "general_qa"


class PhaseRequest(BaseModel):
    """V0.1.2: 工作流相位请求模型"""
    index: Optional[int] = None
    name: Optional[str] = None
    description: Optional[str] = None
    mode: Optional[str] = None
    gates: Optional[dict] = None


class QueryRequest(BaseModel):
    """查询请求模型"""
    user_ask: str = Field(..., min_length=1, description="用户原始意图")
    lang: Optional[str] = Field(None, description="V0.1.2_b: 请求语言，可选，缺省默认 en")
    types: Optional[PromptType] = Field(None, description="Prompt类型，可选")
    subtypes: Optional[str] = Field(None, description="子类型，可选")
    asset_subtypes: Optional[List[str]] = Field(None, description="Assets子类型过滤，可选")
    assets_limit: Optional[int] = Field(None, ge=1, le=20, description="Assets返回数量，可选")
    tool_subtypes: Optional[List[str]] = Field(None, description="工具子类型过滤，可选：textcli/mcp/api/sdk")
    tools_limit: Optional[int] = Field(None, ge=1, le=20, description="工具返回数量，可选")
    context: Optional[dict] = Field(None, description="上下文感知参数（job_id/step/previous_queries/conversation_stage）")
    phase: Optional[PhaseRequest] = Field(None, description="V0.1.2: 工作流相位信息")
    available_tools: Optional[List[str]] = Field(None, description="V0.1.2: 可用工具列表，domain;action 格式")


class ComposeInfo(BaseModel):
    """多模态整合信息"""
    template_id: Optional[int] = Field(None, description="模板ID")
    template_name: Optional[str] = Field(None, description="模板名称")
    composed_by_llm: bool = Field(False, description="是否由LLM整合")


class AssetResponse(BaseModel):
    """Asset响应模型"""
    id: int
    name: str
    name_lang: Optional[str] = Field(None, description="_b: 语言→内容完整字典（DB *_lang 列原样）")
    type: str
    subtype: str
    described: Optional[str] = None
    described_lang: Optional[str] = Field(None, description="_b: 语言→内容完整字典（DB *_lang 列原样）")
    lang_type: Optional[str] = Field(None, description="_b: 分号分隔语种声明（如 zh）")
    tags: List[str] = Field(default_factory=list, description="标签列表")
    url: str
    icon: Optional[str] = None
    metadata: Optional[dict] = None
    weight: float = 1.0
    version: int = 1
    score: float = Field(0.0, description="匹配得分")


class AssetCreate(BaseModel):
    """创建Asset请求"""
    name: str = Field(..., min_length=1, max_length=100, description="资源名称")
    name_lang: Optional[str] = Field(None, max_length=500, description="_b: 语言→内容完整字典（如 {\"zh\":\"中文名\"}）")
    subtype: str = Field(..., description="子类型：image_pose/image_depth/image_style")
    described: Optional[str] = Field(None, max_length=500, description="英文描述")
    described_lang: Optional[str] = Field(None, max_length=1000, description="_b: 语言→内容完整字典")
    tags: List[str] = Field(..., min_length=1, description="标签列表")
    url: str = Field(..., description="资源URL")
    icon: Optional[str] = Field(None, description="图标/缩略图URL")
    metadata: Optional[dict] = Field(None, description="扩展元数据")
    weight: float = Field(1.0, ge=0, description="权重")


class AssetUpdate(BaseModel):
    """更新Asset请求"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    name_lang: Optional[str] = Field(None, max_length=500, description="_b: 语言→内容完整字典")
    subtype: Optional[str] = None
    described: Optional[str] = Field(None, max_length=500)
    described_lang: Optional[str] = Field(None, max_length=1000, description="_b: 语言→内容完整字典")
    tags: Optional[List[str]] = None
    url: Optional[str] = None
    icon: Optional[str] = None
    metadata: Optional[dict] = None
    weight: Optional[float] = Field(None, ge=0)
    is_active: Optional[int] = Field(None, ge=0, le=1)
    expected_version: Optional[int] = Field(None, description="期望版本号，用于乐观锁")


class AssetListResponse(BaseModel):
    """Asset列表响应"""
    items: List[AssetResponse]
    total: int
    page: int
    page_size: int


class TextcliToolCompact(BaseModel):
    """textcli工具精简格式"""
    name: str
    name_lang: Optional[str] = None
    command: str
    description: Optional[str] = None
    description_lang: Optional[str] = None
    params: List[str] = Field(default_factory=list, description="从command模板推导的参数列表")
    examples: Optional[List[str]] = None
    tags: List[str] = Field(default_factory=list)
    weight: float = 1.0
    score: float = 0.0


class McpToolCompact(BaseModel):
    """mcp工具精简格式（完整JSON Schema）"""
    name: str
    name_lang: Optional[str] = None
    description: Optional[str] = None
    description_lang: Optional[str] = None
    definition: dict
    tags: List[str] = Field(default_factory=list)
    weight: float = 1.0
    score: float = 0.0


class ToolCompactResponse(BaseModel):
    """工具精简响应（统一格式）"""
    id: int
    name: str
    name_lang: Optional[str] = Field(None, description="_b: 按 lang 过滤后的名称单值（name 为兜底）")
    subtype: str
    description: Optional[str] = None
    description_lang: Optional[str] = Field(None, description="_b: 按 lang 过滤后的描述单值（description 为兜底）")
    # textcli 精简字段
    command: Optional[str] = None
    params: Optional[List[str]] = None
    # mcp/api/sdk 完整定义
    definition: Optional[dict] = None
    examples: Optional[List[str]] = None
    tags: List[str] = Field(default_factory=list)
    weight: float = 1.0
    score: float = 0.0
    usage: Optional[str] = Field(None, description="V0.1.2: domain;action 规范工具标识")
    endpoint_alias: Optional[str] = Field(None, description="_a: 逻辑端点名（tc_endpoints.alias，可选路由增强）")
    estimated_time: Optional[str] = Field(None, description="_a: 耗时预估（可选，缺失静默跳过）")
    is_async: bool = Field(False, description="_a: 异步属性标记（tc_directives.is_async，ToolTaskRef 载体）")


class ToolTaskRef(BaseModel):
    """_a: 工具异步属性引用（C2，仅表达"工具是异步的"元信息——不触发编排）"""
    task_id: str        # 异步任务标识
    poll_url: str       # 轮询端点


class SkillsCompactResponse(BaseModel):
    """_b: 结构化技能（供 pk SmSeam 升级消费）"""
    key: str = Field(..., description="技能 key")
    name: Optional[str] = Field(None, description="按 lang 解析后的技能名称")
    content: str = Field("", description="按 lang 解析后的技能内容")
    tags: Optional[str] = Field(None, description="技能标签")


class QueryResponse(BaseModel):
    """查询响应模型"""
    primary_prompt: str = Field(..., description="主要推荐的Prompt")
    candidates: List[str] = Field(default_factory=list, description="候选Prompt列表")
    matched_tags: List[str] = Field(default_factory=list, description="匹配到的标签")
    matched_skills_tags: List[str] = Field(default_factory=list, description="二级匹配到的Skills标签")
    subtype: Optional[str] = Field(None, description="匹配到的subtype")
    user_ask: str = Field(..., description="原始用户意图")
    category: str = Field(..., description="匹配到的类别")
    compose_info: Optional[ComposeInfo] = Field(None, description="多模态整合信息")
    assets: List[AssetResponse] = Field(default_factory=list, description="匹配的Assets资源")
    tools: List[ToolCompactResponse] = Field(default_factory=list, description="匹配的工具资源")
    tool_tasks: Optional[List[ToolTaskRef]] = Field(None, description="_a: 异步工具引用（默认 None，仅表达异步属性）")
    skills: List[SkillsCompactResponse] = Field(default_factory=list, description="_b: 结构化技能（pk SmSeam 消费）")


class TagBase(BaseModel):
    """标签基础模型"""
    name: str = Field(..., min_length=1, max_length=50, description="标签名")
    description: Optional[str] = Field(None, max_length=200, description="标签描述")
    category: str = Field(..., description="所属大类：role_play/tool/multimodal")
    subcategory: Optional[str] = Field(None, max_length=50, description="子类型")
    synonyms: Optional[str] = Field(None, max_length=200, description="逗号分隔的同义词")


class TagCreate(TagBase):
    """创建标签请求"""
    pass


class TagUpdate(BaseModel):
    """更新标签请求"""
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    description: Optional[str] = Field(None, max_length=200)
    category: Optional[str] = None
    subcategory: Optional[str] = Field(None, max_length=50)
    synonyms: Optional[str] = Field(None, max_length=200)
    is_active: Optional[int] = Field(None, ge=0, le=1)


class TagResponse(TagBase):
    """标签响应模型"""
    id: int
    is_active: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PromptBase(BaseModel):
    """Prompt基础模型"""
    tag: str = Field(..., min_length=1, description="逗号分隔的标签")
    subtypes: Optional[str] = Field(None, max_length=100, description="子类型")
    skills_tags: Optional[str] = Field(None, description="Skills标签，JSON数组格式")
    name: Optional[str] = Field(None, max_length=100, description="名称（兜底语言）")
    name_lang: Optional[str] = Field(None, max_length=500, description="_b: 语言→内容完整字典")
    described: Optional[str] = Field(None, max_length=500, description="简介（兜底语言）")
    described_lang: Optional[str] = Field(None, max_length=1000, description="_b: 语言→内容完整字典")
    prompt: str = Field(..., min_length=1, description="提示词正文（兜底语言）")
    prompt_lang: Optional[str] = Field(None, description="_b: 语言→内容完整字典")
    user_ask: Optional[str] = Field(None, max_length=500, description="使用示例（兜底语言）")
    user_ask_lang: Optional[str] = Field(None, max_length=1000, description="_b: 语言→内容完整字典")


class PromptCreate(PromptBase):
    """创建Prompt请求"""
    weight: float = Field(1.0, ge=0, description="权重")
    is_fallback: int = Field(0, ge=0, le=1, description="是否为兜底Prompt")


class PromptUpdate(BaseModel):
    """更新Prompt请求"""
    tag: Optional[str] = Field(None, min_length=1)
    subtypes: Optional[str] = Field(None, max_length=100)
    skills_tags: Optional[str] = Field(None, description="Skills标签，JSON数组格式")
    name: Optional[str] = Field(None, max_length=100)
    name_lang: Optional[str] = Field(None, max_length=500)
    described: Optional[str] = Field(None, max_length=500)
    described_lang: Optional[str] = Field(None, max_length=1000)
    prompt: Optional[str] = Field(None, min_length=1)
    prompt_lang: Optional[str] = None
    user_ask: Optional[str] = Field(None, max_length=500)
    user_ask_lang: Optional[str] = Field(None, max_length=1000)
    weight: Optional[float] = Field(None, ge=0)
    is_fallback: Optional[int] = Field(None, ge=0, le=1)
    expected_version: Optional[int] = Field(None, description="期望版本号，用于乐观锁")


class PromptResponse(PromptBase):
    """Prompt响应模型"""
    id: int
    type: str
    weight: float
    version: int
    is_fallback: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PromptListResponse(BaseModel):
    """Prompt列表响应"""
    items: List[PromptResponse]
    total: int
    page: int
    page_size: int


class ErrorResponse(BaseModel):
    """错误响应模型"""
    error: str
    detail: Optional[str] = None
    code: Optional[str] = None


# 工具相关模型
class ToolType(str, Enum):
    """工具类型枚举"""
    TOOL = "tool"


class ToolSubtype(str, Enum):
    """工具子类型枚举"""
    TEXTCLI = "textcli"
    MCP = "mcp"
    API = "api"
    SDK = "sdk"


class ToolResponse(BaseModel):
    """工具响应模型"""
    id: int
    name: str
    name_lang: Optional[str] = Field(None, description="_b: 语言→内容完整字典（DB *_lang 列原样）")
    type: str
    subtype: str
    description: Optional[str] = None
    description_lang: Optional[str] = Field(None, description="_b: 语言→内容完整字典（DB *_lang 列原样）")
    lang_type: Optional[str] = Field(None, description="_b: 分号分隔语种声明（如 zh）")
    definition: dict
    examples: Optional[List[str]] = None
    tags: List[str] = Field(default_factory=list, description="标签列表")
    weight: float = 1.0
    version: int = 1
    is_active: int = 1
    usage: Optional[str] = Field(None, description="V0.1.2: domain;action 规范工具标识")
    endpoint_alias: Optional[str] = Field(None, description="_a: 逻辑端点名（tc_endpoints.alias，可选路由增强）")
    estimated_time: Optional[str] = Field(None, description="_a: 耗时预估（可选，缺失静默跳过）")
    is_async: bool = Field(False, description="_a: 异步属性标记（tc_directives.is_async）")
    score: float = Field(0.0, description="匹配得分（Jaccard）")
    created_at: datetime
    updated_at: datetime


class ToolCreate(BaseModel):
    """创建工具请求"""
    name: str = Field(..., min_length=1, max_length=100, description="工具名称")
    name_lang: Optional[str] = Field(None, max_length=500, description="_b: 语言→内容完整字典（如 {\"zh\":\"中文名\"}）")
    subtype: ToolSubtype = Field(..., description="子类型：textcli/mcp/api/sdk")
    description: Optional[str] = Field(None, max_length=500, description="英文描述")
    description_lang: Optional[str] = Field(None, max_length=1000, description="_b: 语言→内容完整字典")
    definition: dict = Field(..., description="工具定义")
    examples: Optional[List[str]] = Field(None, description="使用示例")
    tags: List[str] = Field(..., min_length=1, description="标签列表")
    weight: float = Field(1.0, ge=0, description="权重")


class ToolUpdate(BaseModel):
    """更新工具请求"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    name_lang: Optional[str] = Field(None, max_length=500, description="_b: 语言→内容完整字典")
    subtype: Optional[ToolSubtype] = None
    description: Optional[str] = Field(None, max_length=500)
    description_lang: Optional[str] = Field(None, max_length=1000, description="_b: 语言→内容完整字典")
    definition: Optional[dict] = None
    examples: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    weight: Optional[float] = Field(None, ge=0)
    is_active: Optional[int] = Field(None, ge=0, le=1)
    expected_version: Optional[int] = Field(None, description="期望版本号，用于乐观锁")


class ToolListResponse(BaseModel):
    """工具列表响应"""
    items: List[ToolResponse]
    total: int
    page: int
    page_size: int


# ========== SkillsPrompt 模型 ==========

class SkillsPromptBase(BaseModel):
    """SkillsPrompt基础模型"""
    key: str = Field(..., min_length=1, max_length=100, description="Skill唯一标识")
    name_lang: Optional[str] = Field(None, max_length=500, description="_b: 语言→内容完整字典")
    name_en: Optional[str] = Field(None, max_length=100, description="兜底名称（英文）")
    content: str = Field(..., min_length=1, description="Skill内容（兜底语言）")
    content_lang: Optional[str] = Field(None, description="_b: 语言→内容完整字典")
    applicable_subtypes: Optional[str] = Field(None, description="适用的PromptSubtype，逗号分隔")
    tags: Optional[str] = Field(None, max_length=200, description="标签，逗号分隔")


class SkillsPromptCreate(SkillsPromptBase):
    """创建SkillsPrompt请求"""
    weight: float = Field(1.0, ge=0, description="权重")


class SkillsPromptUpdate(BaseModel):
    """更新SkillsPrompt请求"""
    key: Optional[str] = Field(None, min_length=1, max_length=100)
    name_lang: Optional[str] = Field(None, max_length=500)
    name_en: Optional[str] = Field(None, max_length=100)
    content: Optional[str] = Field(None, min_length=1)
    content_lang: Optional[str] = None
    applicable_subtypes: Optional[str] = None
    tags: Optional[str] = Field(None, max_length=200)
    weight: Optional[float] = Field(None, ge=0)
    is_active: Optional[int] = Field(None, ge=0, le=1)
    expected_version: Optional[int] = Field(None, description="期望版本号，用于乐观锁")


class SkillsPromptResponse(SkillsPromptBase):
    """SkillsPrompt响应模型"""
    id: int
    weight: float = 1.0
    version: int = 1
    is_active: int = 1
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SkillsPromptListResponse(BaseModel):
    """SkillsPrompt列表响应"""
    items: List[SkillsPromptResponse]
    total: int
    page: int
    page_size: int


# ========== Job 模型 ==========

class JobStepRecord(BaseModel):
    """Job步骤记录"""
    step: int = Field(..., description="步骤序号")
    query: Optional[str] = Field(None, description="查询内容")
    result: Optional[str] = Field(None, description="步骤结果")
    matched_tags: List[str] = Field(default_factory=list, description="匹配到的标签")
    created_at: Optional[str] = Field(None, description="步骤创建时间")


class JobResponse(BaseModel):
    """Job响应模型"""
    id: str = Field(..., description="Job ID (sg-... 或 sm-...)")
    source_type: str = Field(..., description="来源类型：gateway / strata-match")
    status: str = Field(..., description="状态：active / closed")
    user_ask: Optional[str] = Field(None, description="用户原始意图")
    total_steps: int = Field(0, description="总步骤数")
    step_history: List[JobStepRecord] = Field(default_factory=list, description="步骤历史")
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class JobListResponse(BaseModel):
    """Job列表响应"""
    items: List[JobResponse]
    total: int
    page: int
    page_size: int
