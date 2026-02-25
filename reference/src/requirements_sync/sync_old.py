#!/usr/bin/env python3
import logging
import os
import re
import sys
import textwrap
from dataclasses import dataclass
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import requests
import yaml

try:
	from dotenv import load_dotenv  # type: ignore[import]
except Exception:  # pragma: no cover - 可选依赖
	load_dotenv = None


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILE = str(PROJECT_ROOT / "config" / "azure_devops_config.yaml")
LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# 如果安装了 python-dotenv，则自动从 .env 加载环境变量（例如 AZURE_DEVOPS_PAT）
if load_dotenv is not None:
	env_path = PROJECT_ROOT / ".env"
	if env_path.exists():
		load_dotenv(str(env_path))


LOGGER = logging.getLogger("requirements_sync")
if not LOGGER.handlers:
	LOGGER.setLevel(logging.INFO)

	formatter = logging.Formatter(
		fmt="%(asctime)s [%(levelname)s] %(message)s",
		datefmt="%Y-%m-%d %H:%M:%S",
	)

	console_handler = logging.StreamHandler()
	console_handler.setFormatter(formatter)
	LOGGER.addHandler(console_handler)

	# 每周轮转一次日志，保留最近 8 个日志文件
	file_handler = TimedRotatingFileHandler(
		str(LOG_DIR / "sync.log"), when="W0", interval=1, backupCount=8
	)
	file_handler.setFormatter(formatter)
	LOGGER.addHandler(file_handler)


@dataclass
class WorkItem:
	id: int
	url: str
	title: str
	work_item_type: str
	state: str
	assigned_to: str | None
	created_by: str | None
	description: str | None


def load_config(path: str = CONFIG_FILE) -> Dict[str, Any]:
	if not os.path.exists(path):
		raise SystemExit(f"Config file not found: {path}")
	with open(path, "r", encoding="utf-8") as f:
		return yaml.safe_load(f) or {}


def get_pat(config: Dict[str, Any]) -> str:
	env_var = config.get("pat_env_var", "AZURE_DEVOPS_PAT")
	pat = os.environ.get(env_var)
	if not pat:
		message = textwrap.dedent(
			f"""
			Azure DevOps PAT not found.

			请先在 shell 中设置环境变量：

				export {env_var}='你的 Azure DevOps PAT'

			然后你可以：

				1) 在 shell 中 export 一次（当前会话）：

					export {env_var}='你的 Azure DevOps PAT'

				2) 或者在项目根目录创建 .env 文件：

					AZURE_DEVOPS_PAT='你的 Azure DevOps PAT'

				   脚本会自动从 .env 读取。
			"""
		).strip()
		LOGGER.error(message)
		raise SystemExit(message)
	return pat


def build_base_url(config: Dict[str, Any]) -> str:
	organization = config["organization"]
	project = config["project"]
	return f"https://dev.azure.com/{organization}/{project}"


def sanitize_filename_part(value: str) -> str:
	# 替换不适合文件名的字符
	value = re.sub(r"[\\/:*?\"<>|]+", "-", value)
	value = re.sub(r"\s+", "-", value).strip("-")
	return value[:80]  # 限制长度，避免文件名太长


def _iter_config_queries(config: Dict[str, Any]) -> List[Tuple[str, str]]:
	"""Return list of (query_id, query_key).

	支持两种配置方式：
	- queries:
		- id: ...
		  key: my_stories
	- 兼容旧格式：单一 query_id
	"""

	queries = config.get("queries")
	if queries:
		result: List[Tuple[str, str]] = []
		for q in queries:
			q_id = str(q["id"])
			q_key = str(q.get("key") or q_id)
			result.append((q_id, q_key))
		return result

	# fallback 旧格式
	if "query_id" in config:
		q_id = str(config["query_id"])
		return [(q_id, "default")]

	msg = "No queries configured in azure_devops_config.yaml"
	LOGGER.error(msg)
	raise SystemExit(msg)


