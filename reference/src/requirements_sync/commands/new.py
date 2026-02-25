"""new 命令：在本地创建新需求。"""
import os
from datetime import datetime
from typing import Any, Dict

import yaml

from ..config import LOGGER, PROJECT_ROOT, load_config
from ..file_utils import ensure_requirements_dir, read_front_matter_and_body, sanitize_filename_part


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
		fm, body = read_front_matter_and_body(str(template_path))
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
	print("\n填写完成后运行 'make push' 或 'python -m requirements_sync push' 推送到 Azure DevOps。")
