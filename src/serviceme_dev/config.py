"""配置加载和日志管理模块。"""
import logging
import os
import textwrap
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Any, Dict

import yaml

try:
    from dotenv import load_dotenv  # type: ignore[import]
except Exception:  # pragma: no cover
    load_dotenv = None


# 项目路径配置
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILE = str(PROJECT_ROOT / "config" / "serviceme_config.yaml")
LOG_DIR = PROJECT_ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# 如果安装了 python-dotenv，则自动从 .env 加载环境变量
if load_dotenv is not None:
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        load_dotenv(str(env_path))


# 配置日志
LOGGER = logging.getLogger("serviceme_dev")
if not LOGGER.handlers:
    LOGGER.setLevel(logging.INFO)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    LOGGER.addHandler(console_handler)

    file_handler = TimedRotatingFileHandler(
        str(LOG_DIR / "serviceme_dev.log"), when="W0", interval=1, backupCount=8
    )
    file_handler.setFormatter(formatter)
    LOGGER.addHandler(file_handler)


def load_config(path: str = CONFIG_FILE) -> Dict[str, Any]:
    """加载 YAML 配置文件。"""
    if not os.path.exists(path):
        raise SystemExit(f"Config file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_pat(config: Dict[str, Any]) -> str:
    """从环境变量获取 Azure DevOps PAT。"""
    env_var = config.get("pat_env_var", "AZURE_DEVOPS_PAT")
    pat = os.environ.get(env_var)
    if not pat:
        message = textwrap.dedent(
            f"""
            Azure DevOps PAT not found.

            请先在 shell 中设置环境变量：

                export {env_var}='你的 Azure DevOps PAT'

            或者在项目根目录创建 .env 文件：

                {env_var}='你的 Azure DevOps PAT'

            脚本会自动从 .env 读取。
            """
        ).strip()
        LOGGER.error(message)
        raise SystemExit(message)
    return pat


def build_base_url(config: Dict[str, Any]) -> str:
    """构建 Azure DevOps 基础 URL。"""
    organization = config["organization"]
    project = config["project"]
    return f"https://dev.azure.com/{organization}/{project}"