def get_query_work_items_for_id(config: Dict[str, Any], pat: str, query_id: str) -> List[WorkItem]:
	base_url = build_base_url(config)

	api_version = "7.0"
	query_url = f"{base_url}/_apis/wit/wiql/{query_id}?api-version={api_version}"

	auth = ("", pat)
	headers = {"Content-Type": "application/json"}

	# 1. 先通过 WIQL 查询拿到 Work Item ID 列表
	resp = requests.get(query_url, auth=auth, headers=headers)
	resp.raise_for_status()
	data = resp.json()

	work_items_refs = data.get("workItems", [])
	if not work_items_refs:
		return []

	ids = [str(wi["id"]) for wi in work_items_refs]

	# 2. 用批量 API 拉取 Work Item 详细信息
	ids_param = ",".join(ids)
	fields = [
		"System.Id",
		"System.Title",
		"System.WorkItemType",
		"System.State",
		"System.AssignedTo",
		"System.CreatedBy",
		"System.Description",
	]
	fields_param = ",".join(fields)

	details_url = f"{base_url}/_apis/wit/workitems?ids={ids_param}&fields={fields_param}&api-version={api_version}"
	resp = requests.get(details_url, auth=auth, headers=headers)
	resp.raise_for_status()
	items_data = resp.json().get("value", [])

	result: List[WorkItem] = []
	for item in items_data:
		flds = item.get("fields", {})
		assigned_to = flds.get("System.AssignedTo", {}) or {}
		created_by = flds.get("System.CreatedBy", {}) or {}

		result.append(
			WorkItem(
				id=item["id"],
				url=item.get("url", ""),
				title=flds.get("System.Title", ""),
				work_item_type=flds.get("System.WorkItemType", ""),
				state=flds.get("System.State", ""),
				assigned_to=assigned_to.get("displayName") if isinstance(assigned_to, dict) else str(assigned_to) or None,
				created_by=created_by.get("displayName") if isinstance(created_by, dict) else str(created_by) or None,
				description=flds.get("System.Description"),
			)
		)

	return result


def _read_front_matter_and_body(path: str) -> Tuple[Dict[str, Any], str]:
	"""解析 markdown 文件的 YAML front-matter 和正文。

	如果没有 front-matter，则返回({}, full_content)。
	"""

	with open(path, "r", encoding="utf-8") as f:
		content = f.read()

	if not content.startswith("---\n"):
		return {}, content

	parts = content.split("\n---\n", 1)
	if len(parts) != 2:
		return {}, content

	fm_text = parts[0][4:]  # 去掉开头的 "---\n"
	body = parts[1]
	try:
		fm = yaml.safe_load(fm_text) or {}
	except yaml.YAMLError:
		fm = {}
	return fm, body


def _extract_local_notes(body: str) -> str:
	"""从正文中提取“本地备注”部分，如果不存在则返回默认模板。"""

	marker = "## 本地备注 (仅在仓库中维护)"
	idx = body.find(marker)
	if idx == -1:
		return textwrap.dedent(
			"""## 本地备注 (仅在仓库中维护)

			在这里写你的技术拆分、设计笔记、实现计划等。

			- [ ] TODO: 补充实现方案
			- [ ] TODO: 关联代码路径
			"""
		) + "\n"

	# 从 marker 开始到文件结束都视为本地备注
	return body[idx:]


def _build_front_matter(config: Dict[str, Any], wi: WorkItem, existing: Dict[str, Any], azure_deleted: bool) -> str:
	base_url = build_base_url(config)
	web_url = f"{base_url}/_workitems/edit/{wi.id}"

	fm = dict(existing)  # 保留已有自定义字段
	fm.update(
		{
			"id": wi.id,
			"title": wi.title,
			"type": wi.work_item_type,
			"state": wi.state,
			"azure_url": web_url,
			"assigned_to": wi.assigned_to or "",
			"created_by": wi.created_by or "",
			"azure_deleted": bool(azure_deleted),
		}
	)

	fm_text = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).strip()
	return f"---\n{fm_text}\n---\n\n"


