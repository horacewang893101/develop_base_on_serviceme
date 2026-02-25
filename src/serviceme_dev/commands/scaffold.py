"""scaffold 命令：初始化定制化开发项目。"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

from ..config import LOGGER, load_config

PROJECT_ROOT = Path(__file__).resolve().parents[3]
TEMPLATES_DIR = PROJECT_ROOT / "templates"
PROJECTS_DIR = PROJECT_ROOT / "projects"


def _run(cmd: list[str], cwd: Optional[Path] = None) -> int:
    result = subprocess.run(cmd, cwd=cwd)
    return result.returncode


def _clone_repo(url: str, dest: Path, pat: str) -> bool:
    """Clone an Azure DevOps repo using PAT auth."""
    # Embed PAT into the URL for auth
    # https://pat@dev.azure.com/...
    from urllib.parse import urlparse, urlunparse
    parsed = urlparse(url)
    auth_netloc = f"{pat}@{parsed.netloc}"
    auth_url = urlunparse(parsed._replace(netloc=auth_netloc))

    LOGGER.info("Cloning %s → %s", url, dest)
    rc = _run(["git", "clone", auth_url, str(dest)])
    if rc != 0:
        LOGGER.error("Clone failed (exit code %d)", rc)
        return False

    # Remove embedded .git so the project is standalone
    git_dir = dest / ".git"
    if git_dir.exists():
        shutil.rmtree(git_dir)
    LOGGER.info("Removed .git from cloned template")
    return True


def _patch_vite_config(project_dir: Path, mount_path: str) -> None:
    """Patch vite.config.ts to set the correct base path."""
    vite_config = project_dir / "vite.config.ts"
    if not vite_config.exists():
        LOGGER.warning("vite.config.ts not found, skipping base path patch")
        return

    content = vite_config.read_text(encoding="utf-8")
    base_path = mount_path if mount_path.endswith("/") else f"{mount_path}/"

    if "base:" in content:
        new_content = re.sub(r'base:\s*["\'][^"\']*["\']', f'base: "{base_path}"', content)
    else:
        new_content = content.replace(
            "export default defineConfig({",
            f'export default defineConfig({{\n  base: "{base_path}",',
        )

    vite_config.write_text(new_content, encoding="utf-8")
    LOGGER.info("Patched vite.config.ts: base = %s", base_path)


def new_css(project_name: str) -> None:
    """Initialize a custom CSS project from template."""
    dest = PROJECTS_DIR / project_name
    if dest.exists():
        print(f"❌ 目录已存在: {dest}")
        sys.exit(1)

    template = TEMPLATES_DIR / "custom-css"
    if not template.exists():
        print(f"❌ 模板目录不存在: {template}")
        sys.exit(1)

    shutil.copytree(template, dest)
    print(f"✅ CSS 定制项目已创建: {dest}")
    print()
    print("下一步：")
    print(f"  1. 进入项目目录: cd projects/{project_name}")
    print("  2. 编辑 static/custom.css，添加你的自定义样式")
    print("     - 用 [data-sm-id=\"xxx\"] 选择器（打开 DevTools 查找）")
    print("     - 不要复制完整 className，只用前缀 [class^=\"_next-xxx_\"]")
    print("  3. 启动 Docker 服务: docker compose up")
    print("  4. 访问产品后台配置 CUSTOM_CSS 环境变量")
    print()
    print("参考文档: make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 236'")


def new_frontend(module_name: str, mount_path: str) -> None:
    """Initialize a custom frontend module by cloning the official template."""
    config = load_config()
    pat = os.environ.get(config.get("pat_env_var", "AZURE_DEVOPS_PAT"), "")
    if not pat:
        print("❌ 未找到 AZURE_DEVOPS_PAT，请在 .env 中配置。")
        sys.exit(1)

    template_url = config.get("templates", {}).get(
        "frontend",
        "https://dev.azure.com/medalsoftinc/SERVICEME-NEXT/_git/serviceme-custom-frontend-template",
    )
    dest = PROJECTS_DIR / module_name
    if dest.exists():
        print(f"❌ 目录已存在: {dest}")
        sys.exit(1)

    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    if not _clone_repo(template_url, dest, pat):
        sys.exit(1)

    _patch_vite_config(dest, mount_path)
    print(f"✅ 前端定制模块已创建: {dest}")
    print()
    print("下一步：")
    print(f"  1. 进入项目目录: cd projects/{module_name}")
    print("  2. 安装依赖: npm install")
    print("  3. 启动开发服务: npm run dev")
    print(f"  4. 开发完成后构建: npm run build  （产物在 dist/，挂载路径: {mount_path}）")
    print(f"  5. 部署参考: make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 237'")


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="serviceme_dev scaffold")
    sub = parser.add_subparsers(dest="subcommand")

    css = sub.add_parser("new-css", help="初始化 CSS 定制项目")
    css.add_argument("project_name", help="项目目录名，例如 elc-theme")

    fe = sub.add_parser("new-frontend", help="初始化前端定制模块")
    fe.add_argument("module_name", help="模块目录名，例如 elc-portal")
    fe.add_argument("mount_path", help="挂载路径，例如 /elc-portal")

    return parser


def scaffold_command(argv: list[str] | None = None) -> None:
    """Entry for scaffold command."""
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    if args.subcommand == "new-css":
        new_css(args.project_name)
    elif args.subcommand == "new-frontend":
        new_frontend(args.module_name, args.mount_path)
    else:
        parser.print_help()
        sys.exit(1)
