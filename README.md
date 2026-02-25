# develop_base_on_serviceme

**ServiceMe 定制化交付基础工具包**

帮助交付工程师基于 ServiceMe GenAI 平台，快速开发客户定制化需求。

## 快速开始

### 1. 配置 PAT

```bash
cp .env.example .env
# 编辑 .env，填入你的 Azure DevOps PAT
```

### 2. 安装依赖

```bash
uv sync
```

### 3. 查询 Wiki

```bash
# 查看定制化开发速查清单
make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 241'

# 搜索关键词
make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --search 主题'

# 查看所有命令
make help
```

## 项目结构

```
develop_base_on_serviceme/
├── .github/skills/
│   ├── serviceme-dev/     # 主技能：定制化开发辅助指南
│   ├── spec-flow/         # 结构化开发工作流
│   └── using-superpowers/ # 技能调用元规则
├── src/serviceme_dev/     # Python 工具包
│   ├── api.py             # Azure DevOps Wiki API
│   ├── config.py          # 配置加载与日志
│   ├── sync.py            # 命令入口
│   └── commands/
│       └── wiki.py        # wiki 查看/搜索命令
├── config/
│   └── serviceme_config.yaml   # 组织/项目/Wiki 配置
├── logs/                  # 运行日志（自动创建）
├── .env.example           # PAT 配置模板
├── Makefile               # make wiki / make help
└── pyproject.toml         # uv 依赖管理
```

## Skills（AI 辅助）

本项目为 GitHub Copilot / Claude 等 AI 助手提供了技能文件（`.github/skills/`），让 AI 助手能够：

- 理解定制化开发场景和平台能力边界
- 自动查询 Wiki 获取最新文档
- 按结构化流程（spec-flow）规划开发任务