def build_markdown_for_work_item(config: Dict[str, Any], wi: WorkItem, path: str, azure_deleted: bool) -> str:
	"""构建单个 Work Item 的 markdown 内容，增量更新：

	- front-matter 按最新 Azure 字段更新，同时保留自定义字段
	- 描述段落覆盖为 Azure 最新内容
	- 本地备注段落如已存在则保留，否则放入默认模板
	"""

	existing_fm: Dict[str, Any] = {}
	existing_body = ""
	if os.path.exists(path):
		existing_fm, existing_body = _read_front_matter_and_body(path)

	front_matter = _build_front_matter(config, wi, existing_fm, azure_deleted)

	desc_section = "## 描述 (来自 Azure DevOps)\n\n"
	if wi.description:
		desc_section += wi.description + "\n\n"
	else:
		desc_section += "_此 Work Item 在 Azure DevOps 中暂无描述。_\n\n"

	local_notes = _extract_local_notes(existing_body)

	title_line = f"# {wi.id} - {wi.title}\n\n"

	return front_matter + title_line + desc_section + local_notes + "\n"


def ensure_requirements_dir(config: Dict[str, Any]) -> str:
	dirname = config.get("requirements_dir", "requirements")
	if not os.path.isabs(dirname):
		dirname = str(PROJECT_ROOT / dirname)
	os.makedirs(dirname, exist_ok=True)
	return dirname


def get_output_path(config: Dict[str, Any], wi: WorkItem) -> str:
	dirname = ensure_requirements_dir(config)
	pattern = config.get("file_name_pattern", "{id}-{title}.md")
	safe_title = sanitize_filename_part(wi.title or str(wi.id))
	filename = pattern.format(id=wi.id, title=safe_title)
	return os.path.join(dirname, filename)


def pull_requirements() -> None:
	config = load_config()
	pat = get_pat(config)
	requirements_dir = ensure_requirements_dir(config)

	# 1. 拉取所有 query 的 Work Item，按 ID 聚合
	query_defs = _iter_config_queries(config)
	LOGGER.info("Configured %d querie(s). Fetching work items from Azure DevOps...", len(query_defs))

	aggregated: Dict[int, Tuple[WorkItem, Set[str]]] = {}
	for query_id, query_key in query_defs:
		LOGGER.info("Query %s (%s) - fetching work items", query_key, query_id)
		items = get_query_work_items_for_id(config, pat, query_id)
		for wi in items:
			existing = aggregated.get(wi.id)
			if existing is None:
				aggregated[wi.id] = (wi, {query_key})
			else:
				_, keys = existing
				keys.add(query_key)

	remote_ids: Set[int] = set(aggregated.keys())
	LOGGER.info("Found %d unique work item(s) across all queries.", len(remote_ids))

	# 2. 扫描本地已有文件，收集本地 id
	local_ids: Set[int] = set()
	for name in os.listdir(requirements_dir):
		if not name.endswith(".md"):
			continue
		if name in {"README.md", "index.md", "_template_story.md"}:
			continue
		path = os.path.join(requirements_dir, name)
		fm, _ = _read_front_matter_and_body(path)
		wi_id = fm.get("id")
		if isinstance(wi_id, int):
			local_ids.add(wi_id)

	deleted_ids = local_ids - remote_ids

	created_files: List[str] = []
	updated_files: List[str] = []

	# 3. 更新/创建每个远端 Work Item 对应的本地 markdown（增量，保留本地备注）
	for wi_id, (wi, _query_keys) in sorted(aggregated.items(), key=lambda x: x[0]):
		path = get_output_path(config, wi)
		existed_before = os.path.exists(path)
		content = build_markdown_for_work_item(config, wi, path, azure_deleted=False)
		with open(path, "w", encoding="utf-8") as f:
			f.write(content)
		if existed_before:
			updated_files.append(path)
			LOGGER.info("Updated local file for work item %s: %s", wi_id, path)
		else:
			created_files.append(path)
			LOGGER.info("Created local file for work item %s: %s", wi_id, path)

	# 4. 对于线上已删除的 id，仅在 front-matter 中打标记（不删除文件）
	for wi_id in sorted(deleted_ids):
		for name in os.listdir(requirements_dir):
			if not name.endswith(".md"):
				continue
			if name in {"README.md", "index.md", "_template_story.md"}:
				continue
			path = os.path.join(requirements_dir, name)
			fm, body = _read_front_matter_and_body(path)
			if fm.get("id") != wi_id:
				continue
			fm["azure_deleted"] = True
			fm_text = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).strip()
			new_content = f"---\n{fm_text}\n---\n\n" + body
			with open(path, "w", encoding="utf-8") as f:
				f.write(new_content)
			LOGGER.info("Marked as deleted online (kept locally) for work item %s: %s", wi_id, path)

	# 5. 维护 index 清单
	_update_index_file(config, requirements_dir, aggregated, remote_ids)

	# 汇总日志，方便事后回顾
	LOGGER.info(
		"Sync summary: created=%d, updated=%d, marked_deleted=%d",
		len(created_files),
		len(updated_files),
		len(deleted_ids),
	)


