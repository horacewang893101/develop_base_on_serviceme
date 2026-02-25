# develop_base_on_serviceme

**ServiceMe 定制化交付 GitHub Copilot Skills 工具包**

为交付工程师提供一组 GitHub Copilot Skills，帮助基于 ServiceMe GenAI 平台快速开发客户定制化需求。

> 本项目为纯 Skills 架构，除 Skills 文件外不包含其他业务代码。

## 快速开始

### 1. 配置 PAT

```bash
cp .env.example .env
# 编辑 .env，填入你的 Azure DevOps PAT
# AZURE_DEVOPS_PAT=<your-pat>
```

### 2. 安装依赖（部分 skill 脚本需要）

```bash
uv sync
```

## 项目结构

```
develop_base_on_serviceme/
├── .github/skills/
│   ├── serviceme-dev/         # Wiki 查询：查看/搜索 Azure DevOps Wiki
│   │   └── scripts/wiki.py
│   ├── custom-css/            # CSS 定制化项目脚手架
│   │   ├── assets/            # 模板文件（custom.css / nginx conf / docker-compose）
│   │   └── scripts/new_css.py
│   ├── custom-frontend/       # 前端定制化项目脚手架
│   │   └── scripts/new_frontend.py
│   └── query-requirements/    # 需求查询：直接从 Azure DevOps 搜索工作项
│       └── scripts/query_requirements.py
├── config/
│   └── serviceme_config.yaml  # 组织/项目/Wiki/模板仓库配置
├── .env.example               # PAT 配置模板
└── pyproject.toml             # uv 依赖管理（requests / PyYAML / python-dotenv）
```

## Skills 说明

| Skill | 功能 |
|---|---|
| `serviceme-dev` | 查询 Azure DevOps Wiki，获取定制化开发文档 |
| `custom-css` | 一键生成 CSS 定制化项目的目录结构和配置文件 |
| `custom-frontend` | 从官方模板克隆前端定制化项目并完成初始配置 |
| `query-requirements` | 按关键词或 ID 从 Azure DevOps 搜索需求工作项 |

每个 Skill 的详细说明见各自 `SKILL.md`。
