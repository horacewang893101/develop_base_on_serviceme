"""view 命令：查看指定 Work Item 的详细信息。"""
from html.parser import HTMLParser

from ..api import get_work_item_by_id
from ..config import LOGGER, build_base_url, get_pat, load_config


class HTMLStripper(HTMLParser):
	"""HTML 标签移除器。"""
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
		stripper = HTMLStripper()
		try:
			stripper.feed(wi.description)
			clean_text = stripper.get_data().strip()
			print(clean_text if clean_text else "(无描述内容)")
		except Exception:
			print(wi.description)
	else:
		print(f"\n描述: (无)")

	print("\n" + "═" * 80)

	LOGGER.info("Viewed work item %s: %s", wi.id, wi.title)