def _parse_existing_index(index_path: str) -> Dict[int, Tuple[str, str]]:
	"""解析已有 index.md，返回 {id: (local_progress, local_note)} 映射。

	方便在重建表格时保留这两列人工维护的信息。
	"""

	if not os.path.exists(index_path):
		return {}

	progress_map: Dict[int, Tuple[str, str]] = {}
	with open(index_path, "r", encoding="utf-8") as f:
		for line in f:
			line = line.strip()
			if not line.startswith("|"):
				continue
			if "ID" in line and "Title" in line:
				# header 行
				continue
			if set(line.replace("|", "").strip()) <= {"-"}:
				# 分隔线行
				continue

			parts = [p.strip() for p in line.strip("|").split("|")]
			if len(parts) < 8:
				continue
			try:
				wi_id = int(parts[0])
			except ValueError:
				continue
			local_progress = parts[6]
			local_note = parts[7]
			progress_map[wi_id] = (local_progress, local_note)

	return progress_map


def _update_index_file(
	config: Dict[str, Any],
	requirements_dir: str,
	aggregated: Dict[int, Tuple[WorkItem, Set[str]]],
	remote_ids: Set[int],
) -> None:
	"""根据当前远端和本地情况维护 requirements/index.md 清单。"""

	index_path = os.path.join(requirements_dir, "index.md")
	existing_progress = _parse_existing_index(index_path)

	# 再次扫描本地获取 local_ids（包括可能只有本地、线上已删除的）
	local_meta: Dict[int, Dict[str, Any]] = {}
	for name in os.listdir(requirements_dir):
		if not name.endswith(".md"):
			continue
		if name in {"README.md", "index.md", "_template_story.md"}:
			continue
		path = os.path.join(requirements_dir, name)
		fm, _ = _read_front_matter_and_body(path)
		wi_id = fm.get("id")
		if not isinstance(wi_id, int):
			continue
		local_meta[wi_id] = fm

	all_ids: List[int] = sorted(set(local_meta.keys()) | set(remote_ids))

	lines: List[str] = []
	lines.append("# 需求清单\n")
	lines.append("\n")
	lines.append("| ID | Title | Type | State | Queries | 在线状态 | 本地进度 | 本地备注 |")
	lines.append("|----|-------|------|-------|---------|----------|----------|----------|")

	for wi_id in all_ids:
		if wi_id in aggregated:
			wi, query_keys = aggregated[wi_id]
			title = wi.title
			wi_type = wi.work_item_type
			state = wi.state
			queries_str = ";".join(sorted(query_keys))
			online_status = ""  # 仍在线上
		else:
			fm = local_meta.get(wi_id, {})
			title = str(fm.get("title", ""))
			wi_type = str(fm.get("type", ""))
			state = str(fm.get("state", ""))
			queries_str = ""  # 线上已删，query 不再适用
			online_status = "线上已删除"

		local_progress, local_note = existing_progress.get(wi_id, ("", ""))

		# 简单转义竖线，避免破坏表格结构
		def esc(v: str) -> str:
			return v.replace("|", "/")

		row = "| {id} | {title} | {typ} | {state} | {queries} | {online} | {progress} | {note} |".format(
			id=wi_id,
			title=esc(title),
			typ=esc(wi_type),
			state=esc(state),
			queries=esc(queries_str),
			online=esc(online_status),
			progress=esc(local_progress),
			note=esc(local_note),
		)
		lines.append(row)

	with open(index_path, "w", encoding="utf-8") as f:
		f.write("\n".join(lines) + "\n")
	print(f"Updated index: {index_path}")

