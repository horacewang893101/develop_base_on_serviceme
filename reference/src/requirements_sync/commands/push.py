"""push 命令：推送本地需求到 Azure DevOps。"""
import os
import subprocess
from typing import Any, Dict, List, Set

import yaml

from ..api import create_work_item, update_work_item
from ..config import LOGGER, PROJECT_ROOT, build_base_url, get_pat, load_config
from ..file_utils import (
	build_description_from_sections,
	ensure_requirements_dir,
	read_front_matter_and_body,
	sanitize_filename_part,
)


def _validate_required_fields(fm: Dict[str, Any], config: Dict[str, Any]) -> List[str]:
	"""校验必填字段。"""
	required = config.get("required_fields_on_create", ["title"])
	missing: List[str] = []
	for field in required:
		value = fm.get(field)
		if value is None or (isinstance(value, str) and not value.strip()):
			missing.append(field)
	return missing


def _get_git_changed_files(requirements_dir: str) -> Set[str]:
	"""获取 git 中有变更的文件（相对于 HEAD）。
	
	包括：
	- staged 的文件（新增 A / 修改 M）
	- unstaged 的文件（修改 M）
	- untracked 的文件
	
	不包括：
	- 已删除的文件（D）—— 删除的文件本地不存在，不需要 push
	"""
	try:
		requirements_rel = os.path.relpath(requirements_dir, PROJECT_ROOT)
		filtered = set()

		# 1. 获取 git diff，包含状态（A/M/D 等），过滤掉已删除的文件
		result = subprocess.run(
			["git", "-c", "core.quotePath=false", "diff", "--name-status", "HEAD"],
			cwd=PROJECT_ROOT,
			capture_output=True,
			text=True,
			check=True,
		)
		if result.stdout.strip():
			for line in result.stdout.strip().split("\n"):
				parts = line.split("\t", 1)
				if len(parts) != 2:
					continue
				status, filepath = parts
				# 跳过 D（deleted）状态的文件
				if status.startswith("D"):
					continue
				filepath = filepath.strip('"')
				if filepath.startswith(requirements_rel) and filepath.endswith(".md"):
					filename = os.path.basename(filepath)
					if filename not in {"README.md", "index.md", "_template_story.md"}:
						filtered.add(filename)
		
		# 2. 检测 untracked 文件（这些一定是本地存在的新文件）
		result_untracked = subprocess.run(
			["git", "-c", "core.quotePath=false", "ls-files", "--others", "--exclude-standard"],
			cwd=PROJECT_ROOT,
			capture_output=True,
			text=True,
			check=True,
		)
		if result_untracked.stdout.strip():
			for filepath in result_untracked.stdout.strip().split("\n"):
				filepath = filepath.strip('"')
				if filepath.startswith(requirements_rel) and filepath.endswith(".md"):
					filename = os.path.basename(filepath)
					if filename not in {"README.md", "index.md", "_template_story.md"}:
						filtered.add(filename)
		
		return filtered
	
	except subprocess.CalledProcessError:
		LOGGER.warning("Failed to get git status, not in a git repository or git not available")
		return set()
	except Exception as e:
		LOGGER.warning("Error while getting git status: %s", e)
		return set()


