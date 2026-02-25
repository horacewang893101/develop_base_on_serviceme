# requirement_for_next


## 需求索引自动化更新逻辑

1. 索引更新时仅处理有变更的需求条目（如 summary 字段变动或新建需求）。
2. 保留所有历史条目的“概述”内容，避免误删或批量覆盖。
3. 新增需求时自动补充“概述”，但不影响其他条目。
4. 支持手动修正单条索引内容。
5. 索引生成脚本优先读取本地需求文件的 summary 字段，仅在有明确变更时才更新索引。


需求内容应采用直接、明确、可执行的风格，突出“做什么”，避免冗长背景和抽象描述。建议：

1. 用简明条目列出要实现的功能点。
2. 每条说明应具体、可落地，避免泛泛而谈。
3. 重点写清楚“要做什么”，而不是“为什么做”或“怎么做”。
4. 结果、交付标准、闭环要求要明确。
5. 如有多目标/多场景，分条列出。

示例：

1. 支持 Agent 在平台内直接调用图片生成、图片编辑、视频生成三类模型能力，覆盖基础编排、高级编排（含带 UI）。
2. 图片生成：用户输入文本描述，系统生成图片，支持对话触发和编排节点触发，结果可预览、可下载。
3. 图片编辑：用户上传图片并输入编辑指令，系统生成新图片，支持对话和编排节点触发，结果可预览、可下载。
4. 视频生成：用户输入文本描述，系统生成短视频，支持异步任务，生成中可见状态，支持取消，结果可预览、可下载。
5. 所有生成产物（图片/视频）自动沉淀到个人知识库对应目录，目录不存在时自动创建，产物可追溯到生成任务。
6. 支持按租户/组织/角色配置媒体生成能力权限，视频生成能力可单独开关。
7. 生成任务、产物、操作全程可追溯，满足企业审计和治理要求。
8. 失败场景需有清晰提示和建议动作（如重试、调整参数等）。
9. 节点输出必须可被下游节点引用，运行记录中可追溯每次任务状态与产物。

基于 VS Code + Python，同步和维护 Azure DevOps (SERVICEME-NEXT) 的需求（Story 等），并在本地用 Markdown 管理。

## 初次配置

1. 安装依赖（二选一）：

   ```bash
   # 使用 pip
   make init

   # 或使用 uv
   make uv-sync
   ```

2. 在 Azure DevOps 中创建好查询并记录 Query ID，配置到 `azure_devops_config.yaml`。

3. 设置 Azure DevOps PAT：

   ```bash
   # 方式一：环境变量
   export AZURE_DEVOPS_PAT="你的 Azure DevOps PAT"

   # 方式二：在项目根目录创建 .env 文件
   echo 'AZURE_DEVOPS_PAT=你的PAT' > .env
   ```

## 常用命令

```bash
make help         # 查看所有命令
make pull         # 从 Azure DevOps 拉取需求到本地
make new          # 在本地创建一个新需求
make push         # 智能推送：仅推送修改/新建的文件
make push-all     # 全量推送：推送所有本地需求文件
make index        # 仅刷新本地需求索引（不拉取远程数据）
make view STORY_ID=7120  # 查看指定 Work Item 的详细信息
make wiki ARGS='--url <url>'  # 查看/搜索 Wiki 内容
make test         # 运行测试
```

## 工作流

### 1. 拉取远端需求

```bash
make pull
```

- 从配置的 Query 拉取所有 Work Item
- 为每个 Item 生成/更新 Markdown 文件（保留你的本地备注）
- 自动维护 `requirements/index.md` 总清单
- 线上已删除的 Item 会被标记，但本地文件不会删除

### 2. 创建新需求

```bash
make new
# 或指定标题
python -m requirements_sync new "我的新需求"
```

- 基于模板创建本地 Markdown 文件
- 文件名形如 `local-20260202-120000-xxx.md`
- 填写 `title` 等必填字段后再推送

### 3. 推送到 Azure DevOps

#### 智能推送（推荐）

```bash
make push
```

**Smart Push 特性**：
- ✅ **自动检测变更**：基于 Git 状态，只推送修改过的文件
- ✅ **大幅提速**：不再每次推送全部 150+ 个文件
- ✅ **支持中文文件名**：完美处理 UTF-8 编码的文件名
- ✅ **灵活的 Git 工作流**：
  - 不需要 `git add` 也能检测到修改（unstaged changes）
  - 执行 `git add` 后同样正常工作（staged changes）
  - 新建文件（`id: null`）自动推送

**检测规则**：
- Git tracked 文件：检测 `git diff HEAD` 的变更
- Git untracked 文件：检测新增和 `id: null` 的文件
- 无变更时：不推送任何内容

#### 全量推送

```bash
make push-all
```