def _refresh_index() -> None:
	"""仅刷新 index 文件，不重新拉取 Azure DevOps 数据。"""
	config = load_config()
	requirements_dir = ensure_requirements_dir(config)

	# 扫描本地文件收集信息
	local_meta: Dict[int, Dict[str, Any]] = {}
	for name in os.listdir(requirements_dir):
		if not name.endswith(".md"):
			continue
		if name in {"README.md", "index.md", "_template_story.md"}:
			continue
		path = os.path.join(requirements_dir, name)
		fm, _ = _read_front_matter_and_body(path)
		wi_id = fm.get("id")
		if not isinstance(wi_id, int):
			continue
		local_meta[wi_id] = fm

	# 由于没有重新拉取，我们假设所有本地文件都是有效的
	# 构建 aggregated 结构（只有本地信息，没有 query 信息）
	aggregated: Dict[int, Tuple[WorkItem, Set[str]]] = {}
	for wi_id, fm in local_meta.items():
		# 创建一个简化的 WorkItem 对象，只包含本地信息
		class MockWorkItem:
			def __init__(self, wi_id, fm):
				self.id = wi_id
				self.url = fm.get("azure_url", "")
				self.title = fm.get("title", "")
				self.work_item_type = fm.get("type", "")
				self.state = fm.get("state", "")
				self.assigned_to = fm.get("assigned_to", "")
				self.created_by = fm.get("created_by", "")
				self.description = ""  # 本地刷新时不更新描述

		wi = MockWorkItem(wi_id, fm)
		aggregated[wi_id] = (wi, set())  # 没有 query 信息

	remote_ids = set(aggregated.keys())

	# 更新 index 文件
	_update_index_file(config, requirements_dir, aggregated, remote_ids)
	print("Index refreshed successfully.")

# ══════════════════════════════════════════════════════════════════════════════
# new 命令：在本地创建新需求
# ════════════════════════════════════════════════════════════════════════════════════════════


def _get_new_item_defaults(config: Dict[str, Any]) -> Dict[str, Any]:
    """获取新建需求的默认配置。"""
    return config.get("new_item_defaults", {
        "type": "User Story",
        "state": "New",
        "reason": "New requirement",
        "area_path": config.get("project", ""),
        "iteration_path": config.get("project", ""),
        "tags": [],
        "template": "templates/story.md",
    })


def create_new_story(title: str | None = None) -> None:
    """在本地创建一个新的需求文件。"""
    config = load_config()
    requirements_dir = ensure_requirements_dir(config)
    defaults = _get_new_item_defaults(config)

    # 确定模板路径
    template_rel = defaults.get("template", "templates/story.md")
    template_path = PROJECT_ROOT / template_rel

    if template_path.exists():
        with open(template_path, "r", encoding="utf-8") as f:
            template_content = f.read()
        fm, body = _read_front_matter_and_body(str(template_path))
    else:
        LOGGER.warning("Template not found: %s, using built-in defaults.", template_path)
        fm = {}
        body = "\n# [请填写标题]\n\n## 业务背景\n\n## 需求内容\n\n## 验收标准\n\n- [ ] 场景 1\n\n## 本地备注 (仅在仓库中维护)\n\n"

    # 合并默认值到 front-matter
    fm["id"] = None
    fm["type"] = defaults.get("type", "User Story")
    fm["state"] = defaults.get("state", "New")
    fm["reason"] = defaults.get("reason", "New requirement")
    fm["area_path"] = defaults.get("area_path", "")
    fm["iteration_path"] = defaults.get("iteration_path", "")
    fm["tags"] = defaults.get("tags", [])
    fm["azure_url"] = ""
    fm["azure_deleted"] = False

    if title:
        fm["title"] = title
        body = body.replace("[请填写标题]", title)
    else:
        fm["title"] = ""

    # 生成文件名
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = sanitize_filename_part(title or "story")
    filename = f"local-{timestamp}-{slug}.md"
    output_path = os.path.join(requirements_dir, filename)

    # 写入文件
    fm_text = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).strip()
    content = f"---\n{fm_text}\n---\n{body}"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)

    LOGGER.info("Created new local story: %s", output_path)
    print(f"\n✅ 已创建本地需求文件：{output_path}")
    print("\n请编辑该文件填写以下必填字段：")
    print("  - title: 需求标题")
    print("\n填写完成后运行 'make push' 或 'python -m requirements_sync.sync push' 推送到 Azure DevOps。")


