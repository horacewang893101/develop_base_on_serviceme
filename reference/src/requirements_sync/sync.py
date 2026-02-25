#!/usr/bin/env python3
"""Requirements sync main entry point."""
import sys

from .commands import (
	create_new_story,
	pull_requirements,
	push_requirements,
	refresh_index,
	view_story,
	wiki_command,
)


def main(argv: list[str] | None = None) -> None:
	"""Main entry point for the requirements sync tool."""
	if argv is None:
		argv = sys.argv

	if len(argv) < 2:
		print(
			"Usage: python -m requirements_sync pull|new|push|index|view|wiki",
			"\n目前实现：pull(拉取需求)，new(新建)，push(推送)，index(刷新索引)，view(查看指定需求)，wiki(查看/搜索Wiki)。",
		)
		raise SystemExit(1)

	command = argv[1]
	if command == "pull":
		pull_requirements()
	elif command == "new":
		title = argv[2] if len(argv) > 2 else None
		create_new_story(title)
	elif command == "push":
		# 检查是否有 --all 或 -a 参数
		push_all = "--all" in argv or "-a" in argv
		push_requirements(push_all=push_all)
	elif command == "index":
		refresh_index()
	elif command == "view":
		work_item_id = int(argv[2]) if len(argv) > 2 else None
		view_story(work_item_id)
	elif command == "wiki":
		wiki_command(argv[2:])
	else:
		print(f"❌ 未知命令: {command}")
		print("可用命令: pull, new, push [--all], index, view, wiki")
		raise SystemExit(1)


if __name__ == "__main__":  # pragma: no cover
	main(sys.argv)