- 推送 requirements 目录下的**所有**本地文件
- 适用场景：首次同步、批量修复、强制刷新
- 耗时较长（150+ 个文件约需 2-3 分钟）

###Git 工作流程

### 推荐工作流

```bash
# 1. 修改需求文件
vim requirements/7805-Databricks-Table-Metadata-接入-SERVICEME---技术实现方案.md

# 2. (可选) 使用你习惯的 git add
git add .

# 3. Smart push - 只推送修改的文件
make push

# 4. 提交到 git
git commit -m "更新需求 7805"
git push
```

### Git 追踪策略

- ✅ `requirements/` 目录已加入 Git 追踪
- ✅ Smart push 依赖 Git 检测文件变更
- ✅ 建议定期提交需求文件到 Git（便于版本管理和协作）

## 目录结构

```
├── src/requirements_sync/   # 核心代码
│   ├── commands/           # 命令模块（pull, push, new, view）
│   ├── api.py             # Azure DevOps API 封装
│   ├── config.py          # 配置加载
│   ├── file_utils.py      # 文件操作工具
│   └── models.py          # 数据模型
├── requirements/            # 需求 Markdown 文件（已纳入 Git）
- Description 保持 **Markdown 格式**（Azure DevOps 原生支持）

### 4. 查看指定需求详情

```bash
make view STORY_ID=7120
```

- 从 Azure DevOps 获取指定 Work Item 的详细信息
- 展示标题、类型、状态、负责人、描述等
- 只读操作，不会修改任何内容
- 适合在创建关联需求前获取上下文

### 5. 查看或搜索 Wiki

```bash
# 通过 URL 查看页面
make wiki ARGS='--url https://dev.azure.com/medalsoftinc/SERVICEME-NEXT/_wiki/wikis/SERVICEME-NEXT.wiki/197/home-page'

# 通过 page id 查看页面
make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 197'

# 关键词搜索（扫描一定数量页面）
make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --search 关键字 --max-pages 200 --limit 20'
```

### 6. 刷新需求索引

```bash
make index
```

## 功能特性

### ✅ 已实现

- **双向同步**：Azure DevOps ↔ 本地 Markdown
- **Smart Push**：智能检测变更，只推送修改的文件
- **Markdown 原生支持**：Azure DevOps 完美显示 Markdown 格式（保留换行、列表、标题等）
- **中文文件名支持**：完美处理 UTF-8 编码的文件名
- **本地备注保护**：Pull 时保留本地的 `本地备注` 段落
- **自动索引维护**：自动生成和更新 `requirements/index.md`
- **灵活的 Git 工作流**：支持 staged/unstaged 两种状态
- **Work Item 查看**：查看指定需求的详细信息（`make view`）
- **Wiki 访问**：查看/搜索 Azure DevOps Wiki 内容（`make wiki`）
- **日志轮转**：按周自动轮转日志文件

### 🔄 设计原则

- **Markdown 优先**：本地使用 Markdown 管理，充分利用编辑器和版本控制
- **Git 友好**：需求文件纳入 Git 管理，便于协作和版本追溯
- **性能优化**：Smart Push 避免不必要的全量推送
- **数据安全**：本地备注永不上传，PAT 不入库

## 故障排查

### Smart Push 未检测到变更

确认 `requirements/` 目录已提交到 Git：
```bash
git status requirements/
# 应该显示已追踪的文件，而非 "Untracked files"
```

### 中文文件名显示乱码

检查 Git 配置：
```bash
git config core.quotePath false  # 全局禁用路径转义
```

### Azure DevOps 显示换行丢失

确认使用最新版本（已修复）：
- Description 使用 Markdown 格式（非 HTML）
- Azure DevOps 原生支持 Markdown 渲染

## License

MIT

- 仅基于本地文件重新生成 `requirements/index.md`
- 不访问 Azure DevOps，不拉取最新数据
- 适合在本地编辑后快速更新索引

## 目录结构

```
├── src/requirements_sync/   # 核心代码
├── requirements/            # 需求 Markdown 文件
│   └── index.md            # 总清单（自动维护）
├── templates/               # 模板文件
│   └── story.md            # 新建需求模板
├── config/                  # 配置文件
│   └── azure_devops_config.yaml
├── logs/                   # 同步日志（按周轮转）
├── docs/                   # 文档
│   └── ai-guidelines.md    # AI 修改规范
└── .env                    # PAT 等敏感信息（已 gitignore）
```

## 配置说明

详见 [config/azure_devops_config.yaml](config/azure_devops_config.yaml)：

- `queries`: 要同步的 Azure DevOps Query 列表
- `new_item_defaults`: 新建需求的默认值
- `required_fields_on_create`: 推送前必填的字段
- `create_mapping`: 本地字段到 Azure 字段的映射
- `description_source`: 从哪些 Markdown 段落拼接 Description