# ══════════════════════════════════════════════════════════════════════════════
# push 命令：推送本地需求到 Azure DevOps
# ══════════════════════════════════════════════════════════════════════════════


def _validate_required_fields(fm: Dict[str, Any], config: Dict[str, Any]) -> List[str]:
    """校验必填字段，返回缺失字段列表。"""
    required = config.get("required_fields_on_create", ["title"])
    missing: List[str] = []
    for field in required:
        value = fm.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field)
    return missing


def _extract_section_content(body: str, section_name: str) -> str:
    """从 markdown body 中提取指定 ## 段落的内容。"""
    pattern = rf"^## {re.escape(section_name)}\s*\n(.*?)(?=^## |\Z)"
    match = re.search(pattern, body, re.MULTILINE | re.DOTALL)
    if match:
        return match.group(1).strip()
    return ""


def _build_description_from_sections(body: str, config: Dict[str, Any]) -> str:
    """根据配置的 description_source 从 markdown 段落拼接描述。"""
    source = config.get("description_source", "section:需求内容")
    parts: List[str] = []

    for item in source.split("+"):
        item = item.strip()
        if item.startswith("section:"):
            section_name = item[8:]
            content = _extract_section_content(body, section_name)
            if content:
                parts.append(f"<h2>{section_name}</h2>\n<p>{content}</p>")

    return "\n".join(parts) if parts else ""


def _create_work_item_on_azure(config: Dict[str, Any], pat: str, fm: Dict[str, Any], description: str) -> Dict[str, Any]:
    """调用 Azure DevOps API 创建 Work Item。"""
    base_url = build_base_url(config)
    wi_type = fm.get("type", "User Story")
    api_version = "7.0"

    # 创建 Work Item 的 URL 格式：POST /_apis/wit/workitems/$type
    # 注意：$ 是 Azure DevOps API 语法，type 需要 URL 编码（空格变成 %20）
    url = f"{base_url}/_apis/wit/workitems/${wi_type}?api-version={api_version}"

    # 构建 JSON Patch 文档
    mapping = config.get("create_mapping", {})
    operations: List[Dict[str, Any]] = []

	# 将 tags 统一转换为字符串，避免 YAML 解析为 float 等类型时拼接报错
	tags_raw = fm.get("tags", [])
	if isinstance(tags_raw, list):
		tags_value = "; ".join(str(v) for v in tags_raw)
	elif tags_raw is None:
		tags_value = ""
	else:
		tags_value = str(tags_raw)

	field_values = {
		"title": fm.get("title", ""),
		"state": fm.get("state", "New"),
		"reason": fm.get("reason", "New requirement"),
		"area_path": fm.get("area_path", ""),
		"iteration_path": fm.get("iteration_path", ""),
		"tags": tags_value,
		"description": description,
	}

    for local_field, azure_field in mapping.items():
        value = field_values.get(local_field)
        if value is not None and value != "":
            operations.append({
                "op": "add",
                "path": f"/fields/{azure_field}",
                "value": value,
            })

    auth = ("", pat)
    headers = {"Content-Type": "application/json-patch+json"}

    resp = requests.post(url, auth=auth, headers=headers, json=operations)
    try:
        resp.raise_for_status()
    except requests.HTTPError as e:
        # 打印错误响应体便于调试
        LOGGER.error("Azure API error response: %s", resp.text)
        raise
    return resp.json()


def _update_work_item_on_azure(config: Dict[str, Any], pat: str, wi_id: int, fm: Dict[str, Any], description: str) -> Dict[str, Any]:
    """调用 Azure DevOps API 更新 Work Item（仅更新 title 和添加 comment）。"""
    base_url = build_base_url(config)
    api_version = "7.0"

    url = f"{base_url}/_apis/wit/workitems/{wi_id}?api-version={api_version}"

    operations: List[Dict[str, Any]] = [
        {
            "op": "add",
            "path": "/fields/System.Title",
            "value": fm.get("title", ""),
        },
    ]

    # 如果有描述内容，更新描述
    if description:
        operations.append({
            "op": "add",
            "path": "/fields/System.Description",
            "value": description,
        })

    auth = ("", pat)
    headers = {"Content-Type": "application/json-patch+json"}

    resp = requests.patch(url, auth=auth, headers=headers, json=operations)
    resp.raise_for_status()
    return resp.json()


