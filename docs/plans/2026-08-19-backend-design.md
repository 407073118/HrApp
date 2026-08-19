# 合润移动投研后端设计

## 目标与边界

后端采用 Python 3.12 + FastAPI 的模块化单体架构，为合润移动端提供用户认证、细粒度权限、今日时间线、盘前早报、研报、文件解析、全文与向量检索、Chat 流式回答、审计和运维接口。第一阶段不拆微服务，但将耗时任务设计为独立 Worker 入口，后续可按模块平滑拆分。

## 架构

```text
React Native App
      ↓ HTTPS / SSE
FastAPI API
 ├─ Auth / RBAC
 ├─ Timeline / Briefs / Reports
 ├─ Documents / Search / RAG
 ├─ Chat Sessions / Streaming
 ├─ Audit / Rate Limit / Request ID
 └─ Admin Publish Workflow
      ↓
PostgreSQL + pgvector
Object Storage / NAS
Redis（可选缓存与限流）
OpenAI Responses API（可替换 Provider）
```

## 核心原则

- 手机端只持有短时访问令牌，不保存模型或数据供应商密钥。
- 早报与研报使用结构化 JSON 作为正式展示数据，原始 HTML/PDF 作为可审计附件保留。
- 所有查询先执行角色、密级与文档级权限过滤，再进入全文或向量检索。
- Chat 返回正文的同时必须返回引用的文档、章节和片段 ID。
- 自动生成内容经过 `draft → reviewing → published → archived` 发布流程。
- API、Worker、数据库迁移和测试使用同一领域模型，不复制业务规则。
- 关键模块、公共函数、复杂条件和安全边界使用中文 Docstring 与中文注释。

## 技术栈

- FastAPI / Uvicorn
- Pydantic Settings
- SQLAlchemy 2.x Async / Alembic
- PostgreSQL / asyncpg / pgvector
- SQLite + aiosqlite（快速自动化测试）
- PyJWT / pwdlib[argon2]
- OpenAI Python SDK（Responses API，`store=False`）
- BeautifulSoup / pypdf（HTML 与 PDF 文本提取）
- Redis（可选限流与缓存，缺失时使用进程内降级实现）
- Pytest / pytest-asyncio / HTTPX
- Ruff / MyPy / Bandit

## 模块

- `core`：配置、日志、错误、请求 ID、安全头、限流、加密与令牌。
- `db`：异步数据库、模型基类、会话、初始化和迁移。
- `auth`：用户、角色、权限、登录、刷新、注销和当前用户。
- `timeline`：按交易日组织盘前、竞价、盘中和收盘内容。
- `briefs`：早报版本、结构化正文、审核和发布。
- `reports`：研报元数据、正文、密级、标签、上传与检索。
- `documents`：文件解析、切片、向量和来源信息。
- `chat`：会话、消息、RAG、引用和 SSE。
- `audit`：敏感操作与访问留痕。

## 数据与安全

访问令牌短时有效，刷新令牌只保存哈希并支持单设备撤销。权限采用角色权限与资源密级双重判断。审计日志记录用户、动作、资源、请求 ID、结果、IP、模型和引用文档，不默认记录完整敏感 Prompt。生产环境强制 HTTPS、可信代理、严格 CORS、非 root 运行、数据库备份和密钥管理。

## 部署

同时提供 Docker Compose 与非容器 systemd 两套入口。Docker 主要封装 API 与 Worker；PostgreSQL 可运行于 Compose，也可切换到独立数据库。生产配置与开发配置分离，镜像固定依赖、非 root 用户、健康检查和优雅关闭。
