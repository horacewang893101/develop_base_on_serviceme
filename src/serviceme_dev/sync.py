#!/usr/bin/env python3
"""ServiceMe Dev 主入口。"""
import sys

from .commands import wiki_command, scaffold_command


def main(argv: list[str] | None = None) -> None:
    """Main entry point."""
    if argv is None:
        argv = sys.argv

    if len(argv) < 2:
        print(
            "Usage: python -m serviceme_dev <command> [args]\n"
            "可用命令:\n"
            "  wiki           查看/搜索 Azure DevOps Wiki 内容\n"
            "  scaffold       脚手架：初始化定制化项目"
        )
        raise SystemExit(1)

    command = argv[1]
    if command == "wiki":
        wiki_command(argv[2:])
    elif command == "scaffold":
        scaffold_command(argv[2:])
    else:
        print(f"❌ 未知命令: {command}")
        print("可用命令: wiki, scaffold")
        raise SystemExit(1)


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv)