def push_requirements() -> None:
    """扫描本地需求文件，推送到 Azure DevOps。"""
    config = load_config()
    pat = get_pat(config)
    requirements_dir = ensure_requirements_dir(config)

    created_count = 0
    updated_count = 0
    error_count = 0

    for name in sorted(os.listdir(requirements_dir)):
        if not name.endswith(".md"):
            continue
        if name in {"README.md", "index.md", "_template_story.md"}:
            continue

        path = os.path.join(requirements_dir, name)
        fm, body = _read_front_matter_and_body(path)

        wi_id = fm.get("id")
        azure_deleted = fm.get("azure_deleted", False)

        # 跳过线上已删除的
        if azure_deleted:
            continue

        # 构建描述
        description = _build_description_from_sections(body, config)

        if wi_id is None:
            # ─────────── 本地新建，需要创建到 Azure ───────────
            missing = _validate_required_fields(fm, config)
            if missing:
                LOGGER.error(
                    "Skipping %s: missing required fields: %s",
                    name, ", ".join(missing)
                )
                print(f"❌ 跳过 {name}：缺少必填字段 {missing}")
                error_count += 1
                continue

            try:
                result = _create_work_item_on_azure(config, pat, fm, description)
                new_id = result["id"]
                new_url = f"{build_base_url(config)}/_workitems/edit/{new_id}"

                # 更新本地文件的 front-matter
                fm["id"] = new_id
                fm["azure_url"] = new_url
                fm_text = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True).strip()
                new_content = f"---\n{fm_text}\n---\n{body}"
                with open(path, "w", encoding="utf-8") as f:
                    f.write(new_content)

                # 重命名文件
                new_filename = f"{new_id}-{sanitize_filename_part(fm.get('title', str(new_id)))}.md"
                new_path = os.path.join(requirements_dir, new_filename)
                if path != new_path:
                    os.rename(path, new_path)
                    LOGGER.info("Renamed %s -> %s", path, new_path)

                LOGGER.info(
                    "Created work item %s on Azure DevOps: %s",
                    new_id, new_url
                )
                print(f"✅ 创建成功：{new_id} - {fm.get('title')}")
                created_count += 1

            except requests.HTTPError as e:
                LOGGER.error("Failed to create work item from %s: %s", name, e)
                print(f"❌ 创建失败 {name}：{e}")
                error_count += 1

        else:
            # ─────────── 已有线上 Item，更新 ───────────
            try:
                result = _update_work_item_on_azure(config, pat, wi_id, fm, description)
                LOGGER.info(
                    "Updated work item %s on Azure DevOps",
                    wi_id
                )
                print(f"✅ 更新成功：{wi_id} - {fm.get('title')}")
                updated_count += 1

            except requests.HTTPError as e:
                LOGGER.error("Failed to update work item %s: %s", wi_id, e)
                print(f"❌ 更新失败 {wi_id}：{e}")
                error_count += 1

    # 更新 index
    # 重新 pull 一次来刷新 index（简单起见）
    if created_count > 0 or updated_count > 0:
        LOGGER.info("Refreshing index after push...")
        _refresh_index()

    LOGGER.info(
        "Push summary: created=%d, updated=%d, errors=%d",
        created_count, updated_count, error_count
    )
    print(f"\n📊 推送完成：创建 {created_count}，更新 {updated_count}，失败 {error_count}")

# ══════════════════════════════════════════════════════════════════════════════
# view 命令：查看指定 Work Item 的详细信息
# ══════════════════════════════════════════════════════════════════════════════


