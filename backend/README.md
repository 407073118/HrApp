# 合润移动投研后端

合润内部 iPhone / Android 移动投研平台的 Python 后端。服务基于 FastAPI 与异步 SQLAlchemy，开发默认使用 SQLite，生产使用 PostgreSQL + pgvector；Redis 只承担限流计数，不存业务主数据；数据库中的默认模型配置负责 Chat 流式回答。

## 已实现能力

- 内部账号、Argon2 密码哈希、JWT 访问令牌、刷新令牌轮换与重放检测。
- RBAC 角色权限和 `10 / 20 / 30` 三级数据密级。
- 移动首页一次聚合今日早报、时间线、重点研报和真实未读数。
- 时间线可直接链接早报、研报、文档或外部信息源。
- 早报 `草稿 -> 审核 -> 发布 -> 归档` 状态流、版本号和结构化正文。
- 管理后台专用 HTML 日报导入：自动解析标题、日期、摘要、列表和表格，上传后直接发布；同日重传自动替换旧版。
- 研报创建、更新、发布、密级过滤、标签与关键词检索。
- HTML / PDF 文档安全解析、确定性分块、上传、列表、详情、删除和越权隔离。
- OpenAI embedding 批量入库、词法 + 向量混合检索；无模型密钥时自动退化为词法检索。
- 多轮 Chat 会话、SSE 流式输出、文档引用、历史持久化和引用可追溯。
- 独立模型配置表，支持 OpenAI 兼容地址、模型 ID、加密 API Key、唯一默认模型和能力标记。
- Chat 会话创建时固定绑定模型，后台改默认模型不会改变旧会话语义。
- 全局请求编号、安全响应头、API / 登录 / Chat 分级限流。
- 业务 API 自动审计，密码、Token、API Key 递归脱敏，合规角色可分页检索。
- Alembic 可升级 / 回退迁移、Docker Compose、Nginx 反向代理和 systemd 非容器备选部署。

## 目录

```text
backend/
├── app/
│   ├── api/                 # API 总路由
│   ├── core/                # 配置、错误、日志、中间件、限流
│   ├── db/                  # SQLAlchemy 基类、会话与模型注册
│   └── modules/             # auth / home / briefs / reports / documents / chat 等业务域
├── alembic/                 # 数据库迁移
├── deploy/                  # Nginx 与 systemd 配置
├── tests/                   # 单元与 API 集成测试
├── compose.yaml
├── Dockerfile
└── pyproject.toml
```

## 存储说明

- 本地开发数据库：默认 `sqlite+aiosqlite:///./herun.db`，方便单机联调和跑测试。
- 生产数据库：必须切换到 PostgreSQL，`pgvector` 仅用于文档检索向量字段，不承载日报正文。
- Redis：只用于 API / 登录 / Chat 限流，不保存日报、研报、聊天正文或原始文件。
- 日报正文：结构化内容存进 `briefs.payload` JSON 字段，包含 `summary / highlights / sections`，移动端和后台都直接消费这份结构。
- 日报原始 HTML：导入后落盘到 `HERUN_STORAGE_PATH/briefs/<YYYY-MM-DD>/<sha256>.html`，数据库只保存 `source_filename / source_storage_key / source_size_bytes / source_sha256` 元数据。
- 文档正文：聊天资料正文和分块仍存数据库，便于检索与权限过滤。

## 备份策略

建议至少保留三层备份，数据库和文件存储必须同时覆盖：

1. 本机快照：数据库定时 dump，文件存储目录定时打包，便于误操作快速回滚。
2. 同城副本：备份到独立磁盘或对象存储桶，防止单机磁盘损坏。
3. 异地副本：把数据库备份和 `storage/` 归档同步到异地或跨可用区，防止机房级故障。

只备数据库不够，因为日报原始 HTML 在文件系统；只备文件也不够，因为列表、版本、密级和权限元数据在数据库。

## 本地开发

需要 Python 3.12 和 `uv`。macOS 可执行：

