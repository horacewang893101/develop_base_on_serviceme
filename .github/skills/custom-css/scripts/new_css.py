#!/usr/bin/env python3
"""standalone scaffold: initialize a custom CSS project from the skill's assets template.

Usage:
    python new_css.py <project_name>
    python new_css.py elc-theme
"""
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]   # .github/skills/custom-css/
ASSETS_DIR = SKILL_DIR / "assets"
PROJECT_ROOT = Path(__file__).resolve().parents[4]  # root
PROJECTS_DIR = PROJECT_ROOT / "projects"


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print("Usage: python new_css.py <project_name>")
        print("Example: python new_css.py elc-theme")
        sys.exit(0 if "--help" in sys.argv else 1)

    project_name = sys.argv[1]
    dest = PROJECTS_DIR / project_name

    if dest.exists():
        sys.exit(f"❌ 目录已存在: {dest}")

    if not ASSETS_DIR.exists():
        sys.exit(f"❌ assets 目录不存在: {ASSETS_DIR}")

    shutil.copytree(ASSETS_DIR, dest)
    print(f"✅ CSS 定制项目已创建: {dest}")
    print()
    print("下一步：")
    print(f"  1. 进入项目目录: cd projects/{project_name}")
    print("  2. 编辑 static/custom.css，添加你的自定义样式")
    print('     - 用 [data-sm-id="xxx"] 选择器（打开 DevTools 查找）')
    print('     - 不要复制完整 className，只用前缀 [class^="_next-xxx_"]')
    print("  3. 启动 Docker 服务: docker compose up")
    print("  4. 访问产品后台配置 CUSTOM_CSS 环境变量")
    print()
    print("参考文档: make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 236'")


if __name__ == "__main__":
    main()
