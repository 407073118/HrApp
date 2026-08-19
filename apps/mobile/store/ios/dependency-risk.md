# Expo 54 构建链依赖风险记录

检查日期：2026-08-19

## npm audit 结果

`npm audit --omit=dev --audit-level=high` 报告了 `image-size@1.2.1`、`postcss@8.4.49` 和 `uuid@7.0.3` 的已知问题。它们的引入链均来自 Expo 54 的 Metro / Prebuild / Xcode 构建工具，不是合润 App 的业务运行时代码。

## 当前暴露面

- `image-size`：Metro 在构建时读取图片尺寸。当前构建只处理仓库内经人工确认的 PNG 资产，不处理 ICNS、JXL、HEIF 或用户上传文件。
- `postcss`：Expo Web / Metro 构建工具依赖。iPhone 1.0.0 不接受或处理用户可控 CSS 和 source map。
- `uuid`：Expo config plugin 的 `xcode` 包在 Prebuild 阶段使用。App 运行时不调用该 Node.js 包。

## 处置决定

`npm audit fix --force` 会强制将 Expo 54 升级至 Expo 57，属于破坏性的三个 SDK 主版跨越，且会改变 React Native、Metro、Router 和 iOS 原生依赖。为避免在提审前引入未经验证的原生回归，当前不执行强制升级。

已采取的降低措施：

- App 无文件上传、远程 CSS、远程 bundle 和动态原生插件。
- 只使用仓库中的 PNG 资产，图标已确认为 1024x1024 且无 Alpha。
- Expo Doctor 17/17 通过。
- Jest、TypeScript、ESLint 和 iPhone Simulator Release 构建通过。
- 后续在独立升级阶段迁移到 Expo 57，并重做原生构建与视觉回归。
