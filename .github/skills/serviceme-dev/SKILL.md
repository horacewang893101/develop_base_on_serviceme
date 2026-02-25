````skill
---
name: serviceme-dev
description: >
  ServiceMe 平台定制化开发辅助技能。当交付同学提到要在 ServiceMe 平台上进行定制化开发时触发，
  包括但不限于：修改主题/样式、对接 SSO、开发前端定制模块、开发后端定制服务、接入 MCP Server、
  开发 RAG pipeline 插件、配置数据库表等。触发词包括"怎么做""怎么搞""我要定制""我要开发""平台文档"等。
---

# ServiceMe 定制化开发辅助技能

本技能帮助交付工程师在 ServiceMe GenAI 平台上快速开发客户定制化需求。
核心原则：**先查 Wiki，再给建议**。Wiki 是权威信息来源，优先级高于本技能的任何内置知识。

---

## 核心能力：查询 Wiki

本项目内置了 `make wiki` 命令，可直接访问 ServiceMe 的 Azure DevOps Wiki。

### 常用命令

```bash
# 列出所有可用 Wiki
make wiki ARGS='--list-wikis'

# 查看指定页面（支持 & 等特殊字符路径）
make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-path "/部署&配置文档/定制化开发速查清单"'

# 通过 URL 查看页面
make wiki ARGS='--url https://dev.azure.com/medalsoftinc/SERVICEME-NEXT/_wiki/wikis/SERVICEME-NEXT.wiki/241'

# 通过 page id 查看页面
make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 241'

# 关键词搜索
make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --search 关键词 --max-pages 200 --limit 10'
```

> **配置要求**：项目根目录需有 `.env` 文件，内含 `AZURE_DEVOPS_PAT=<你的PAT>`。  
> 参考 `.env.example`。

---

## 知识库：定制化开发速查清单索引

以下内容来自 Wiki 页面 `/部署&配置文档/定制化开发速查清单`（page id: 241），是所有定制化能力的导航索引。

### 前端定制化开发

| 场景 | 描述 | 查看详情 |
|------|------|----------|
| **修改产品基本配置** | 改 logo、启禁功能、限制上传类型 | 登录 SERVICEME 环境变量配置后台 |
| **修改产品样式** | 改 logo 定位、字体、背景、主题色 | `make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 236'` |
| **标准 SSO 对接** | AAD、飞书、OAuth2.0 等标准 SSO 以配置形式接入 | `make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 232'` |
| **企业微信登录** | 企微 SSO 配置流程 | `make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 227'` |
| **客户自定义 SSO** | 人脸/指纹等非标准 SSO、客户自有 SSO 对接（纯定开） | `make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 232'` |
| **托管前端静态资源** | 把定开构建好的前端挂载到产品服务上 | `make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 237'` |
| **定制化前端模板项目** | 开发嵌入式模块、SSO 定开页、AI APP 时的起点模板 | Azure DevOps: `serviceme-custom-frontend-template` |
| **前端开发 SDK** | 通用组件（WebSocket、SSE、消息列表、输入框等） | 计划五月中上线 |

**前端模板项目亮点：**
- 已内置与 SERVICEME 平台双向通信
- 支持国际化、环境变量、用户 token、主题颜色等基础数据共享
- npm 包 `serviceme(medalsoft)` 可单独引用用于旧项目迁移

### 后端定制化开发

| 场景 | 描述 | 查看详情 |
|------|------|----------|
| **定制化后端模版项目** | 开发独立后端服务 API 的起点模板 | Azure DevOps: `serviceme-custom-backend-template` |
| **服务接口文档** | 身份验证、权限校验、助手资源访问等 API 文档 | https://apifox.com/apidoc/shared/284aa447-c4f8-457b-a680-d1ac47535470（密码: wsT1ENan） |
| **代理定开后端服务** | 把定开后端服务安全地通过产品前端代理对外暴露 | `make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 237'` |

### 待完善的定制化场景（后续补充）

以下场景文档尚未完善，遇到需求时先通过 wiki 搜索，再向产品团队确认：

- 开发 **MCP Server** 并接入 ServiceMe 平台
- 开发 **RAG pipeline 插件**（产品团队将在后续提供详细规范）
- 在数据库中**新增定制化表**
- 创建并**挂载一个独立服务**到产品 UI 内

---

## 脚手架命令：快速初始化项目

本项目提供了两个脚手架命令，可一键生成定制化项目骨架：

```bash
# 初始化 CSS 样式定制项目（生成 nginx 配置 + CSS 模板 + docker-compose）
make new-css PROJECT_NAME=elc-theme

# 初始化前端定制模块项目（从 Azure DevOps 模板 clone + 自动设置 base path）
make new-frontend MODULE_NAME=elc-portal MOUNT_PATH=/elc-portal
```

- `new-css` → 详见技能 [`.github/skills/custom-css/SKILL.md`](.github/skills/custom-css/SKILL.md)
- `new-frontend` → 详见技能 [`.github/skills/custom-frontend/SKILL.md`](.github/skills/custom-frontend/SKILL.md)

---

## 工作流程：如何帮助交付同学解答定制化问题

```
1. 识别需求类型
   ↓
2. 查看上方「知识库」确认是否有对应场景
   ↓
3a. 有对应场景 → 执行对应的 make wiki 命令，读取完整文档后给出具体指导
3b. 无对应场景 → 先搜索 wiki（make wiki --search <关键词>），再回复
   ↓
4. 如果 wiki 无内容 → 提示交付同学联系产品团队，并说明当前已知边界
```

### 回复风格约定

- 操作步骤要具体、可执行
- 涉及链接时，优先给出对应的 `make wiki` 查看命令（避免硬编码 URL 失效）
- 对于"计划上线"的功能，明确说明当前状态
- 不要凭空猜测产品能力，用 wiki 搜索来确认

---

## 配置文件说明

Wiki 和 Azure DevOps 的连接配置在 `config/serviceme_config.yaml`：

```yaml
organization: medalsoftinc
project: SERVICEME-NEXT
wiki:
  default_wiki: "SERVICEME-NEXT.wiki"
  search_max_pages: 200
  search_result_limit: 20
```

如需更换组织或项目，修改该配置文件即可，无需改代码。

---

## 相关技能

| 技能 | 文件 | 触发场景 |
|------|------|----------|
| **custom-css** | `.github/skills/custom-css/SKILL.md` | 要改产品样式、主题色、字体、品牌 Logo 等 |
| **custom-frontend** | `.github/skills/custom-frontend/SKILL.md` | 要开发嵌入式前端模块、独立 SPA 并挂入产品 |
| **spec-flow** | `.github/skills/spec-flow/SKILL.md` | 规划定制化开发需求时的结构化开发流程 |
| **using-superpowers** | `.github/skills/using-superpowers/SKILL.md` | 确保每次对话都先加载相关技能 |
````