```bash
brew install uv
cd backend
uv sync --python 3.12 --all-groups
uv run alembic upgrade head
uv run herun-admin seed-rbac
uv run herun-admin create-admin --username admin --full-name "合润管理员"
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

本地未配置 `.env` 时默认使用 `herun.db` SQLite 数据库，仅用于开发。手机真机调试时，App 的 API 地址要填电脑在局域网的 IP，不能填手机自己的 `localhost`。

## Docker Compose 生产部署

1. 复制配置并替换所有 `replace-*` 值。
2. 把 `api.example.com` 替换为真实 API 域名。
3. 使用 Nginx / 云负载均衡配置 HTTPS，移动端不应直连明文 HTTP。

```bash
cp .env.example .env
docker compose config
docker compose up --build -d
docker compose ps
docker compose exec api herun-admin create-admin --username admin
curl https://api.example.com/health/ready
```

`migrate` 服务会先执行 `alembic upgrade head`，成功后 API 才启动。PostgreSQL、Redis 和 `storage/` 原始文件目录都要挂独立卷；上线前至少配置上文的三层备份。

## 主要 API

| 模块 | 接口 |
| --- | --- |
| 健康 | `GET /health/live`、`GET /health/ready` |
| 认证 | `POST /api/v1/auth/login`、`refresh`、`logout`、`GET /me` |
| 首页 | `GET /api/v1/home?trade_date=2026-08-19` |
| 时间线 | `GET /api/v1/timeline/events?date=2026-08-19` |
| 早报 | `/api/v1/briefs` 列表、详情、创建、更新、送审、发布、归档 |
| 日报后台 | `GET /api/v1/admin/briefs` 列表、`GET /api/v1/admin/briefs/{id}` 详情、`GET /api/v1/admin/briefs/{id}/source` 下载原文件、`POST /api/v1/admin/briefs/import` 上传 HTML 并直接发布 |
| 研报 | `/api/v1/reports` 列表、检索、详情、创建、更新、发布 |
| 文档 | `/api/v1/documents` 上传、列表、详情、删除，`POST /search` |
| 模型后台 | `POST/GET/PATCH /api/v1/admin/models` |
| Chat | `GET /api/v1/chat/models`，创建 / 读取会话，`POST /messages/stream` |
| 已读 | `POST /api/v1/read-receipts/{resource_type}/{resource_id}` |
| 审计 | `GET /api/v1/audit-logs` |

所有业务错误使用统一结构：

```json
{
  "error": {
    "code": "AUTH_INVALID_CREDENTIALS",
    "message": "用户名或密码错误",
    "details": {},
    "request_id": "..."
  }
}
```

## 先跑通一个 DeepSeek 模型

迁移和 RBAC 初始化完成后，用管理员 Token 创建第一个启用模型。第一个启用模型会自动成为默认模型；`api_key` 只接收写入，任何读取接口都只返回脱敏提示。

```bash
curl -X POST http://127.0.0.1:8000/api/v1/admin/models \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "DeepSeek 快速问答",
    "base_url": "https://api.deepseek.com",
    "model_id": "deepseek-v4-flash",
    "api_key": "替换为真实 DeepSeek API Key",
    "is_enabled": true,
    "is_default": true,
    "supports_streaming": true,
    "supports_tools": true,
    "supports_thinking": false,
    "execution_mode": "direct",
    "max_document_classification": 2
  }'
```

然后按顺序调用：

1. `GET /api/v1/chat/models` 确认手机端能看到默认模型。
2. `POST /api/v1/chat/sessions` 创建会话，不传 `model_config_id` 就会绑定默认模型。
3. `POST /api/v1/chat/sessions/{session_id}/messages/stream` 发送 `{"content":"今天市场有哪些风险？"}`，读取 SSE 的 `meta / delta / done` 事件。

首版只运行 `execution_mode=direct`的直接问答链路。`supports_tools` 已作为模型能力契约入库，但工具调用、审批、超时和多轮 Agent 循环会在后续 Harness 阶段接入，避免首版尚未跑通就引入过多故障面。

## 配置与密钥

所有环境变量使用 `HERUN_` 前缀，可参考 `.env.example`。重点规则：

- `HERUN_SECRET_KEY` 不少于 32 字符，且生产环境禁止默认值。
- `HERUN_MODEL_CREDENTIAL_KEY` 用来加密模型 API Key；应与 JWT 的 `HERUN_SECRET_KEY` 分开保管，且不得直接轮换而不做数据重加密。
- 生产环境强制 PostgreSQL 和 Redis，禁止 debug。
- 模型 API Key 只能由管理员写入后端，绝不能打包进 iOS / Android App。数据库中保存 Fernet 密文而非明文。
- `HERUN_OPENAI_STORE_RESPONSES=false` 默认不要求 OpenAI 持久保存 Responses 调用。
- 文档默认 `allow_external_llm=false`，只有具备 `document:externalize` 权限的管理人员可逐篇放行；系统还会按 `HERUN_OPENAI_MAX_DOCUMENT_CLASSIFICATION` 执行第二道密级闸门。
- `FORWARDED_ALLOW_IPS` 只能填真实反向代理 IP / CIDR，禁止配置为 `*`，否则 IP 限流与审计可被伪造。
- 既没有数据库默认模型、也没有旧 OpenAI 环境变量时，文档检索仍可用，Chat 明确返回 `503 OPENAI_NOT_CONFIGURED`。

## 质量检查

```bash
uv run pytest --cov=app --cov-report=term-missing
uv run ruff check app tests
uv run ruff format --check app tests
uv run mypy app tests
uv run bandit -q -r app
uv run alembic check
```

上线流程应在备份数据库后执行迁移，再核验 `/health/ready`。回退应先确认迁移的数据丢失影响，不得在未备份情况下盲目执行 `downgrade`。
