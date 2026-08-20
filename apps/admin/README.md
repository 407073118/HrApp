# 合润日报管理后台

Vue 3 + TypeScript 内部内容管理台。登录后默认进入日报列表，可按关键词、状态和日期筛选，查看结构化详情、版本与来源文件；上传日报使用独立页面，成功后自动返回列表并高亮新版本。

- 日报列表：`/briefs`
- 独立上传：`/briefs/upload`
- 原始 HTML：上传后由后端归档，可从日报详情下载

当前 iPhone 审核版仍使用离线样本，接入账号或设备鉴权后再读取这里发布的真实内容。

## 本地启动

先启动 `backend` 的 FastAPI，再执行：

```bash
cd apps/admin
npm install
npm run dev
```

打开 `http://127.0.0.1:4173`。Vite 会把 `/api` 和 `/health` 代理到 `http://127.0.0.1:8000`。

## 首个管理员

```bash
cd backend
uv run alembic upgrade head
uv run herun-admin seed-rbac
uv run herun-admin create-admin --username admin --full-name "内容管理员"
```

## 质量检查

```bash
npm test
npm run typecheck
npm run lint
npm run build
```

## 发布规则

- 只接受 `.html` 或 `.htm`，最大 25MB。
- 文件名、HTML 标题或正文中至少要有可识别日期；无法识别时接口返回明确错误。
- 相同文件重复上传保持幂等，不创建重复记录。
- 同日期内容变化时，旧发布版本自动标记为“已替换”，新版本直接发布。
- 生产环境推荐通过本目录 Nginx 同域代理 FastAPI，避免在浏览器存放跨域配置。
- 若后台使用 `admin.example.com`，后端 `HERUN_TRUSTED_HOSTS` 必须同时包含该后台域名，否则 Trusted Host 中间件会拒绝代理请求。
