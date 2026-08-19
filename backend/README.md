# 合润移动投研后端

合润内部 iPhone / Android 移动投研平台的 Python 后端。服务基于 FastAPI 与异步 SQLAlchemy，生产数据库使用 PostgreSQL + pgvector，Redis 负责多实例限流，OpenAI Responses API 负责 Chat 流式回答。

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

`migrate` 服务会先执行 `alembic upgrade head`，成功后 API 才启动。PostgreSQL、Redis 和文档数据均使用命名卷；上线前需配置定时备份和异机副本。

## 主要 API

| 模块 | 接口 |
| --- | --- |
| 健康 | `GET /health/live`、`GET /health/ready` |
| 认证 | `POST /api/v1/auth/login`、`refresh`、`logout`、`GET /me` |
| 首页 | `GET /api/v1/home?trade_date=2026-08-19` |
| 时间线 | `GET /api/v1/timeline/events?date=2026-08-19` |
| 早报 | `/api/v1/briefs` 列表、详情、创建、更新、送审、发布、归档 |
| 日报后台 | `POST /api/v1/admin/briefs/import` 上传 HTML 并直接发布 |
| 研报 | `/api/v1/reports` 列表、检索、详情、创建、更新、发布 |
| 文档 | `/api/v1/documents` 上传、列表、详情、删除，`POST /search` |
| Chat | 创建 / 读取会话，`POST /messages/stream` |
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

## 配置与密钥

所有环境变量使用 `HERUN_` 前缀，可参考 `.env.example`。重点规则：

- `HERUN_SECRET_KEY` 不少于 32 字符，且生产环境禁止默认值。
- 生产环境强制 PostgreSQL 和 Redis，禁止 debug。
- `HERUN_OPENAI_API_KEY` 只能保存在服务器密钥管理系统，绝不能打包进 iOS / Android App。
- `HERUN_OPENAI_STORE_RESPONSES=false` 默认不要求 OpenAI 持久保存 Responses 调用。
- 文档默认 `allow_external_llm=false`，只有具备 `document:externalize` 权限的管理人员可逐篇放行；系统还会按 `HERUN_OPENAI_MAX_DOCUMENT_CLASSIFICATION` 执行第二道密级闸门。
- `FORWARDED_ALLOW_IPS` 只能填真实反向代理 IP / CIDR，禁止配置为 `*`，否则 IP 限流与审计可被伪造。
- 未配置 OpenAI 密钥时，文档检索仍可用，Chat 明确返回 `503 OPENAI_NOT_CONFIGURED`。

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
