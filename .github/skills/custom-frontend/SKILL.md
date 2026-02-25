````skill
---
name: custom-frontend
description: >
  ServiceMe 平台定制化前端开发技能。当交付同学需要开发嵌入到 ServiceMe 中的定制化前端页面、
  模块或 AI APP 时触发。包括：定制 SSO 页面、嵌入式业务模块、AI APP、欢迎页等。
  触发词：「定制前端」「前端模板」「开发嵌入页面」「开发 AI APP」「new-frontend」等。
---

# 定制化前端模块开发

ServiceMe 提供了官方的前端模板项目（`serviceme-custom-frontend-template`），已内置与平台的双向通信能力，交付同学可以在此基础上快速开发定制化页面。

## 快速开始

```bash
# 拉取前端模板，初始化新项目
make new-frontend MODULE_NAME=my-module MOUNT_PATH=/my-module
```

这个命令会：
1. 克隆 `serviceme-custom-frontend-template` 到 `projects/my-module/`
2. 自动配置 `vite.config.ts` 的 `base` 路径为 `/my-module/`
3. 打印下一步的开发和部署步骤

**前提条件**：需要在 `.env` 中配置 `AZURE_DEVOPS_PAT`（有 Code Read 权限的 PAT）。

---

## 模板内置能力

官方模板已经包含：

| 能力 | 说明 |
|------|------|
| **平台双向通信** | 通过 `serviceme-custom-app` npm 包与 SERVICEME 平台通信 |
| **用户 Token 共享** | 自动获取当前登录用户的 token，用于调用产品 API |
| **主题色同步** | 自动同步产品当前的主题色变量 |
| **国际化数据** | 获取产品当前语言设置 |
| **环境变量** | 获取产品实例的环境配置 |

---

## 开发流程

### 1. 初始化项目

```bash
make new-frontend MODULE_NAME=<项目名> MOUNT_PATH=/<挂载路径>
```

### 2. 安装依赖并启动开发服务

```bash
cd projects/<项目名>
npm install
npm run dev
```

### 3. 开发你的页面

模板使用 React + TypeScript + Vite，在 `src/` 目录下开发。

与平台通信的关键 API（来自 `serviceme-custom-app` 包）：

```typescript
import { useServiceMeApp } from 'serviceme-custom-app';

function MyApp() {
  const { token, theme, locale, envVars } = useServiceMeApp();
  
  // 用 token 调用产品 API
  // 用 theme 匹配产品主题
  return <div>My Custom App</div>;
}
```

### 4. 构建生产包

```bash
npm run build
# 产物在 dist/ 目录下
```

### 5. 部署到 ServiceMe

将 `dist/` 目录内容挂载到产品前端的 nginx 静态资源目录：

```yaml
# docker-compose.yml
volumes:
  - ./projects/<项目名>/dist:/usr/share/nginx/static/<挂载路径>
  - ./nginx/custom.conf:/etc/nginx/custom_conf/custom.conf
```

`nginx/custom.conf`：

```nginx
location /<挂载路径> {
  root /usr/share/nginx/static/;
  index index.html;
  try_files $uri $uri/ /<挂载路径>/index.html;

  if ($request_filename ~* .*\.html$) {
    add_header Cache-Control "no-cache, no-store";
  }
}
```

### 6. 在 ServiceMe 中挂载入口

开发完成后，将应用链接挂载到 ServiceMe 产品内（菜单、工具栏等）：

```bash
make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-path "/部署&配置文档/产品集成自定义应用指南"'
```

---

## 典型应用场景

| 场景 | 说明 |
|------|------|
| **定制 SSO 登录页** | 客户需要自有身份验证（如人脸识别、OA 系统对接） |
| **嵌入式业务模块** | 在 ServiceMe 内嵌入客户内部系统页面 |
| **AI APP** | 基于平台 AI 能力开发的定制化应用 |
| **定制欢迎页** | 替换平台默认欢迎/引导页 |
| **数据看板** | 嵌入 BI 或自定义数据展示页面 |

---

## 前端代码规范

官方代码规范文档（含 TypeScript/React 规范、组件命名、文件结构等）：

```bash
make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --search 前端开发代码规范'
```

---

## AI 辅助工作流

当交付同学描述需求时，AI 助手应该：

1. **确认挂载路径**：例如 `/sso-page`、`/bi-dashboard`，路径全小写横线分隔
2. **运行初始化命令**：`make new-frontend MODULE_NAME=... MOUNT_PATH=...`
3. **识别需要的平台能力**：是否需要用户 token？是否需要同步主题色？
4. **生成核心业务代码骨架**：基于模板和需求生成对应的 React 组件
5. **检查部署配置**：确认 nginx 配置和 docker-compose 挂载是否正确

---

## 参考文档

- 静态资源挂载详细指南：
  ```bash
  make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 237'
  ```
- 自定义应用集成指南（如何把链接添加到产品菜单）：
  ```bash
  make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --search 产品集成自定义应用'
  ```
- npm 通信包：`serviceme(medalsoft)` 组织下，https://www.npmjs.com/settings/serviceme(medalsoft)/packages
````
