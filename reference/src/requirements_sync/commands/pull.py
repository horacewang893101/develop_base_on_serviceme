"""pull 命令：从 Azure DevOps 拉取需求到本地。"""
import os
from typing import Any, Dict, List, Set, Tuple

import yaml

from ..api import get_query_work_items_for_id
from ..config import LOGGER, get_pat, load_config
from ..file_utils import (
	build_markdown_for_work_item,
	ensure_requirements_dir,
	get_output_path,
	read_front_matter_and_body,
)
from ..models import WorkItem


def _iter_config_queries(config: Dict[str, Any]) -> List[Tuple[str, str]]:
	"""Return list of (query_id, query_key)."""
	queries = config.get("queries")
	if queries:
		result: List[Tuple[str, str]] = []
		for q in queries:
			q_id = str(q["id"])
			q_key = str(q.get("key") or q_id)
			result.append((q_id, q_key))
		return result

	if "query_id" in config:
		q_id = str(config["query_id"])
		return [(q_id, "default")]

	msg = "No queries configured in azure_devops_config.yaml"
	LOGGER.error(msg)
	raise SystemExit(msg)


def _update_index_file(
	config: Dict[str, Any],
	requirements_dir: str,
	aggregated: Dict[int, Tuple[WorkItem, Set[str]]],
	remote_ids: Set[int],
) -> None:
	"""维护 requirements/index.md 清单。"""
	from ..file_utils import parse_existing_index

	index_path = os.path.join(requirements_dir, "index.md")
	existing_progress = parse_existing_index(index_path)

	local_meta: Dict[int, Dict[str, Any]] = {}
	for name in os.listdir(requirements_dir):
		if not name.endswith(".md"):
			continue
		if name in {"README.md", "index.md", "_template_story.md"}:
			continue
		path = os.path.join(requirements_dir, name)
		fm, _ = read_front_matter_and_body(path)
		wi_id = fm.get("id")
		if not isinstance(wi_id, int):
			continue
		local_meta[wi_id] = fm

	all_ids: List[int] = sorted(set(local_meta.keys()) | set(remote_ids))

	lines: List[str] = []
	lines.append("# 需求清单\n")
	lines.append("\n")
	# 列结构：ID / 标题 / 概述 / 类型 / 状态 / 所属查询 / 在线状态 / 本地进度 / 本地备注
	lines.append("| ID | Title | 概述 | Type | State | Queries | 在线状态 | 本地进度 | 本地备注 |")
	lines.append("|----|-------|------|------|-------|---------|----------|----------|----------|")

	for wi_id in all_ids:
		# 默认从本地 front matter 读取概述（未来可以在 fm 中增加 summary 字段）
		local_fm = local_meta.get(wi_id, {})
		summary = str(local_fm.get("summary", ""))

		if wi_id in aggregated:
			wi, query_keys = aggregated[wi_id]
			title = wi.title
			wi_type = wi.work_item_type
			state = wi.state
			queries_str = ";".join(sorted(query_keys))
			online_status = ""
		else:
			fm = local_fm
			title = str(fm.get("title", ""))
			wi_type = str(fm.get("type", ""))
			state = str(fm.get("state", ""))
			queries_str = ""
			online_status = "线上已删除"

		local_progress, local_note = existing_progress.get(wi_id, ("", ""))

		def esc(v: str) -> str:
			return v.replace("|", "/")

		row = "| {id} | {title} | {summary} | {typ} | {state} | {queries} | {online} | {progress} | {note} |".format(
			id=wi_id,
			title=esc(title),
			summary=esc(summary),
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


def pull_requirements() -> None:
	"""从 Azure DevOps 拉取需求到本地。"""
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

	# 2. 扫描本地已有文件
	local_ids: Set[int] = set()
	for name in os.listdir(requirements_dir):
		if not name.endswith(".md"):
			continue
		if name in {"README.md", "index.md", "_template_story.md"}:
			continue
		path = os.path.join(requirements_dir, name)
		fm, _ = read_front_matter_and_body(path)
		wi_id = fm.get("id")
		if isinstance(wi_id, int):
			local_ids.add(wi_id)

	deleted_ids = local_ids - remote_ids

	created_files: List[str] = []
	updated_files: List[str] = []

	# 3. 更新/创建每个远端 Work Item 对应的本地 markdown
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

	# 4. 对于线上已删除的 id，仅在 front-matter 中打标记
	for wi_id in sorted(deleted_ids):
		for name in os.listdir(requirements_dir):
			if not name.endswith(".md"):
				continue
			if name in {"README.md", "index.md", "_template_story.md"}:
				continue
			path = os.path.join(requirements_dir, name)
			fm, body = read_front_matter_and_body(path)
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

	LOGGER.info(
		"Sync summary: created=%d, updated=%d, marked_deleted=%d",
		len(created_files),
		len(updated_files),
		len(deleted_ids),
	)
