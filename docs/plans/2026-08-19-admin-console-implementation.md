# 合润日报管理后台 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 建设一个 Vue 3 内部管理后台，让管理员登录后上传本地 HTML 日报，后端自动解析并直接发布，APP 随后可以读取结构化日报。

**Architecture:** 新增 `apps/admin` Vue 3 + Vite + TypeScript 单页应用，通过 JWT 调用现有 FastAPI。后端在 briefs 模块增加 HTML 解析器和 `POST /api/v1/admin/briefs/import`，上传即发布；同日期重新上传时归档旧发布版本并生成新版本，旧审核 API 保持兼容但管理端不使用。

**Tech Stack:** Vue 3、Vite、TypeScript、Vitest、Vue Test Utils、FastAPI、BeautifulSoup、SQLAlchemy、Pytest。

**Visual thesis:** 暖白纸面、深绿操作色和高密度编辑排版，像内部内容控制台，不做通用卡片仪表盘。

**Content plan:** 固定侧栏提供日报入口；主工作区上半部为唯一主动作“上传日报”，下半部为最近发布记录；上传完成后展示结构化手机预览。

**Interaction thesis:** 文件拖入时上传区轻微收拢高亮；解析完成后预览从右侧平滑进入；发布成功后历史列表原位插入新记录并短暂高亮。

---

### Task 1: HTML 日报解析器

**Files:**
- Create: `backend/app/modules/briefs/importer.py`
- Create: `backend/tests/content/test_brief_importer.py`
- Modify: `backend/app/modules/briefs/schemas.py`

1. 先写失败测试，覆盖 UTF-8/GB18030、标题、日期、摘要、标题分区、列表和表格提取。
2. 运行 `uv run pytest tests/content/test_brief_importer.py -q`，确认因模块缺失失败。
3. 实现纯函数解析器，输出 `BriefCreate` 可接受的结构化 payload，并写入来源文件名与 SHA256。
4. 重跑测试，确认通过。

### Task 2: 一键导入并直接发布

**Files:**
- Modify: `backend/app/modules/briefs/services.py`
- Modify: `backend/app/modules/briefs/router.py`
- Modify: `backend/tests/content/test_briefs.py`

1. 先写 API 失败测试：有写入与发布权限的用户上传 HTML 后直接得到 `published`；缺少文件、扩展名错误和超限返回明确业务错误；同日重传归档旧版本。
2. 运行目标测试确认红灯。
3. 实现 multipart 管理接口、上传限额、HTML 校验和直接发布服务。
4. 重跑内容模块与后端全量测试。

### Task 3: Vue 管理端基础与 API 层

**Files:**
- Create: `apps/admin/package.json`
- Create: `apps/admin/vite.config.ts`
- Create: `apps/admin/tsconfig*.json`
- Create: `apps/admin/src/api/client.ts`
- Create: `apps/admin/src/api/types.ts`
- Create: `apps/admin/src/api/client.test.ts`

1. 创建 Vite Vue TypeScript 测试骨架并安装锁定依赖。
2. 先写 API 客户端失败测试，覆盖登录、令牌保存、401 清理会话、multipart 上传和错误结构解析。
3. 实现最小 API 客户端并跑到绿灯。

### Task 4: 登录与日报工作台 UI

**Files:**
- Create: `apps/admin/src/App.vue`
- Create: `apps/admin/src/components/LoginPanel.vue`
- Create: `apps/admin/src/components/BriefUploader.vue`
- Create: `apps/admin/src/components/BriefPreview.vue`
- Create: `apps/admin/src/components/BriefHistory.vue`
- Create: `apps/admin/src/**/*.test.ts`
- Create: `apps/admin/src/styles.css`

1. 先写组件测试，锁定登录、拖拽、文件约束、上传状态、成功刷新、失败重试和退出。
2. 运行 Vitest 确认红灯。
3. 实现单工作区管理页面，不提供审核入口。
4. 重跑组件测试、类型检查和生产构建。

### Task 5: 本地联调与部署说明

**Files:**
- Modify: `README.md`
- Modify: `backend/.env.example`
- Modify: `backend/README.md`
- Create: `apps/admin/.env.example`
- Create: `apps/admin/README.md`

1. 配置开发代理和生产 API 地址，文档化 CORS、管理员初始化与启动命令。
2. 启动 FastAPI 和 Vite，使用真实浏览器完成登录、上传、发布与列表刷新。
3. 截图并执行 visual-verdict，低于 90 继续调整。
4. 运行后端 Pytest/Ruff/Mypy/Bandit、管理端 Vitest/TypeScript/ESLint/build、移动端回归。

### Task 6: 分支交付

1. 检查无密钥、数据库、依赖或构建产物被跟踪。
2. 使用 Lore trailers 创建功能提交。
3. 合并到 `main`，再次验证关键测试并推送 `origin/main`。
