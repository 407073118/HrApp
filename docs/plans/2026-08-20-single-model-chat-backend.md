# 单模型 Chat 后端 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 先用一个数据库配置的 OpenAI-compatible 模型跑通后端 Chat，同时把模型和执行能力边界设计成可扩展到多模型与 DeepSeek Harness。

**Architecture:** 新增独立 `model_configs` 领域表和管理 API，API Key 使用服务端主密钥加密后落库、响应永不回传明文。Chat Session 固定绑定一个模型配置；未显式选择时使用唯一默认模型。第一阶段只实现 Direct Chat 流式 Provider，保留现有 RAG、引用、审计和 SSE；Tools 只落能力契约，不实现 Agent 多轮执行循环。

**Tech Stack:** FastAPI、Pydantic、异步 SQLAlchemy、Alembic、PostgreSQL/SQLite、cryptography/Fernet、OpenAI-compatible Chat Completions、Pytest。

**MyClaw reference:** 借鉴 `ModelProfile(provider/baseUrl/apiKey/model/capabilities)`、`ModelCallOptions(messages/tools/onDelta)`、OpenAI Function Tool Schema 与“模型→工具→结果→模型”的分层，但不复制其桌面文件/Shell工具与复杂 Agent Loop。

---

### Task 1: 模型配置数据库与加密

**Files:**
- Create: `backend/app/modules/models/models.py`
- Create: `backend/app/modules/models/schemas.py`
- Create: `backend/app/modules/models/credentials.py`
- Create: `backend/app/modules/models/service.py`
- Create: `backend/tests/models/test_model_config_service.py`
- Create: `backend/alembic/versions/*_add_model_configs.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/db/models.py`
- Modify: `backend/pyproject.toml`

1. 先写失败测试：API Key 加密落库、响应脱敏、单一默认模型、停用默认模型保护。
2. 运行目标测试确认红灯。
3. 实现最小模型、加密器和服务。
4. 运行测试、迁移 upgrade/downgrade/check。

### Task 2: 模型管理与可用模型 API

**Files:**
- Create: `backend/app/modules/models/router.py`
- Create: `backend/tests/models/test_model_config_api.py`
- Modify: `backend/app/api/router.py`
- Modify: `backend/app/bootstrap.py`

1. 先写失败 API 测试：管理员 CRUD、普通用户禁止管理、Chat 用户只看到启用模型、密钥不出响应。
2. 实现 `/api/v1/admin/models` 与 `/api/v1/chat/models`。
3. 增加 `model:manage` 权限并保持 RBAC 幂等同步。
4. 跑模型 API 和全量权限测试。

### Task 3: Session 绑定默认模型

**Files:**
- Modify: `backend/app/modules/chat/models.py`
- Modify: `backend/app/modules/chat/schemas.py`
- Modify: `backend/app/modules/chat/service.py`
- Modify: `backend/tests/chat/test_chat_api.py`
- Modify: `backend/tests/chat/conftest.py`

1. 先写失败测试：创建会话自动绑定默认模型、可显式选择启用模型、禁用/不存在模型被拒绝。
2. 增加 `model_config_id` 外键和会话响应字段。
3. 保持已有历史会话 nullable 兼容。
4. 跑 Chat 会话测试。

### Task 4: OpenAI-compatible Direct Chat Provider

**Files:**
- Modify: `backend/app/modules/chat/providers.py`
- Modify: `backend/app/modules/chat/router.py`
- Modify: `backend/app/modules/chat/service.py`
- Modify: `backend/tests/chat/test_chat_api.py`
- Modify: `backend/tests/chat/test_chat_provider.py`

1. 先写失败测试：从加密模型配置构造 client、base URL/model 正确、流式 delta 正确、Thinking/Tool能力字段进入模型元数据。
2. 实现 `OpenAICompatibleChatProvider`，使用 Chat Completions SSE。
3. 生产路径从 Session 的模型配置解析 Provider；测试仍允许依赖注入假 Provider。
4. 保留旧环境变量 Provider 作为无配置迁移兜底，数据库默认模型优先。

### Task 5: 配置、文档与验证

**Files:**
- Modify: `backend/.env.example`
- Modify: `backend/README.md`

1. 文档化 API Key 加密、首个模型创建、DeepSeek 示例、Tools/Harness 后续边界。
2. 跑 Pytest、Ruff、格式、Mypy、Bandit、Alembic 往返迁移。
3. 通过本地假 OpenAI-compatible 服务完成一次真实 SSE Chat 联调，不要求真实 DeepSeek Key。
4. 代码审查后合并，不纳入主工作区已有手机端改动。
