"""index 命令：刷新本地需求索引。"""
import os
from typing import Any, Dict, Set

from ..config import load_config
from ..file_utils import ensure_requirements_dir, read_front_matter_and_body
from ..models import WorkItem


def refresh_index() -> None:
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
		fm, _ = read_front_matter_and_body(path)
		wi_id = fm.get("id")
		if not isinstance(wi_id, int):
			continue
		local_meta[wi_id] = fm

	# 构建 aggregated 结构（只有本地信息）
	aggregated: Dict[int, tuple[WorkItem, Set[str]]] = {}
	for wi_id, fm in local_meta.items():
		class MockWorkItem:
			def __init__(self, wi_id, fm):
				self.id = wi_id
				self.url = fm.get("azure_url", "")
				self.title = fm.get("title", "")
				self.work_item_type = fm.get("type", "")
				self.state = fm.get("state", "")
				self.assigned_to = fm.get("assigned_to", "")
				self.created_by = fm.get("created_by", "")
				self.description = ""

		wi = MockWorkItem(wi_id, fm)
		aggregated[wi_id] = (wi, set())

	remote_ids = set(aggregated.keys())

	# 更新 index 文件
	from .pull import _update_index_file
	_update_index_file(config, requirements_dir, aggregated, remote_ids)
	print("Index refreshed successfully.")
