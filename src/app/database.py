"""
数据库模块
SQLite数据库连接和初始化
"""

import aiosqlite
from pathlib import Path
from typing import Optional

import structlog

from app.config import settings, SRC_DIR

logger = structlog.get_logger()

# 数据库连接池
_db_connection: Optional[aiosqlite.Connection] = None


async def get_db() -> aiosqlite.Connection:
    """获取数据库连接"""
    global _db_connection
    if _db_connection is None:
        db_path = SRC_DIR / settings.database.path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        
        _db_connection = await aiosqlite.connect(str(db_path))
        _db_connection.row_factory = aiosqlite.Row
        
        # 启用WAL模式
        if settings.database.wal_mode:
            await _db_connection.execute("PRAGMA journal_mode=WAL")
        
        # 启用外键约束
        await _db_connection.execute("PRAGMA foreign_keys=ON")
    
    return _db_connection


async def close_db():
    """关闭数据库连接"""
    global _db_connection
    if _db_connection:
        await _db_connection.close()
        _db_connection = None


async def _add_column_if_not_exists(db, table: str, column: str, col_type: str):
    """安全添加列（如果不存在）"""
    try:
        cursor = await db.execute(f"SELECT {column} FROM {table} LIMIT 1")
        await cursor.fetchone()
    except Exception:
        await db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
        logger.info(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")


async def init_db():
    """初始化数据库表结构"""
    db = await get_db()
    
    # 创建标签表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT,
            category TEXT NOT NULL,
            subcategory TEXT,
            synonyms TEXT,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 创建专家扮演类Prompt表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS prompts_role_play (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL DEFAULT 'role_play',
            tag TEXT NOT NULL,
            subtypes TEXT,
            name TEXT,
            name_cn TEXT,
            described TEXT,
            described_cn TEXT,
            prompt TEXT NOT NULL,
            prompt_cn TEXT,
            user_ask TEXT,
            user_ask_cn TEXT,
            weight REAL DEFAULT 1.0,
            version INTEGER DEFAULT 1,
            is_fallback INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(type, id)
        )
    """)
    
    # 创建模仿工具类Prompt表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS prompts_tool (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL DEFAULT 'tool',
            tag TEXT NOT NULL,
            subtypes TEXT,
            name TEXT,
            name_cn TEXT,
            described TEXT,
            described_cn TEXT,
            prompt TEXT NOT NULL,
            prompt_cn TEXT,
            user_ask TEXT,
            user_ask_cn TEXT,
            weight REAL DEFAULT 1.0,
            version INTEGER DEFAULT 1,
            is_fallback INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(type, id)
        )
    """)
    
    # 创建多模态生成类Prompt表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS prompts_multimodal (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL DEFAULT 'multimodal',
            tag TEXT NOT NULL,
            subtypes TEXT,
            name TEXT,
            name_cn TEXT,
            described TEXT,
            described_cn TEXT,
            prompt TEXT NOT NULL,
            prompt_cn TEXT,
            user_ask TEXT,
            user_ask_cn TEXT,
            weight REAL DEFAULT 1.0,
            version INTEGER DEFAULT 1,
            is_fallback INTEGER DEFAULT 0,
            is_template INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(type, id)
        )
    """)
    
    # 创建Assets资源表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS assets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            name_cn TEXT,
            type TEXT NOT NULL DEFAULT 'assets',
            subtype TEXT NOT NULL,
            described TEXT,
            described_cn TEXT,
            tags TEXT,
            url TEXT NOT NULL,
            icon TEXT,
            metadata TEXT,
            weight REAL DEFAULT 1.0,
            version INTEGER DEFAULT 1,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 创建统一视图（含 skills_tags）
    await db.execute("""
        CREATE VIEW IF NOT EXISTS prompts_all AS
        SELECT 'role_play' AS type, id, tag, subtypes, skills_tags, name, name_cn, 
               described, described_cn, prompt, prompt_cn, user_ask, user_ask_cn, 
               weight, version, is_fallback, created_at, updated_at
        FROM prompts_role_play
        UNION ALL
        SELECT 'tool', id, tag, subtypes, skills_tags, name, name_cn, 
               described, described_cn, prompt, prompt_cn, user_ask, user_ask_cn, 
               weight, version, is_fallback, created_at, updated_at
        FROM prompts_tool
        UNION ALL
        SELECT 'multimodal', id, tag, subtypes, skills_tags, name, name_cn, 
               described, described_cn, prompt, prompt_cn, user_ask, user_ask_cn, 
               weight, version, is_fallback, created_at, updated_at
        FROM prompts_multimodal
    """)
    
    # 创建 SkillsPrompt 表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS skills_prompt (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT NOT NULL UNIQUE,
            name_cn TEXT,
            name_en TEXT,
            content TEXT NOT NULL,
            applicable_subtypes TEXT,
            tags TEXT,
            weight REAL DEFAULT 1.0,
            version INTEGER DEFAULT 1,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 创建 Job 表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            source_type TEXT NOT NULL DEFAULT 'strata-match',
            status TEXT NOT NULL DEFAULT 'active',
            user_ask TEXT,
            total_steps INTEGER DEFAULT 0,
            step_history TEXT DEFAULT '[]',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 为 Prompt 表添加 skills_tags 列（ALTER TABLE 向前兼容）
    await _add_column_if_not_exists(db, "prompts_role_play", "skills_tags", "TEXT")
    await _add_column_if_not_exists(db, "prompts_tool", "skills_tags", "TEXT")
    await _add_column_if_not_exists(db, "prompts_multimodal", "skills_tags", "TEXT")

    # v0_1_1: 三张 prompts 表各新增 7 个字段
    _prompt_new_cols = {
        "content_cn": "TEXT",
        "description": "TEXT",
        "description_cn": "TEXT",
        "display_name": "TEXT",
        "profession": "TEXT",
        "review_status": "TEXT NOT NULL DEFAULT 'human_verified'",
        "content_chars": "INTEGER NOT NULL DEFAULT 0",
    }
    for table in ("prompts_role_play", "prompts_tool", "prompts_multimodal"):
        for col, col_type in _prompt_new_cols.items():
            await _add_column_if_not_exists(db, table, col, col_type)

    # v0_1_1: skills_prompt 表新增 3 个字段
    await _add_column_if_not_exists(db, "skills_prompt", "content_cn", "TEXT")
    await _add_column_if_not_exists(db, "skills_prompt", "review_status", "TEXT NOT NULL DEFAULT 'human_verified'")
    await _add_column_if_not_exists(db, "skills_prompt", "content_chars", "INTEGER NOT NULL DEFAULT 0")

    # v0_1_1: 新增 4 张表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            enabled BOOLEAN DEFAULT true,
            display_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await db.execute("""
        CREATE TABLE IF NOT EXISTS user_memories (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            content TEXT NOT NULL,
            tags TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await db.execute("CREATE INDEX IF NOT EXISTS idx_user_memories_user_id ON user_memories(user_id)")
    await db.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id TEXT PRIMARY KEY,
            prompt_id INTEGER,
            skills_used TEXT,
            task_success BOOLEAN,
            session_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await db.execute("""
        CREATE TABLE IF NOT EXISTS ingestion_jobs (
            id TEXT PRIMARY KEY,
            filename TEXT,
            total_lines INTEGER DEFAULT 0,
            imported INTEGER DEFAULT 0,
            failed INTEGER DEFAULT 0,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 创建索引
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tags_category ON tags(category)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tags_is_active ON tags(is_active)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_role_play_tag ON prompts_role_play(tag)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_role_play_weight ON prompts_role_play(weight)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_role_play_is_fallback ON prompts_role_play(is_fallback)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tool_tag ON prompts_tool(tag)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tool_weight ON prompts_tool(weight)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tool_is_fallback ON prompts_tool(is_fallback)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_multimodal_tag ON prompts_multimodal(tag)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_multimodal_weight ON prompts_multimodal(weight)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_multimodal_is_fallback ON prompts_multimodal(is_fallback)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_multimodal_is_template ON prompts_multimodal(is_template)")
    
    # 创建Assets表索引
    await db.execute("CREATE INDEX IF NOT EXISTS idx_assets_type ON assets(type)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_assets_subtype ON assets(subtype)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_assets_tags ON assets(tags)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_assets_weight ON assets(weight)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_assets_is_active ON assets(is_active)")
    
    # 创建工具表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS tools (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            name_cn TEXT,
            type TEXT NOT NULL DEFAULT 'tool',
            subtype TEXT NOT NULL,
            description TEXT,
            description_cn TEXT,
            definition TEXT NOT NULL,
            examples TEXT,
            weight REAL DEFAULT 1.0,
            version INTEGER DEFAULT 1,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 创建工具标签关联表
    await db.execute("""
        CREATE TABLE IF NOT EXISTS tool_tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tool_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (tool_id) REFERENCES tools(id),
            FOREIGN KEY (tag_id) REFERENCES tags(id),
            UNIQUE(tool_id, tag_id)
        )
    """)
    
    # 创建工具表索引
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tools_name ON tools(name)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tools_type ON tools(type)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tools_subtype ON tools(subtype)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tools_weight ON tools(weight)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tools_is_active ON tools(is_active)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tool_tags_tool_id ON tool_tags(tool_id)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tool_tags_tag_id ON tool_tags(tag_id)")

    # _a: tools 表 usage 列迁移（幂等 ALTER + textcli 工具回填 definition.command 为 usage）
    await _add_column_if_not_exists(db, "tools", "usage", "TEXT")
    cursor = await db.execute(
        "SELECT id, definition FROM tools WHERE subtype='textcli' AND usage IS NULL"
    )
    rows = await cursor.fetchall()
    for row in rows:
        try:
            import json
            definition = json.loads(row["definition"]) if row["definition"] else {}
            command = definition.get("command", "")
            # usage 契约：domain;action 纯净格式（无 AI:/指令: 前缀）
            usage = command
            for prefix in ("AI:", "指令:"):
                if usage.startswith(prefix):
                    usage = usage[len(prefix):]
                    break
            if usage:
                await db.execute(
                    "UPDATE tools SET usage = ? WHERE id = ?", (usage, row["id"])
                )
        except Exception:
            pass
    if rows:
        logger.info("tools.usage 回填完成（subtype=textcli，从 definition.command）")

    # _a B 线：tc_endpoints（凭证代理层）+ tc_directives（唯一执行绑定层）
    await db.execute("""
        CREATE TABLE IF NOT EXISTS tc_endpoints (
            id              TEXT PRIMARY KEY,
            kind            TEXT NOT NULL,      -- runtime(直连 Service) | endpoint(集成网关)
            name            TEXT NOT NULL UNIQUE, -- 唯一物理名
            alias           TEXT NOT NULL,      -- 逻辑端点别名（同一供应商多 url 行共享）
            url             TEXT NOT NULL,      -- 物理端点 URL
            service_token   TEXT DEFAULT '',    -- 预留字段，默认空（_a 休眠，不注入）
            access_token    TEXT DEFAULT '',    -- 预留字段，默认空（同上）
            st_prefix       TEXT DEFAULT '',    -- sm 内部前缀识别，不解析语义
            bind_priority   INTEGER DEFAULT 0,  -- 同名冲突绑定优先级（大者胜出）
            is_active       INTEGER DEFAULT 1,  -- 启停控制
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await db.execute("""
        CREATE TABLE IF NOT EXISTS tc_directives (
            id              TEXT PRIMARY KEY,
            domain          TEXT NOT NULL,      -- 包名即 domain 前缀（bd-map/gd-map/weather）
            action          TEXT NOT NULL,      -- 动作名
            usage           TEXT NOT NULL,      -- domain;action[,params] 规范标识（无 AI:）
            usage_zh        TEXT DEFAULT '',    -- 中文等价写法（天气;查询,<城市>）
            description     TEXT DEFAULT '',
            description_zh  TEXT DEFAULT '',
            params          TEXT DEFAULT '',    -- 参数模板
            params_desc     TEXT DEFAULT '',
            outputs         TEXT DEFAULT '',
            estimated_time  TEXT DEFAULT '',    -- 耗时预估（schema 透传，tools[] estimated_time 载体）
            is_async        INTEGER DEFAULT 0,  -- 异步属性标记（schema 提取，ToolTaskRef 数据载体）
            endpoint_alias  TEXT NOT NULL,      -- FK→tc_endpoints.alias（逻辑端点名，非物理 id/url）
            runtime         TEXT DEFAULT '',    -- 运行时标识
            is_available    INTEGER DEFAULT 1,  -- 后端不可达置 0
            last_synced_at  TIMESTAMP,
            UNIQUE(domain, action)              -- 弱统一：一动作一执行
        )
    """)
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tc_directives_alias ON tc_directives(endpoint_alias)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tc_directives_available ON tc_directives(is_available)")

    # skills_prompt 表索引
    await db.execute("CREATE INDEX IF NOT EXISTS idx_skills_prompt_key ON skills_prompt(key)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_skills_prompt_tags ON skills_prompt(tags)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_skills_prompt_is_active ON skills_prompt(is_active)")
    
    # jobs 表索引
    await db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_source_type ON jobs(source_type)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)")
    await db.execute("CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at)")

    # _b: 多语言迁移——各表新增 *_lang（字符串字典）+ lang_type（分号语种声明）列
    # 三张 prompts 表：prompt_lang / name_lang / described_lang / user_ask_lang + lang_type
    for table in ("prompts_role_play", "prompts_tool", "prompts_multimodal"):
        for col, col_type in {
            "prompt_lang": "TEXT", "name_lang": "TEXT",
            "described_lang": "TEXT", "user_ask_lang": "TEXT", "lang_type": "TEXT",
        }.items():
            await _add_column_if_not_exists(db, table, col, col_type)
    # skills_prompt：content_lang / name_lang + lang_type
    for col, col_type in {
        "content_lang": "TEXT", "name_lang": "TEXT", "lang_type": "TEXT",
    }.items():
        await _add_column_if_not_exists(db, "skills_prompt", col, col_type)
    # tools：name_lang / description_lang + lang_type
    for col, col_type in {
        "name_lang": "TEXT", "description_lang": "TEXT", "lang_type": "TEXT",
    }.items():
        await _add_column_if_not_exists(db, "tools", col, col_type)
    # assets：name_lang / described_lang + lang_type
    for col, col_type in {
        "name_lang": "TEXT", "described_lang": "TEXT", "lang_type": "TEXT",
    }.items():
        await _add_column_if_not_exists(db, "assets", col, col_type)

    # _b: 存量回填——原 _cn 非空 → *_lang 字典（json_object('zh', _cn)），lang_type='zh'（幂等：仅 *_lang IS NULL）
    for table in ("prompts_role_play", "prompts_tool", "prompts_multimodal"):
        await db.execute(f"""
            UPDATE {table}
            SET prompt_lang = CASE WHEN prompt_lang IS NULL AND prompt_cn IS NOT NULL
                                   THEN json_object('zh', prompt_cn) END,
                name_lang = CASE WHEN name_lang IS NULL AND name_cn IS NOT NULL
                                 THEN json_object('zh', name_cn) END,
                described_lang = CASE WHEN described_lang IS NULL AND described_cn IS NOT NULL
                                      THEN json_object('zh', described_cn) END,
                user_ask_lang = CASE WHEN user_ask_lang IS NULL AND user_ask_cn IS NOT NULL
                                     THEN json_object('zh', user_ask_cn) END,
                lang_type = CASE WHEN lang_type IS NULL AND prompt_cn IS NOT NULL
                                 THEN 'zh' END
            WHERE prompt_lang IS NULL AND prompt_cn IS NOT NULL
        """)
    await db.execute("""
        UPDATE skills_prompt
        SET content_lang = CASE WHEN content_lang IS NULL AND content_cn IS NOT NULL
                                THEN json_object('zh', content_cn) END,
            name_lang = CASE WHEN name_lang IS NULL AND name_cn IS NOT NULL
                             THEN json_object('zh', name_cn) END,
            lang_type = CASE WHEN lang_type IS NULL AND content_cn IS NOT NULL
                             THEN 'zh' END
        WHERE content_lang IS NULL AND content_cn IS NOT NULL
    """)
    await db.execute("""
        UPDATE tools
        SET name_lang = CASE WHEN name_lang IS NULL AND name_cn IS NOT NULL
                             THEN json_object('zh', name_cn) END,
            description_lang = CASE WHEN description_lang IS NULL AND description_cn IS NOT NULL
                                    THEN json_object('zh', description_cn) END,
            lang_type = CASE WHEN lang_type IS NULL AND name_cn IS NOT NULL
                             THEN 'zh' END
        WHERE name_lang IS NULL AND name_cn IS NOT NULL
    """)
    await db.execute("""
        UPDATE assets
        SET name_lang = CASE WHEN name_lang IS NULL AND name_cn IS NOT NULL
                             THEN json_object('zh', name_cn) END,
            described_lang = CASE WHEN described_lang IS NULL AND described_cn IS NOT NULL
                                  THEN json_object('zh', described_cn) END,
            lang_type = CASE WHEN lang_type IS NULL AND name_cn IS NOT NULL
                             THEN 'zh' END
        WHERE name_lang IS NULL AND name_cn IS NOT NULL
    """)
    logger.info("_b: 多语言列 + 存量回填完成")

    # _b: prompts_all 视图重建（含 *_lang + lang_type 新列；_cn 保留向后兼容）
    await db.execute("DROP VIEW IF EXISTS prompts_all")
    await db.execute("""
        CREATE VIEW prompts_all AS
        SELECT 'role_play' AS type, id, tag, subtypes, skills_tags, name, name_cn, name_lang,
               described, described_cn, described_lang, prompt, prompt_cn, prompt_lang,
               user_ask, user_ask_cn, user_ask_lang, lang_type,
               weight, version, is_fallback, created_at, updated_at
        FROM prompts_role_play
        UNION ALL
        SELECT 'tool', id, tag, subtypes, skills_tags, name, name_cn, name_lang,
               described, described_cn, described_lang, prompt, prompt_cn, prompt_lang,
               user_ask, user_ask_cn, user_ask_lang, lang_type,
               weight, version, is_fallback, created_at, updated_at
        FROM prompts_tool
        UNION ALL
        SELECT 'multimodal', id, tag, subtypes, skills_tags, name, name_cn, name_lang,
               described, described_cn, described_lang, prompt, prompt_cn, prompt_lang,
               user_ask, user_ask_cn, user_ask_lang, lang_type,
               weight, version, is_fallback, created_at, updated_at
        FROM prompts_multimodal
    """)
    logger.info("_b: prompts_all 视图重建完成（含 *_lang + lang_type）")

    await db.commit()
    
    # 插入初始数据
    await insert_initial_data(db)

    # _a B 线：tc 端点种子灌入（幂等，独立于初始数据——生产库已有数据也应灌入）
    await seed_tc_endpoints(db)

    # _a P4: tokens 表（统一请求 token 层——sha256 hash 过渡态 + scope 分层 + 预留列）
    await db.execute("""
        CREATE TABLE IF NOT EXISTS tokens (
            id            TEXT PRIMARY KEY,      -- token 记录 ID（非 token 本身）
            token_hash    TEXT NOT NULL,         -- sha256(token)（过渡态）
            service       TEXT NOT NULL,         -- sl | sm（结构统一，预留未来统一表/管理服务）
            scope         TEXT NOT NULL,         -- user | service | admin（权限分层）
            user_id       TEXT,                  -- 关联用户（scope=user 时）
            display_name  TEXT DEFAULT '',
            expires_at    TIMESTAMP,             -- 预留过期（未来启用，NULL=永不过期）
            revoked_at    TIMESTAMP,             -- 预留撤销（未来启用，NULL=有效）
            created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    await db.execute("CREATE INDEX IF NOT EXISTS idx_tokens_hash ON tokens(token_hash)")

    logger.info("数据库初始化完成")


async def seed_tc_endpoints(db: aiosqlite.Connection):
    """_a B 线：从 config.yaml tc.endpoints 灌入 tc_endpoints（幂等，已存在跳过）。

    管理面形态（R6）：直接改 DB / 配置种子，无管理 API——与 sl 运行时表管理 API 不对称是刻意的。
    """
    from app.config import settings

    for ep in settings.tc.endpoints:
        cursor = await db.execute("SELECT id FROM tc_endpoints WHERE name = ?", (ep.name,))
        row = await cursor.fetchone()
        if row:
            continue  # 已存在，跳过（幂等）
        import uuid
        await db.execute(
            """INSERT INTO tc_endpoints
               (id, kind, name, alias, url, bind_priority, is_active)
               VALUES (?, ?, ?, ?, ?, ?, 1)""",
            (str(uuid.uuid4()), ep.kind, ep.name, ep.alias, ep.url, ep.bind_priority),
        )
        logger.info("tc 端点种子灌入", name=ep.name, alias=ep.alias)
    await db.commit()


async def insert_initial_data(db: aiosqlite.Connection):
    """插入初始标签和兜底Prompt数据"""
    
    # 检查是否已有数据
    cursor = await db.execute("SELECT COUNT(*) FROM tags")
    count = (await cursor.fetchone())[0]
    if count > 0:
        logger.info("数据库已有数据，跳过初始化")
        return
    
    # 插入初始标签
    initial_tags = [
        # role_play类标签
        ("写作", "生成各类书面内容，如文章、邮件、报告", "role_play", None, "撰写,编写,创作"),
        ("润色", "改进现有文本的表达、语法和风格", "role_play", None, "改写,润饰,优化"),
        ("翻译", "将文本从一种语言转换为另一种语言", "role_play", None, "转换,互译"),
        ("心理医生", "提供心理支持和倾听", "role_play", None, "心理咨询,心理辅导"),
        ("面试官", "模拟技术或行为面试", "role_play", None, "面试模拟"),
        
        # tool类标签
        ("代码生成", "生成或补全代码", "tool", None, "编程,写代码"),
        ("数据分析", "处理和分析数据", "tool", None, "数据处理,统计"),
        ("摘要", "生成文本摘要", "tool", None, "总结,概括"),
        ("格式化", "格式化文本或数据", "tool", None, "排版,整理"),
        
        # multimodal类标签
        ("图像生成", "生成图像描述或提示词", "multimodal", "image", "图片生成,画图"),
        ("视频生成", "生成视频描述或提示词", "multimodal", "video", "视频制作"),
        ("风景", "自然风景相关", "multimodal", "image", "自然,山水"),
        ("人物", "人物肖像相关", "multimodal", "image", "肖像,人像"),
        ("写实", "写实风格", "multimodal", "image", "真实,逼真"),
        ("动漫", "动漫风格", "multimodal", "image", "卡通,二次元"),
        
        # assets类标签
        ("image_pose", "人体骨架图资源", "assets", "image_pose", "pose,骨架,openpose,人体姿态"),
        ("image_depth", "深度图资源", "assets", "image_depth", "depth,深度,深度图"),
        ("image_style", "风格参考图资源", "assets", "image_style", "style,风格,画风"),
        ("毕加索", "毕加索风格", "assets", "image_style", "picasso,立体主义"),
        ("梵高", "梵高风格", "assets", "image_style", "vangogh,星空"),
        ("standing", "站立姿势", "assets", "image_pose", "stand,站立"),
        ("sitting", "坐姿", "assets", "image_pose", "sit,坐"),
        
        # 工具类标签（用于工具匹配）
        ("数学", "数学计算相关", "tool", None, "计算,数学运算,算术"),
        ("时间", "日期时间相关", "tool", None, "日期,时间,时钟"),
    ]
    
    await db.executemany("""
        INSERT INTO tags (name, description, category, subcategory, synonyms)
        VALUES (?, ?, ?, ?, ?)
    """, initial_tags)
    
    # 插入兜底Prompt - role_play
    # _b: name_lang/described_lang/prompt_lang/user_ask_lang 存字符串字典（json_object('zh', 中文)），lang_type='zh'
    await db.execute("""
        INSERT INTO prompts_role_play 
        (type, tag, subtypes, name, name_cn, name_lang, described, described_cn, described_lang,
         prompt, prompt_cn, prompt_lang, user_ask, user_ask_cn, user_ask_lang, lang_type, weight, is_fallback)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        "role_play", "通用", None,
        "General Assistant", "通用助手", '{"zh":"通用助手"}',
        "A helpful general assistant", "通用助手", '{"zh":"通用助手"}',
        "You are a helpful assistant. Answer the user's request professionally and accurately.",
        "你是一个有用的助手。专业且准确地回答用户的请求。",
        '{"zh":"你是一个有用的助手。专业且准确地回答用户的请求。"}',
        "Help me with my request", "帮我处理我的请求", '{"zh":"帮我处理我的请求"}',
        "zh", 0.1, 1
    ))
    
    # 插入兜底Prompt - tool
    await db.execute("""
        INSERT INTO prompts_tool 
        (type, tag, subtypes, name, name_cn, name_lang, described, described_cn, described_lang,
         prompt, prompt_cn, prompt_lang, user_ask, user_ask_cn, user_ask_lang, lang_type, weight, is_fallback)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        "tool", "通用", None,
        "General Tool", "通用工具", '{"zh":"通用工具"}',
        "A versatile AI tool", "多功能AI工具", '{"zh":"多功能AI工具"}',
        "You are a versatile AI tool. Execute the given task accurately and efficiently.",
        "你是一个多功能AI工具。准确高效地执行给定任务。",
        '{"zh":"你是一个多功能AI工具。准确高效地执行给定任务。"}',
        "Execute my task", "执行我的任务", '{"zh":"执行我的任务"}',
        "zh", 0.1, 1
    ))
    
    # 插入兜底Prompt - multimodal
    await db.execute("""
        INSERT INTO prompts_multimodal 
        (type, tag, subtypes, name, name_cn, name_lang, described, described_cn, described_lang,
         prompt, prompt_cn, prompt_lang, user_ask, user_ask_cn, user_ask_lang, lang_type, weight, is_fallback, is_template)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        "multimodal", "通用", None,
        "General Image Prompt Generator", "通用图像提示词生成器", '{"zh":"通用图像提示词生成器"}',
        "A general image prompt generator", "通用图像提示词生成器", '{"zh":"通用图像提示词生成器"}',
        "Generate an image prompt based on the description: {{user_ask}}",
        "根据描述生成图像提示词：{{user_ask}}",
        '{"zh":"根据描述生成图像提示词：{{user_ask}}"}',
        "Generate an image", "生成一张图片", '{"zh":"生成一张图片"}',
        "zh", 0.1, 1, 1
    ))
    
    await db.commit()
    logger.info("初始数据插入完成")
    
    # 插入Assets初始数据（占位符）
    await insert_initial_assets(db)


