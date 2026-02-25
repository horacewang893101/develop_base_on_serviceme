"""文件操作和 Markdown 处理模块。"""
import os
import re
import textwrap
from typing import Any, Dict, List, Tuple

import yaml

from .config import LOGGER, PROJECT_ROOT, build_base_url
from .models import WorkItem


def sanitize_filename_part(value: str) -> str:
	"""清理文件名中的非法字符。"""
	value = re.sub(r"[\\/:*?\"<>|]+", "-", value)
	value = re.sub(r"\s+", "-", value).strip("-")
	return value[:80]


def read_front_matter_and_body(path: str) -> Tuple[Dict[str, Any], str]:
	"""解析 Markdown 文件的 YAML front-matter 和正文。"""
	with open(path, "r", encoding="utf-8") as f:
		content = f.read()

	if not content.startswith("---\n"):
		return {}, content

	parts = content.split("\n---\n", 1)
	if len(parts) != 2:
		return {}, content

	fm_text = parts[0][4:]
	body = parts[1]
	try:
		fm = yaml.safe_load(fm_text) or {}
	except yaml.YAMLError:
		fm = {}
	return fm, body


def extract_local_notes(body: str) -> str:
	"""从正文中提取本地备注部分。"""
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
	return body[idx:]


def build_front_matter(config: Dict[str, Any], wi: WorkItem, existing: Dict[str, Any], azure_deleted: bool) -> str:
	"""构建 YAML front-matter。"""
	base_url = build_base_url(config)
	web_url = f"{base_url}/_workitems/edit/{wi.id}"

	fm = dict(existing)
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
	"""构建完整的 Markdown 内容（增量更新）。"""
	existing_fm: Dict[str, Any] = {}
	existing_body = ""
	if os.path.exists(path):
		existing_fm, existing_body = read_front_matter_and_body(path)

	front_matter = build_front_matter(config, wi, existing_fm, azure_deleted)

	desc_section = "## 描述 (来自 Azure DevOps)\n\n"
	if wi.description:
		desc_section += wi.description + "\n\n"
	else:
		desc_section += "_此 Work Item 在 Azure DevOps 中暂无描述。_\n\n"

	local_notes = extract_local_notes(existing_body)
	title_line = f"# {wi.id} - {wi.title}\n\n"

	return front_matter + title_line + desc_section + local_notes + "\n"


def ensure_requirements_dir(config: Dict[str, Any]) -> str:
	"""确保 requirements 目录存在。"""
	dirname = config.get("requirements_dir", "requirements")
	if not os.path.isabs(dirname):
		dirname = str(PROJECT_ROOT / dirname)
	os.makedirs(dirname, exist_ok=True)
	return dirname


def get_output_path(config: Dict[str, Any], wi: WorkItem) -> str:
	"""获取 Work Item 对应的本地文件路径。"""
	dirname = ensure_requirements_dir(config)
	pattern = config.get("file_name_pattern", "{id}-{title}.md")
	safe_title = sanitize_filename_part(wi.title or str(wi.id))
	filename = pattern.format(id=wi.id, title=safe_title)
	return os.path.join(dirname, filename)


def extract_section_content(body: str, section_name: str) -> str:
	"""从 Markdown 正文中提取指定段落的内容。"""
	pattern = rf"^## {re.escape(section_name)}\s*\n(.*?)(?=^## |\Z)"
	match = re.search(pattern, body, re.MULTILINE | re.DOTALL)
	if match:
		return match.group(1).strip()
	return ""


def build_description_from_sections(body: str, config: Dict[str, Any]) -> str:
	"""根据配置从 Markdown 段落拼接描述（保持 Markdown 格式）。
	
	Azure DevOps 原生支持 Markdown，直接返回 Markdown 文本即可。
	"""
	source = config.get("description_source", "section:需求内容")
	parts: List[str] = []

	for item in source.split("+"):
		item = item.strip()
		if item.startswith("section:"):
			section_name = item[8:]
			content = extract_section_content(body, section_name)
			if content:
				# 保持原始 Markdown 格式（Azure DevOps 原生支持）
				section_markdown = f"## {section_name}\n\n{content}\n"
				parts.append(section_markdown)

	return "\n".join(parts) if parts else ""


def parse_existing_index(index_path: str) -> Dict[int, Tuple[str, str]]:
	"""解析已有 index.md，返回本地进度和备注映射。"""
	if not os.path.exists(index_path):
		return {}

	progress_map: Dict[int, Tuple[str, str]] = {}
	with open(index_path, "r", encoding="utf-8") as f:
		for line in f:
			line = line.strip()
			if not line.startswith("|"):
				continue
			if "ID" in line and "Title" in line:
				continue
			if set(line.replace("|", "").strip()) <= {"-"}:
				continue

			parts = [p.strip() for p in line.strip("|").split("|")]
			# 兼容旧版（无“概述”列，8 列）和新版（含“概述”列，9 列）两种结构
			if len(parts) < 8:
				continue
			try:
				wi_id = int(parts[0])
			except ValueError:
				continue
			# 旧版：| ID | Title | Type | State | Queries | 在线状态 | 本地进度 | 本地备注 |
			# 新版：| ID | Title | 概述 | Type | State | Queries | 在线状态 | 本地进度 | 本地备注 |
			if len(parts) >= 9:
				local_progress = parts[7]
				local_note = parts[8]
			else:
				local_progress = parts[6]
				local_note = parts[7]
			progress_map[wi_id] = (local_progress, local_note)

	return progress_map
