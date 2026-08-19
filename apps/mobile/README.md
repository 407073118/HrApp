# 合润 iPhone 移动端

合润内部研究信息工具，使用 Expo、React Native 和 TypeScript。当前 1.0.0 是优先用于 iPhone TestFlight 与 Apple Business Manager Custom App 审核的无登录版本。

## 1.0.0 版本边界

- 无注册和登录。
- 使用应用内置的非敏感研究样本。
- 不连接合润生产后端，不打包 API Key 或共享令牌。
- 研究助手在设备本地返回预置样本结果，用户输入不上传。
- 提供首页、时间线、盘前早报、研报搜索/详情、研究助手和应用内隐私政策。

该边界是为了快速完成审核，同时避免在没有账号鉴权的情况下暴露真实私募数据。后续接入账号与 Python 后端时，必须同步更新隐私政策和 App Store App Privacy。

## 本地运行

```bash
npm install
npm start
```

Xcode 工程必须打开 `ios/app.xcworkspace`：

```bash
npm run xcode
```

## 配置同步

`app.json` 是 iOS 原生配置的声明源。修改应用名、Bundle ID、版本、图标、启动图或 Privacy Manifest 后执行：

```bash
npx expo prebuild --platform ios
cd ios && pod install && cd ..
```

## 质量检查

```bash
npm test -- --runInBand
npm run typecheck
npm run lint
npx expo-doctor
```

iPhone Simulator Release 编译：

```bash
xcodebuild \
  -workspace ios/app.xcworkspace \
  -scheme app \
  -configuration Release \
  -sdk iphonesimulator \
  -destination 'platform=iOS Simulator,name=iPhone 17 Pro Max' \
  CODE_SIGNING_ALLOWED=NO \
  build
```

## TestFlight / Custom App

1. 合润提供 Apple Developer Program 账号并确认 `com.herun.research` Bundle ID。
2. 登录 EAS：`npx eas-cli@latest login`。
3. 关联项目：`npx eas-cli@latest init`。
4. 构建：`npx eas-cli@latest build --platform ios --profile production`。
5. 上传 TestFlight 做内部验收。
6. App Store Connect 选择 Private Custom App，填写 Apple Business Manager Organization ID 后提交审核。

上架资料位于 `store/ios/`，包含商店文案、审核说明、App Privacy 答案、隐私政策 HTML 和 iPhone 截图。
