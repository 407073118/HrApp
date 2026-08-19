# iPhone 发布清单

## 代码内已处理

- [x] 无登录首版，不需要审核账号
- [x] 不连接生产后端，不打包客户端密钥
- [x] 移除虚假员工身份、权限、生物识别和设备可信声明
- [x] 应用内隐私政策
- [x] iOS Privacy Manifest
- [x] 非豁免加密声明配置
- [x] 1024x1024 无 Alpha App Icon
- [x] 审核路径与商店元数据草案

## 合润 / Apple 账号必须提供

- [ ] Apple Developer Program 有效会员账号
- [ ] Apple Team ID、Apple Distribution 证书和 App Store Provisioning Profile
- [ ] 确认 `com.herun.research` 是合润正式 Bundle ID
- [ ] App Store Connect 中创建应用记录
- [ ] Apple Business Manager Organization ID
- [ ] 隐私政策公网 HTTPS URL
- [ ] 公司 Support URL 和可对外联系邮箱
- [ ] App Store Connect 税务、协议与角色权限已就绪
- [ ] 最终确认商店截图不含真实持仓或敏感信息

## 提交顺序

1. 登录 Expo EAS 与 Apple Developer。
2. `eas init` 关联 Expo 项目。
3. `eas build --platform ios --profile production`。
4. 上传 TestFlight，完成内部测试。
5. App Store Connect 选择 Private Custom App 并填 Organization ID。
6. 填写 App Privacy、隐私 URL、Support URL、截图与 Review Notes。
7. 提交 App Review。