def get_work_item_by_id(config: Dict[str, Any], pat: str, work_item_id: int) -> WorkItem | None:
    """通过 ID 获取单个 Work Item 的详细信息。"""
    base_url = build_base_url(config)
    api_version = "7.0"

    fields = [
        "System.Id",
        "System.Title",
        "System.WorkItemType",
        "System.State",
        "System.AssignedTo",
        "System.CreatedBy",
        "System.Description",
        "System.AreaPath",
        "System.IterationPath",
        "System.Tags",
        "System.Reason",
    ]
    fields_param = ",".join(fields)

    url = f"{base_url}/_apis/wit/workitems/{work_item_id}?fields={fields_param}&api-version={api_version}"

    auth = ("", pat)
    headers = {"Content-Type": "application/json"}

    try:
        resp = requests.get(url, auth=auth, headers=headers)
        resp.raise_for_status()
    except requests.HTTPError as e:
        if resp.status_code == 404:
            LOGGER.error("Work item %s not found", work_item_id)
            return None
        LOGGER.error("Failed to fetch work item %s: %s", work_item_id, e)
        raise

    item = resp.json()
    flds = item.get("fields", {})
    assigned_to = flds.get("System.AssignedTo", {}) or {}
    created_by = flds.get("System.CreatedBy", {}) or {}

    return WorkItem(
        id=item["id"],
        url=item.get("url", ""),
        title=flds.get("System.Title", ""),
        work_item_type=flds.get("System.WorkItemType", ""),
        state=flds.get("System.State", ""),
        assigned_to=assigned_to.get("displayName") if isinstance(assigned_to, dict) else str(assigned_to) or None,
        created_by=created_by.get("displayName") if isinstance(created_by, dict) else str(created_by) or None,
        description=flds.get("System.Description"),
    )


def view_story(work_item_id: int | None = None) -> None:
    """查看指定 Work Item 的详细信息。"""
    if work_item_id is None:
        print("❌ 请指定 Work Item ID")
        print("用法: make view STORY_ID=7120")
        print("   或: python -m requirements_sync view 7120")
        raise SystemExit(1)

    config = load_config()
    pat = get_pat(config)

    print(f"\n🔍 正在查询 Work Item {work_item_id}...\n")

    wi = get_work_item_by_id(config, pat, work_item_id)
    if wi is None:
        print(f"❌ Work Item {work_item_id} 不存在或无权访问")
        raise SystemExit(1)

    base_url = build_base_url(config)
    web_url = f"{base_url}/_workitems/edit/{wi.id}"

    # 格式化展示
    print("═" * 80)
    print(f"📋 Work Item #{wi.id}")
    print("═" * 80)
    print(f"\n标题: {wi.title}")
    print(f"类型: {wi.work_item_type}")
    print(f"状态: {wi.state}")
    if wi.assigned_to:
        print(f"负责人: {wi.assigned_to}")
    if wi.created_by:
        print(f"创建人: {wi.created_by}")
    print(f"\n链接: {web_url}")

    if wi.description:
        print(f"\n描述:\n{'-' * 80}")
        # 移除 HTML 标签，简单展示
        import html
        from html.parser import HTMLParser

        class HTMLStripper(HTMLParser):
            def __init__(self):
                super().__init__()
                self.reset()
                self.strict = False
                self.convert_charrefs = True
                self.text = []

            def handle_data(self, d):
                self.text.append(d)

            def get_data(self):
                return ''.join(self.text)

        stripper = HTMLStripper()
        try:
            stripper.feed(wi.description)
            clean_text = stripper.get_data().strip()
            print(clean_text if clean_text else "(无描述内容)")
        except Exception:
            # 如果解析失败，直接展示原始内容
            print(wi.description)
    else:
        print(f"\n描述: (无)")

    print("\n" + "═" * 80)

    LOGGER.info("Viewed work item %s: %s", wi.id, wi.title)


def main(argv: List[str] | None = None) -> None:
	if argv is None:
		argv = sys.argv

	if len(argv) < 2:
		print(
			"Usage: python -m requirements_sync.sync pull|new|push|index|view",
			"\n目前实现：pull(拉取需求)，new(新建)，push(推送)，index(刷新索引)，view(查看指定需求)。",
		)
		raise SystemExit(1)

	command = argv[1]
	if command == "pull":
		pull_requirements()
	elif command == "new":
		title = argv[2] if len(argv) > 2 else None
		create_new_story(title)
	elif command == "push":
		push_requirements()
	elif command == "index":
		_refresh_index()
	elif command == "view":
		work_item_id = int(argv[2]) if len(argv) > 2 else None
		view_story(work_item_id)


if __name__ == "__main__":  # pragma: no cover
	main(sys.argv)
