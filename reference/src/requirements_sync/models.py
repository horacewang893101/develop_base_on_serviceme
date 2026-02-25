"""数据模型定义。"""
from dataclasses import dataclass


@dataclass
class WorkItem:
	"""Azure DevOps Work Item 数据模型。"""
	id: int
	url: str
	title: str
	work_item_type: str
	state: str
	assigned_to: str | None
	created_by: str | None
	description: str | None