async def insert_initial_assets(db: aiosqlite.Connection):
    """插入Assets初始数据（占位符）"""
    
    # 检查是否已有Assets数据
    cursor = await db.execute("SELECT COUNT(*) FROM assets")
    count = (await cursor.fetchone())[0]
    if count > 0:
        logger.info("Assets数据已存在，跳过初始化")
        return
    
    # 插入Assets初始数据
    initial_assets = [
        # image_pose 类型
        ("standing_pose", "站立姿势", "assets", "image_pose",
         "OpenPose人体站立姿势骨架图", "OpenPose人体站立姿势骨架图",
         "pose,standing,站立,openpose",
         "https://placeholder.example.com/pose/standing.json",
         "https://placeholder.example.com/pose/standing_thumb.png",
         '{"format": "openpose_json", "keypoints": 18}', 1.0),
        
        ("sitting_pose", "坐姿", "assets", "image_pose",
         "OpenPose人体坐姿骨架图", "OpenPose人体坐姿骨架图",
         "pose,sitting,坐姿,openpose",
         "https://placeholder.example.com/pose/sitting.json",
         "https://placeholder.example.com/pose/sitting_thumb.png",
         '{"format": "openpose_json", "keypoints": 18}', 1.0),
        
        # image_depth 类型
        ("indoor_depth", "室内深度图", "assets", "image_depth",
         "室内场景深度图", "室内场景深度图",
         "depth,indoor,室内",
         "https://placeholder.example.com/depth/indoor.png",
         "https://placeholder.example.com/depth/indoor_thumb.png",
         '{"format": "png", "resolution": "512x512"}', 1.0),
        
        ("outdoor_depth", "室外深度图", "assets", "image_depth",
         "室外场景深度图", "室外场景深度图",
         "depth,outdoor,室外",
         "https://placeholder.example.com/depth/outdoor.png",
         "https://placeholder.example.com/depth/outdoor_thumb.png",
         '{"format": "png", "resolution": "512x512"}', 1.0),
        
        # image_style 类型
        ("picasso_style", "毕加索风格", "assets", "image_style",
         "毕加索立体主义风格参考图", "毕加索立体主义风格参考图",
         "毕加索,picasso,立体主义,style",
         "https://placeholder.example.com/style/picasso.png",
         "https://placeholder.example.com/style/picasso_thumb.png",
         '{"artist": "Pablo Picasso", "movement": "Cubism"}', 1.0),
        
        ("vangogh_style", "梵高风格", "assets", "image_style",
         "梵高后印象派风格参考图", "梵高后印象派风格参考图",
         "梵高,vangogh,后印象派,style",
         "https://placeholder.example.com/style/vangogh.png",
         "https://placeholder.example.com/style/vangogh_thumb.png",
         '{"artist": "Vincent van Gogh", "movement": "Post-Impressionism"}', 1.0),
    ]
    
    await db.executemany("""
        INSERT INTO assets (name, name_cn, type, subtype, described, described_cn, tags, url, icon, metadata, weight)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, initial_assets)
    
    await db.commit()
    logger.info("Assets初始数据插入完成")
    
    # 插入工具初始数据
    await insert_initial_tools(db)


async def insert_initial_tools(db: aiosqlite.Connection):
    """插入工具初始数据"""
    
    # 检查是否已有工具数据
    cursor = await db.execute("SELECT COUNT(*) FROM tools")
    count = (await cursor.fetchone())[0]
    if count > 0:
        logger.info("工具数据已存在，跳过初始化")
        return
    
    # 插入textcli工具初始数据
    initial_tools = [
        # 数学计算工具
        ("tc_math_eval", "数学计算", "tool", "textcli",
         "计算数学表达式", "计算数学表达式",
         '{"command": "AI:tc-math;eval,{expression}"}',
         '["计算圆的面积：pi*5**2", "计算百分比：150*0.2", "求平方根：sqrt(144)"]',
         1.0),
        
        # 时间工具
        ("tc_datetime_now", "获取当前时间", "tool", "textcli",
         "获取当前日期和时间", "获取当前日期和时间",
         '{"command": "AI:tc-datetime;now"}',
         '["获取当前时间", "现在几点了"]',
         1.0),
        
        ("tc_datetime_format", "时间格式化", "tool", "textcli",
         "格式化时间字符串", "格式化时间字符串",
         '{"command": "AI:tc-datetime;format,{time},{format}"}',
         '["格式化为年月日：2024-01-01,%Y年%m月%d日", "转换为时间戳"]',
         1.0),
    ]
    
    await db.executemany("""
        INSERT INTO tools (name, name_cn, type, subtype, description, description_cn, definition, examples, weight)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, initial_tools)
    
    # 获取工具和标签ID，建立关联
    # 获取数学计算工具ID
    cursor = await db.execute("SELECT id FROM tools WHERE name = 'tc_math_eval'")
    math_tool_id = (await cursor.fetchone())[0]
    
    # 获取时间工具ID
    cursor = await db.execute("SELECT id FROM tools WHERE name = 'tc_datetime_now'")
    time_tool_id = (await cursor.fetchone())[0]
    
    cursor = await db.execute("SELECT id FROM tools WHERE name = 'tc_datetime_format'")
    time_format_tool_id = (await cursor.fetchone())[0]
    
    # 获取标签ID
    cursor = await db.execute("SELECT id FROM tags WHERE name = '数学' AND category = 'tool'")
    math_tag_id = (await cursor.fetchone())[0]
    
    cursor = await db.execute("SELECT id FROM tags WHERE name = '时间' AND category = 'tool'")
    time_tag_id = (await cursor.fetchone())[0]
    
    # 建立工具标签关联
    tool_tag_relations = [
        (math_tool_id, math_tag_id),
        (time_tool_id, time_tag_id),
        (time_format_tool_id, time_tag_id),
    ]
    
    await db.executemany("""
        INSERT INTO tool_tags (tool_id, tag_id)
        VALUES (?, ?)
    """, tool_tag_relations)
    
    await db.commit()
    logger.info("工具初始数据插入完成")