def _get_files_to_push(requirements_dir: str, push_all: bool = False) -> Set[str]:
	"""获取需要推送的文件列表。
	
	Args:
		requirements_dir: requirements 目录路径
		push_all: 是否推送全部文件
	
	Returns:
		需要推送的文件名集合
	"""
	if push_all:
		# 全量推送模式：返回所有 .md 文件
		all_files = set()
		for name in os.listdir(requirements_dir):
			if name.endswith(".md") and name not in {"README.md", "index.md", "_template_story.md"}:
				all_files.add(name)
		LOGGER.info("Push mode: ALL - found %d files", len(all_files))
		return all_files
	
	# 智能推送模式：git 变更 + id 为 null 的文件
	files_to_push = set()
	
	# 1. 获取 git 中有变更的文件
	git_changed = _get_git_changed_files(requirements_dir)
	files_to_push.update(git_changed)
	LOGGER.info("Git changed files: %d", len(git_changed))
	
	# 2. 扫描所有文件，找出 id 为 null 的（新建文件，可能已 commit）
	for name in os.listdir(requirements_dir):
		if not name.endswith(".md") or name in {"README.md", "index.md", "_template_story.md"}:
			continue
		
		path = os.path.join(requirements_dir, name)
		try:
			fm, _ = read_front_matter_and_body(path)
			if fm.get("id") is None:
				files_to_push.add(name)
				LOGGER.info("Found file with id=null: %s", name)
		except Exception as e:
			LOGGER.warning("Failed to read %s: %s", name, e)
	
	LOGGER.info("Push mode: SMART - selected %d files", len(files_to_push))
	if files_to_push:
		LOGGER.info("Files to push: %s", ", ".join(sorted(files_to_push)))
	
	return files_to_push


def push_requirements(push_all: bool = False) -> None:
	"""推送本地需求到 Azure DevOps。
	
	Args:
		push_all: 是否推送全部文件。默认 False（智能模式：仅推送 git 变更 + 新建文件）
	"""
	config = load_config()
	pat = get_pat(config)
	requirements_dir = ensure_requirements_dir(config)

	# 获取需要推送的文件
	files_to_push = _get_files_to_push(requirements_dir, push_all)
	
	if not files_to_push:
		print("📭 没有需要推送的文件")
		LOGGER.info("No files to push")
		return

	created_count = 0
	updated_count = 0
	error_count = 0
	skipped_count = 0

	print(f"📤 准备推送 {len(files_to_push)} 个文件...")
	
	for name in sorted(files_to_push):
		path = os.path.join(requirements_dir, name)
		if not os.path.exists(path):
			# 可能是 git 记录了变更，但文件已被删除或重命名；跳过而不是直接报错
			LOGGER.warning("File to push not found, skip: %s", path)
			skipped_count += 1
			continue

		fm, body = read_front_matter_and_body(path)

		wi_id = fm.get("id")
		azure_deleted = fm.get("azure_deleted", False)

		if azure_deleted:
			skipped_count += 1
			LOGGER.info("Skipping deleted work item: %s", name)
			continue

		description = build_description_from_sections(body, config)

		if wi_id is None:
			# 本地新建，创建到 Azure
			missing = _validate_required_fields(fm, config)
			if missing:
				LOGGER.error("Skipping %s: missing required fields: %s", name, ", ".join(missing))
				print(f"❌ 跳过 {name}：缺少必填字段 {missing}")
				error_count += 1
				continue

			try:
				result = create_work_item(config, pat, fm, description)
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

				LOGGER.info("Created work item %s on Azure DevOps: %s", new_id, new_url)
				print(f"✅ 创建成功：{new_id} - {fm.get('title')}")
				created_count += 1

			except Exception as e:
				LOGGER.error("Failed to create work item from %s: %s", name, e)
				print(f"❌ 创建失败 {name}：{e}")
				error_count += 1

		else:
			# 已有线上 Item，更新
			try:
				result = update_work_item(config, pat, wi_id, fm, description)
				LOGGER.info("Updated work item %s on Azure DevOps", wi_id)
				print(f"✅ 更新成功：{wi_id} - {fm.get('title')}")
				updated_count += 1

			except Exception as e:
				LOGGER.error("Failed to update work item %s: %s", wi_id, e)
				print(f"❌ 更新失败 {wi_id}：{e}")
				error_count += 1

	# 更新 index
	if created_count > 0 or updated_count > 0:
		LOGGER.info("Refreshing index after push...")
		from .index import refresh_index
		refresh_index()

	LOGGER.info("Push summary: created=%d, updated=%d, errors=%d, skipped=%d", 
	            created_count, updated_count, error_count, skipped_count)
	print(f"\n📊 推送完成：创建 {created_count}，更新 {updated_count}，跳过 {skipped_count}，失败 {error_count}")
