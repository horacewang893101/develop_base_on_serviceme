---
name: query-requirements
description: >
  查询 ServiceMe-NEXT 产品需求（Work Items）。当用户询问"有没有关于 XX 的需求"、
  "找一下 XX 功能的需求"、"XX 需求的详细内容是什么"、"有哪些 YY 相关的 Story"
  等问题时，使用本技能直接从 Azure DevOps 查询并返回相关需求。
---

# Query Requirements 技能

## 适用场景

| 用户问题 | 执行动作 |
|---------|---------|
| "有没有关于长期记忆的需求" | 按关键词搜索 Azure DevOps |
| "找下 SSO 相关的需求" | 按关键词搜索 |
| "7699 号需求是什么内容" | 按 ID 查看具体需求 |
| "有哪些 Knowledge 相关的需求" | 按关键词搜索 |

---

## 使用方法

脚本位于 `.github/skills/query-requirements/scripts/query_requirements.py`，在**项目根目录**运行。

### 搜索需求（最常用）

```bash
# 按关键词全文搜索（覆盖标题和描述）
python .github/skills/query-requirements/scripts/query_requirements.py --search "长期记忆"

# 限制返回数量
python .github/skills/query-requirements/scripts/query_requirements.py --search "SSO" --limit 5
```

### 查看具体需求

```bash
# 按 Work Item ID 查看详细内容（含完整描述）
python .github/skills/query-requirements/scripts/query_requirements.py --id 6236
```

---

## 前置条件

`.env` 文件中需配置 `AZURE_DEVOPS_PAT`。

---

## 输出格式

搜索结果格式：
```
找到 N 条匹配需求（关键词: "XX"）

#6236  [User Story] [Active]
标题: [4.2-4.3][Knowledge]-长期记忆工具
链接: https://dev.azure.com/...
摘要: ...关键词上下文摘要...
────────────────────────────────────────
```

查看单条需求时，输出完整 Markdown 内容。
