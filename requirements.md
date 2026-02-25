# 需求文档：ServiceMe 定制化开发加速基础项目

## 1. 背景与目标

交付工程师基于 ServiceMe GenAI 平台为客户提供定制化开发时，面临以下问题：

- 每个项目都要重新查文档、重新搭脚手架、重新配凭据
- Wiki 文档分散，没有统一入口
- AI（GitHub Copilot）缺乏 ServiceMe 平台上下文，无法给出精准指导
- 定制化场景多样，但常见场景的实现路径是重复的

**目标**：建立一个面向交付工程师的"定制化开发加速基础项目"，通过 GitHub Copilot Skills + 脚本的方式，让 AI 能直接给出可执行的、契合 ServiceMe 平台的开发指导，让交付工程师"打开即用"。

---

## 2. 用户

**主要用户**：ServiceMe 平台交付工程师

**特征**：
- 全栈开发能力
- 日常使用 GitHub Copilot 辅助开发
- 熟悉 Docker、Node.js、Python 基础操作
- 通常同时跟进多个客户交付项目
- 不太熟悉 ServiceMe 平台内部细节

---

## 3. 定制化场景全景

以下场景来源于 ServiceMe Wiki"定制化开发速查清单"（page 241），并结合实际交付经验整理。

### 3.1 无需编码 / 配置即可完成

| 场景 | 实现方式 | 状态 |
|------|----------|------|
| 修改基本产品配置（Logo、功能开关、文档上传限制等） | 登录 SERVICEME 环境变量配置后台修改 | ✅ 已有标准配置入口 |
| 接入标准 SSO（AAD、飞书、OAuth 2.0） | 在环境变量配置后台配置 SSO 参数 | ✅ 文档完善（wiki #232） |
| 接入企业微信登录 | 专项配置流程 | ✅ 文档完善（wiki #227） |

### 3.2 前端定制化开发

| 场景 | 难度 | 文档状态 | 本项目支持 |
|------|------|----------|-----------|
| **产品样式自定义**（CSS 主题色、字体、Logo 位置等） | 低 | ✅ wiki #236 | ✅ **已实现**：`custom-css` skill + 脚手架 |
| **前端静态资源托管**（将定开产物挂载到产品 nginx） | 低-中 | ✅ wiki #237 | ✅ 含在 `custom-css` skill 中 |
| **定制化前端模块开发**（嵌入模块、SSO 定开页、AI APP） | 中 | ✅ 有模板项目 | ✅ **已实现**：`custom-frontend` skill + 脚手架 |
| 客户自定义 SSO 对接（非标准 SSO、人脸/指纹） | 高 | ✅ wiki #232 | ❌ 尚未实现 |
| 前端开发 SDK 使用 | 低-中 | ⏳ 计划五月中上线 | ❌ 待 SDK 上线后补充 |
| 前端开发 SDK 交互式文档 | - | ⏳ 计划五月底上线 | ❌ 待上线后补充 |
| 前端代码规范遵循 | - | ✅ 在 template 项目 docs/ 内 | ❌ 可集成到 custom-frontend skill |

### 3.3 后端定制化开发

| 场景 | 难度 | 文档状态 | 本项目支持 |
|------|------|----------|-----------|
| **独立后端服务开发**（基于模板项目） | 中 | ✅ 有模板项目 | ❌ 尚未实现（`custom-backend` skill 待建） |
| **定开后端接口代理**（安全对外暴露后端 API） | 中 | ✅ wiki #237 | ❌ 尚未实现 |
| 调用产品标准 API（身份验证/权限/助手资源） | 中-高 | ✅ Apifox 文档 | ❌ 尚未实现 |

### 3.4 平台能力扩展（文档待完善）

| 场景 | 难度 | 文档状态 | 本项目支持 |
|------|------|----------|-----------|
| 接入 MCP Server | 高 | ❌ 文档未完善 | ❌ 待产品团队提供规范后补充 |
| 开发 RAG Pipeline 插件 | 高 | ❌ 文档未完善 | ❌ 待产品团队提供规范后补充 |
| 数据库新增定制化表 | 中 | ❌ 文档未完善 | ❌ 待产品团队提供规范后补充 |
| 挂载独立服务到产品 UI | 中-高 | ❌ 文档未完善 | ❌ 待产品团队提供规范后补充 |

---

## 4. 本项目当前实现范围

### 4.1 已实现

**Skill：`serviceme-dev`（入口 skill）**

- 功能：识别定制化开发意图，引导到对应 skill 或 Wiki
- 内置 Wiki 查询脚本（`wiki.py`），支持按 ID、路径、URL 查看，以及关键词搜索
- 配置：`config/serviceme_config.yaml` 管理组织、项目、Wiki ID 等

**Skill：`custom-css`（产品样式定制）**

