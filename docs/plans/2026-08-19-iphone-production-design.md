# 合润 iPhone 生产版设计

> **2026-08-19 范围变更：** 用户确认首个审核版暂不登录。因此 1.0.0 不连接生产后端，使用应用内置的非敏感研究样本，优先 TestFlight + Apple Business Custom App。下文中的鉴权与真实 API 架构保留为后续版本设计，不进入 1.0.0。

## 目标与边界

把现有 Expo / React Native 原型改造为可连接合润 Python 后端的 iPhone 内部投研 App。本阶段优先 iOS，Android 代码保持可编译，但不做 Google Play 发布。验收标准是：真实登录、安全令牌、首页/早报/研报/Chat/个人中心均使用后端数据，未登录无法进入业务页，过期会话可自动刷新，无网络和服务端错误有明确中文状态。

## 架构

客户端分为四层：`config` 读取 `EXPO_PUBLIC_API_URL`；`auth` 管理登录、退出和 Keychain 令牌；`api` 统一处理 JSON、错误结构、Bearer 令牌与单次刷新重试；领域 service 负责把后端 Schema 映射成页面 ViewModel。页面不直接读 mock data，也不自行拼接 URL。

Chat 先创建会话，再调用 SSE 消息接口。iOS React Native 使用 `XMLHttpRequest.onprogress` 消费增量文本，统一解析 `meta/citation/delta/done/error` 事件。引用仅展示后端返回的已授权文档。

## iOS 上架策略

令牌使用 `expo-secure-store` 落入 iOS Keychain，不写 AsyncStorage。发布包只允许 HTTPS API。保留 bundle id `com.herun.research`，但发布前必须由合润确认公司归属。分发默认选 Apple Business Manager Custom App，并先用 TestFlight 验证。仓库内补齐隐私政策文本、审核说明、数据收集清单和商店元数据；真实 Apple Team、证书、App Store Connect 记录、隐私政策公网 URL 和审核账号属于外部凭据。

## 错误与验证

401 时客户端只允许一个刷新请求，刷新失败即清空 Keychain 并回到登录页；403/404/429/5xx 按后端错误码展示可读文案。领域映射、令牌刷新、SSE 解析和页面状态先写失败测试。最终必须通过 Jest、TypeScript、ESLint、Expo Doctor、iOS Simulator Release 编译与真实后端冒烟流程。
