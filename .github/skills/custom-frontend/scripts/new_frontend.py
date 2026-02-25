#!/usr/bin/env python3
"""standalone scaffold: initialize a custom frontend module from the official template.

Clones serviceme-custom-frontend-template from Azure DevOps, removes .git,
and patches vite.config.ts to set the correct base path.

Usage:
    python new_frontend.py <module_name> <mount_path>
    python new_frontend.py elc-portal /elc-portal
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse, urlunparse

try:
    import yaml
except ImportError:
    sys.exit("❌ 缺少依赖 PyYAML。请运行: uv sync")

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None  # type: ignore[assignment]

PROJECT_ROOT = Path(__file__).resolve().parents[4]  # root
CONFIG_FILE = PROJECT_ROOT / "config" / "serviceme_config.yaml"
ENV_FILE = PROJECT_ROOT / ".env"
PROJECTS_DIR = PROJECT_ROOT / "projects"

DEFAULT_TEMPLATE_URL = (
    "https://dev.azure.com/medalsoftinc/SERVICEME-NEXT/_git/serviceme-custom-frontend-template"
)


def _load_env() -> None:
    if load_dotenv and ENV_FILE.exists():
        load_dotenv(str(ENV_FILE))
    elif ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _load_config():
    if not CONFIG_FILE.exists():
        print(f"⚠️  Config not found at {CONFIG_FILE}, using defaults.", file=sys.stderr)
        return {}
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _clone(url: str, pat: str, dest: Path) -> bool:
    parsed = urlparse(url)
    auth_url = urlunparse(parsed._replace(netloc=f"{pat}@{parsed.netloc}"))
    print(f"⬇️  Cloning template → {dest.name}/")
    rc = subprocess.run(["git", "clone", auth_url, str(dest)]).returncode
    if rc != 0:
        print(f"❌ Clone 失败 (exit code {rc})")
        return False
    git_dir = dest / ".git"
    if git_dir.exists():
        shutil.rmtree(git_dir)
    return True


def _patch_vite(project_dir: Path, mount_path: str) -> None:
    vite_config = project_dir / "vite.config.ts"
    if not vite_config.exists():
        print("⚠️  vite.config.ts 未找到，跳过 base path 修改", file=sys.stderr)
        return
    base_path = mount_path if mount_path.endswith("/") else f"{mount_path}/"
    content = vite_config.read_text(encoding="utf-8")
    if "base:" in content:
        new_content = re.sub(r'base:\s*["\'][^"\']*["\']', f'base: "{base_path}"', content)
    else:
        new_content = content.replace(
            "export default defineConfig({",
            f'export default defineConfig({{\n  base: "{base_path}",',
        )
    vite_config.write_text(new_content, encoding="utf-8")
    print(f"✏️  vite.config.ts patched: base = {base_path}")


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] in ("-h", "--help"):
        print("Usage: python new_frontend.py <module_name> <mount_path>")
        print("Example: python new_frontend.py elc-portal /elc-portal")
        sys.exit(0 if "--help" in sys.argv else 1)

    module_name, mount_path = sys.argv[1], sys.argv[2]
    dest = PROJECTS_DIR / module_name

    if dest.exists():
        sys.exit(f"❌ 目录已存在: {dest}")

    _load_env()
    config = _load_config()
    pat_env_var = config.get("pat_env_var", "AZURE_DEVOPS_PAT")
    pat = os.environ.get(pat_env_var, "")
    if not pat:
        sys.exit(f"❌ 未找到 {pat_env_var}，请在 .env 中配置。")

    template_url = config.get("templates", {}).get("frontend", DEFAULT_TEMPLATE_URL)

    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    if not _clone(template_url, pat, dest):
        sys.exit(1)

    _patch_vite(dest, mount_path)

    print(f"\n✅ 前端定制模块已创建: {dest}")
    print()
    print("下一步：")
    print(f"  1. 进入项目目录: cd projects/{module_name}")
    print("  2. 安装依赖: npm install")
    print("  3. 启动开发服务: npm run dev")
    print(f"  4. 构建: npm run build  （产物在 dist/，挂载路径: {mount_path}）")
    print("  5. 部署参考: make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 237'")


if __name__ == "__main__":
    main()
