# 合润 iPhone 生产版 Implementation Plan

> **当前执行范围：** 用户已取消 1.0.0 登录与真实 API 接入。Task 1–4 延后；本次交付为无登录、离线非敏感样本、完整 iOS 隐私/商店资料、Release 编译和截图。

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:test-driven-development to implement this plan task-by-task.

**Goal:** 将合润移动端接入真实后端，并达到 iPhone TestFlight / Apple Business Custom App 提交前的代码和构建标准。

**Architecture:** 使用统一 API Client + AuthProvider + 领域映射服务，页面仅消费强类型 ViewModel。iOS 令牌进 Keychain，Chat 通过 SSE 增量协议交互。

**Tech Stack:** Expo 54、React Native 0.81、TypeScript 5.9、Expo Router、SecureStore、Jest、Xcode。

---

### Task 1: 生产配置与鉴权基础

**Files:**
- Create: `apps/mobile/src/config/env.ts`
- Create: `apps/mobile/src/auth/token-store.ts`
- Create: `apps/mobile/src/api/client.ts`
- Create: `apps/mobile/src/auth/AuthProvider.tsx`
- Test: `apps/mobile/__tests__/api/client.test.ts`
- Test: `apps/mobile/__tests__/auth/token-store.test.ts`

1. 先写 API URL、错误包装、令牌刷新与安全存储失败测试。
2. 运行 focused Jest，确认因模块缺失而失败。
3. 实现 SecureStore 令牌与单飞刷新 API Client。
4. 运行 focused Jest 转绿。

### Task 2: 登录门禁与个人中心

**Files:**
- Create: `apps/mobile/app/login.tsx`
- Create: `apps/mobile/src/features/auth/LoginScreen.tsx`
- Modify: `apps/mobile/app/_layout.tsx`
- Modify: `apps/mobile/src/features/profile/ProfileScreen.tsx`
- Test: `apps/mobile/__tests__/features/login-screen.test.tsx`
- Test: `apps/mobile/__tests__/features/profile-screen.test.tsx`

1. 先写未登录门禁、登录失败、成功和退出测试。
2. 实现 AuthProvider 驱动的路由切换与用户快照。
3. 确认其他页面在无令牌时不发起业务请求。

### Task 3: 首页、早报、研报与已读

**Files:**
- Create: `apps/mobile/src/api/contracts.ts`
- Create: `apps/mobile/src/services/home-api.ts`
- Create: `apps/mobile/src/services/briefs-api.ts`
- Create: `apps/mobile/src/services/reports-api.ts`
- Modify: `apps/mobile/src/features/home/HomeScreen.tsx`
- Modify: `apps/mobile/src/features/briefs/DailyBriefDetailScreen.tsx`
- Modify: `apps/mobile/src/features/reports/ReportsScreen.tsx`
- Modify: `apps/mobile/src/features/reports/ReportDetailScreen.tsx`
- Test: corresponding feature/service tests

1. 先写后端 Schema 到页面 ViewModel 的映射测试。
2. 实现 loading / empty / error / refresh 状态。
3. 详情页成功打开后写入 read receipt。
4. 删除所有运行时 mock data 依赖。

### Task 4: Chat SSE 真实交互

**Files:**
- Create: `apps/mobile/src/services/chat-api.ts`
- Create: `apps/mobile/src/api/sse.ts`
- Modify: `apps/mobile/src/features/chat/ChatScreen.tsx`
- Test: `apps/mobile/__tests__/services/chat-api.test.ts`
- Test: `apps/mobile/__tests__/api/sse.test.ts`

1. 先写 SSE 分帧、增量 delta、citation、done 和 error 测试。
2. 实现会话创建、XMLHttpRequest 增量消费、取消和会话历史。
3. 网络断开时保留用户问题并允许重试。

### Task 5: iOS 发布配置与商店资料

**Files:**
- Modify: `apps/mobile/app.json`
- Modify: `apps/mobile/eas.json`
- Modify: `apps/mobile/ios/app/Info.plist`
- Modify: `apps/mobile/ios/app/PrivacyInfo.xcprivacy`
- Create: `apps/mobile/store/ios/privacy-policy.md`
- Create: `apps/mobile/store/ios/app-review-notes.md`
- Create: `apps/mobile/store/ios/metadata.md`
- Create: `apps/mobile/.env.example`

1. 同步 bundle/version/splash/icon/scheme 与原生工程。
2. 声明账号、诊断、Chat 和文档使用中的实际数据处理。
3. 生成 Apple Business Custom App 审核说明、演示账号清单和中英文元数据。

### Task 6: 编译、真实后端冒烟与交付

1. 运行 `npm test -- --runInBand`、`npm run typecheck`、`npm run lint`、`npx expo-doctor`。
2. 启动本地后端，创建仅用于测试的内部账号，验证登录到 Chat 的完整请求链。
3. 使用 `xcodebuild` 完成 iPhone Simulator Release 编译。
4. 若本机存在 Apple Team / Distribution 证书，生成 Archive 并执行签名验证；否则输出唯一的外部凭据阻塞清单。