- 场景覆盖：CSS 样式修改 + 静态资源 nginx 托管
- 脚手架：`make new-css PROJECT_NAME=xxx` 一键初始化，生成 `custom.css`、`custom.conf`、`docker-compose.yml`
- 模板资产：`assets/` 目录含完整可运行模板
- AI 指导：SKILL.md 含选择器使用规范、DevTools 定位方法、完整操作流程

**Skill：`custom-frontend`（定制化前端模块）**

- 场景覆盖：嵌入式模块、SSO 定开页、独立 AI APP
- 脚手架：`make new-frontend MODULE_NAME=xxx MOUNT_PATH=/xxx` 一键 clone 模板并配置
- 能力：双向通信、国际化、用户 token、主题共享已内置于模板
- AI 指导：SKILL.md 含开发流程、构建部署、nginx 挂载方法

### 4.2 待实现（优先级排序）

| 优先级 | Skill | 场景 | 前置条件 |
|--------|-------|------|----------|
| P1 | `custom-sso` | 自定义 SSO 对接 | wiki #232 已有文档 |
| P1 | `custom-backend` | 独立后端服务 + API 代理 | 模板项目已在 Azure DevOps |
| P2 | `product-api` | 调用 ServiceMe 产品 API | Apifox 文档已开放 |
| P3 | `mcp-server` | MCP Server 接入 | 等待产品团队规范 |
| P3 | `rag-plugin` | RAG Pipeline 插件 | 等待产品团队规范 |
| P3 | `custom-db` | 数据库定制化表 | 等待产品团队规范 |

---

## 5. 技术架构

```
根目录
├── .github/skills/                     # 所有 Skill（核心）
│   ├── serviceme-dev/                  # 入口 skill
│   │   ├── SKILL.md
│   │   └── scripts/wiki.py            # Wiki 查询脚本
│   ├── custom-css/                     # CSS 样式定制 skill
│   │   ├── SKILL.md
│   │   ├── assets/                    # 可复制的项目模板
│   │   └── scripts/new_css.py         # 脚手架脚本
│   ├── custom-frontend/               # 前端模块定制 skill
│   │   ├── SKILL.md
│   │   └── scripts/new_frontend.py    # 脚手架脚本
│   ├── skill-creator/                 # Skill 创建规范（通用）
│   ├── spec-flow/                     # 结构化开发流程（通用）
│   └── using-superpowers/             # Skill 加载规范（通用）
├── config/serviceme_config.yaml       # 平台连接配置
├── .env                               # 凭据（gitignored）
├── .env.example                       # 凭据模板
├── pyproject.toml                     # Python 依赖（requests, PyYAML, python-dotenv）
└── projects/                          # 脚手架输出目录（gitignored）
```

**运行方式**：脚本直接被 Python 调用，无需安装项目包。  
`uv sync` 仅用于准备依赖，`.venv/bin/python` 执行 skill scripts。

---

## 6. 约束与原则

1. **所有内容归属于 Skill**：业务逻辑、模板、脚本都在 `.github/skills/` 内，不在根目录建 Python 包
2. **Wiki 优先**：AI 给出建议前先读对应 wiki 页面，不硬编码平台细节
3. **脚手架覆盖重复动作**：凡需要每次重新做的操作，都提供脚本或 assets 模板
4. **凭据不入库**：PAT、DB 连接串等只通过 `.env` 注入，`config/` 只存 env var 名
5. **渐进式扩展**：先完成有文档支撑的场景，平台能力扩展（MCP/RAG/DB）等待产品团队规范后再补

---

## 7. 参考资源

| 资源 | 地址 |
|------|------|
| 定制化开发速查清单（主索引） | wiki #241 |
| 产品样式自定义指南 | wiki #236 |
| SSO 自定义配置指南 | wiki #232 |
| 企业微信登录配置流程 | wiki #227 |
| 前端自定义挂载静态资源指南 | wiki #237 |
| 如何识别产品版本 | wiki #244 |
| 版本号命名规范 | wiki #223 |
| ServiceMe 产品 API 文档 | https://apifox.com/apidoc/shared/284aa447-c4f8-457b-a680-d1ac47535470（密码: wsT1ENan） |
| 定制化前端模板 | Azure DevOps: serviceme-custom-frontend-template |
| 定制化后端模板 | Azure DevOps: serviceme-custom-backend-template |
| 前端代码规范 | serviceme-custom-frontend-template/docs/代码规范.md |




下面是一些测试用例，保留别动

产品的 logo 如何自定义？
客户要把侧边栏背景色改成深蓝色，logo 往上移一点，我怎么做？
我要给客户做一个嵌入到产品里的自定义欢迎页，挂在 /welcome 路径下，怎么开始？
我都测试了一下，看起来还可以，你自动帮我做点测试工作，包括比如把测试2，测试3 执行下去，但是有些真的要 挂载啊之类的，我知道你实际上没有一个真实的环境给你去走完这个流程，这种没关系。

