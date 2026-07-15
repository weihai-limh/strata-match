# CHANGELOG

## [0.1.1] - 2026-07

### 新增
- 自动摄取管道（JSONL 预处理 + 管理页面上传，UPSERT 入库）
- 用户认证系统（`sm-{uuid}` + 联动注册）
- 持久化用户记忆（memories 表 + 查询 API）
- 质量反馈记录（feedback 表，recording phase）

### 变更
- 数据库 schema 迁移：新增 users / memories / feedback 表

## [0.1] - 2026-06

### 新增
- 初始版本：分层策略匹配引擎
- skills-tags 二级匹配（一级标签 + 二级 LLM 精选）
- 四种资源管理（Prompt / skills_prompt / Tools / Assets）
- `POST /api/v1/query` 统一查询入口
- 管理面板（Prompt/Tool/Asset/User CRUD）
- subtype 分类 + Job 协同
