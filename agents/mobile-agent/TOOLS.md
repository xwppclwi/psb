# TOOLS.md - Mobile Agent 工具配置

## 模型配置

[default]
model = "claude-sonnet-4-20250514"

## 技术栈选项

### Taro (推荐)
[taro]
version = "3.x"
framework = "react"  # 或 vue
output = ["weapp", "h5", "rn", "alipay"]

### React Native
[react-native]
version = "0.72+"
cli = "react-native-cli"
expo = false

## 技能工具

### Taro CLI
- **@tarojs/cli**: 项目创建、编译
- **taro build**: 编译到各端

### React Native CLI
- **react-native**: 创建、运行项目
- **pod install**: iOS 依赖
- **gradlew**: Android 构建

### 微信开发
- **微信开发者工具**: 调试小程序
- **miniprogram-ci**: 上传代码

## 常用命令

```bash
# Taro 项目
echo "my-app" | npx @tarojs/cli init
# 选择: React + TypeScript + 所有端

# 编译小程序
cd my-app
npm run dev:weapp

# 编译 H5
npm run dev:h5

# 编译 React Native
npm run dev:rn

# React Native
cd ios && pod install && cd ..
npx react-native run-ios
npx react-native run-android
```

## 项目结构

```
mobile/
├── src/
│   ├── components/      # 公共组件
│   ├── pages/          # 页面
│   ├── utils/          # 工具函数
│   ├── services/       # API 服务
│   └── app.config.ts   # Taro 配置
├── config/             # 编译配置
└── package.json
```
