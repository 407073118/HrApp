# HrApp · 合润移动投研平台

面向合润内部使用的移动投研与决策工作台。仓库同时包含 iPhone / Android 客户端和 Python 后端服务。

## 项目结构

```text
HrApp/
├── apps/admin/    # Vue 3、TypeScript 日报管理后台
├── apps/mobile/   # Expo、React Native、TypeScript 移动端
├── backend/       # FastAPI、SQLAlchemy、PostgreSQL、Redis、OpenAI
└── docs/          # 产品与实现设计文档
```

当前移动端 1.0.0 优先支持 iPhone 审核，采用无登录、离线研究样本模式；真实内部数据、账号鉴权和在线 Chat 由后端提供，正式接入前需要同步更新隐私政策与 App Store 隐私申报。

## 日报管理后台

```bash
cd apps/admin
npm install
npm run dev
```

后台默认运行在 `http://127.0.0.1:4173`，支持内部账号登录、拖拽上传 HTML 日报、自动结构化、直接发布、手机端预览和历史版本查看。详细说明见 [`apps/admin/README.md`](apps/admin/README.md)。

## 移动端

```bash
cd apps/mobile
npm install
npm start
```

打开 iOS 工程：

```bash
npm run xcode
```

移动端质量检查：

```bash
npm test -- --runInBand
npm run typecheck
npm run lint
npx expo-doctor
```

详细说明见 [`apps/mobile/README.md`](apps/mobile/README.md)。

## 后端

后端需要 Python 3.12 和 `uv`：

```bash
cd backend
uv sync --python 3.12 --all-groups
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端质量检查：

```bash
uv run pytest --cov=app --cov-report=term-missing
uv run ruff check app tests
uv run ruff format --check app tests
uv run mypy app tests
uv run bandit -q -r app
```

Docker、配置、API 与安全规则见 [`backend/README.md`](backend/README.md)。生产密钥只能存放在服务器密钥管理系统，不能提交到仓库或打包进移动端。
