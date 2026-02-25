"""Azure DevOps API 调用模块。"""
from typing import Any, Dict, List, Optional

import requests

from .config import LOGGER, build_base_url
from .models import WorkItem


def get_query_work_items_for_id(config: Dict[str, Any], pat: str, query_id: str) -> List[WorkItem]:
	"""通过 Query ID 获取 Work Items 列表。"""
	base_url = build_base_url(config)
	api_version = "7.0"
	query_url = f"{base_url}/_apis/wit/wiql/{query_id}?api-version={api_version}"

	auth = ("", pat)
	headers = {"Content-Type": "application/json"}

	# 1. 通过 WIQL 查询获取 Work Item ID 列表
	resp = requests.get(query_url, auth=auth, headers=headers)
	resp.raise_for_status()
	data = resp.json()

	work_items_refs = data.get("workItems", [])
	if not work_items_refs:
		return []

	ids = [str(wi["id"]) for wi in work_items_refs]

	# 2. 批量获取 Work Item 详细信息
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


def create_work_item(config: Dict[str, Any], pat: str, fm: Dict[str, Any], description: str) -> Dict[str, Any]:
	"""调用 Azure DevOps API 创建 Work Item。"""
	base_url = build_base_url(config)
	wi_type = fm.get("type", "User Story")
	api_version = "7.0"

	url = f"{base_url}/_apis/wit/workitems/${wi_type}?api-version={api_version}"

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
		# 不设置 reason，让 Azure DevOps 根据 state 自动推导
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
		LOGGER.error("Azure API error response: %s", resp.text)
		raise
	return resp.json()


def update_work_item(config: Dict[str, Any], pat: str, wi_id: int, fm: Dict[str, Any], description: str) -> Dict[str, Any]:
	"""调用 Azure DevOps API 更新 Work Item。"""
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


def list_wikis(config: Dict[str, Any], pat: str) -> List[Dict[str, Any]]:
	"""List available wikis in the project."""
	base_url = build_base_url(config)
	api_version = "7.0"
	url = f"{base_url}/_apis/wiki/wikis?api-version={api_version}"

	auth = ("", pat)
	headers = {"Content-Type": "application/json"}

	resp = requests.get(url, auth=auth, headers=headers)
	resp.raise_for_status()
	return resp.json().get("value", [])


def list_wiki_pages(
	config: Dict[str, Any],
	pat: str,
	wiki_id: str,
	recursion_level: str = "full",
	continuation_token: Optional[str] = None,
) -> Dict[str, Any]:
	"""List wiki pages metadata with optional continuation token."""
	base_url = build_base_url(config)
	api_version = "7.0"
	url = f"{base_url}/_apis/wiki/wikis/{wiki_id}/pages?recursionLevel={recursion_level}&api-version={api_version}"
	if continuation_token:
		url += f"&continuationToken={continuation_token}"

	auth = ("", pat)
	headers = {"Content-Type": "application/json"}

	resp = requests.get(url, auth=auth, headers=headers)
	resp.raise_for_status()
	return resp.json()


def get_wiki_page_by_path(
	config: Dict[str, Any],
	pat: str,
	wiki_id: str,
	page_path: str,
	include_content: bool = True,
) -> Dict[str, Any]:
	"""Get a wiki page by path."""
	base_url = build_base_url(config)
	api_version = "7.0"
	path = page_path if page_path.startswith("/") else f"/{page_path}"
	include_content_str = "true" if include_content else "false"
	url = (
		f"{base_url}/_apis/wiki/wikis/{wiki_id}/pages"
		f"?path={path}&includeContent={include_content_str}&api-version={api_version}"
	)

	auth = ("", pat)
	headers = {"Content-Type": "application/json"}

	resp = requests.get(url, auth=auth, headers=headers)
	resp.raise_for_status()
	return resp.json()


def get_wiki_page_by_id(
	config: Dict[str, Any],
	pat: str,
	wiki_id: str,
	page_id: int,
	include_content: bool = True,
) -> Dict[str, Any]:
	"""Get a wiki page by page id."""
	base_url = build_base_url(config)
	api_version = "7.0"
	include_content_str = "true" if include_content else "false"
	url = (
		f"{base_url}/_apis/wiki/wikis/{wiki_id}/pages/{page_id}"
		f"?includeContent={include_content_str}&api-version={api_version}"
	)

	auth = ("", pat)
	headers = {"Content-Type": "application/json"}

	resp = requests.get(url, auth=auth, headers=headers)
	resp.raise_for_status()
	return resp.json()
