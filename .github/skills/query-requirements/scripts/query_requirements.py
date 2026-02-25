#!/usr/bin/env python3
"""
query_requirements.py — 直接从 Azure DevOps 查询 ServiceMe-NEXT 需求（只读）。

用法:
  python query_requirements.py --search "关键词"
  python query_requirements.py --id 6236
"""
from __future__ import annotations

import argparse
import os
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

# ─────────────────────────────────────────────────────────────────────────────
# Path resolution
# scripts/ → query-requirements/ → skills/ → .github/ → project-root
# ─────────────────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[3]

# ─────────────────────────────────────────────────────────────────────────────
# Optional imports
# ─────────────────────────────────────────────────────────────────────────────
try:
    import yaml
    _HAS_YAML = True
except ImportError:
    _HAS_YAML = False

try:
    import requests
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False

try:
    from dotenv import load_dotenv
    _env_path = PROJECT_ROOT / ".env"
    if _env_path.exists():
        load_dotenv(str(_env_path))
except ImportError:
    _env_path = PROJECT_ROOT / ".env"
    if _env_path.exists():
        with open(_env_path, "r", encoding="utf-8") as _f:
            for _line in _f:
                _line = _line.strip()
                if _line and not _line.startswith("#") and "=" in _line:
                    _k, _, _v = _line.partition("=")
                    os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))


# ─────────────────────────────────────────────────────────────────────────────
# Config / auth helpers
# ─────────────────────────────────────────────────────────────────────────────

def _load_config() -> Dict[str, Any]:
    config_path = PROJECT_ROOT / "config" / "serviceme_config.yaml"
    if not config_path.exists():
        sys.exit(f"Config file not found: {config_path}")
    if not _HAS_YAML:
        sys.exit("PyYAML is required. Run: uv sync")
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _get_pat(config: Dict[str, Any]) -> str:
    env_var = config.get("pat_env_var", "AZURE_DEVOPS_PAT")
    pat = os.environ.get(env_var, "")
    if not pat:
        sys.exit(
            f"Azure DevOps PAT not found.\n"
            f"请在 .env 文件中设置: {env_var}=<your-pat>"
        )
    return pat


def _build_base_url(config: Dict[str, Any]) -> str:
    return f"https://dev.azure.com/{config['organization']}/{config['project']}"


# ─────────────────────────────────────────────────────────────────────────────
# HTML stripper
# ─────────────────────────────────────────────────────────────────────────────

class _HTMLStripper(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.reset()
        self.convert_charrefs = True
        self.text: List[str] = []

    def handle_data(self, data: str) -> None:
        self.text.append(data)

    def get_data(self) -> str:
        return "".join(self.text)


def _strip_html(content: str) -> str:
    if not content:
        return ""
    stripper = _HTMLStripper()
    try:
        stripper.feed(content)
        return stripper.get_data()
    except Exception:
        return content


# ─────────────────────────────────────────────────────────────────────────────
# Azure DevOps API calls
# ─────────────────────────────────────────────────────────────────────────────

_FIELDS = [
    "System.Id", "System.Title", "System.WorkItemType", "System.State",
    "System.AssignedTo", "System.CreatedBy", "System.Description", "System.Tags",
]


def _fetch_work_item(config: Dict[str, Any], pat: str, wi_id: int) -> Optional[Dict[str, Any]]:
    """Fetch a single work item by ID."""
    base_url = _build_base_url(config)
    fields_param = ",".join(_FIELDS)
    url = f"{base_url}/_apis/wit/workitems/{wi_id}?fields={fields_param}&api-version=7.0"
    r = requests.get(url, auth=("", pat), headers={"Content-Type": "application/json"})
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def _search_work_items(
    config: Dict[str, Any], pat: str, keyword: str, limit: int = 20
) -> List[Dict[str, Any]]:
    """Search via Work Item Search API, falling back to WIQL."""
    org = config["organization"]
    project = config["project"]

    # Try Work Item Search API first (full-text: title + description + comments)
    search_url = (
        f"https://almsearch.dev.azure.com/{org}/_apis/search/workitemsearchresults"
        f"?api-version=7.0"
    )
    payload = {
        "searchText": keyword,
        "filters": {"System.TeamProject": [project]},
        "$top": limit,
        "$skip": 0,
        "includeFacets": False,
    }
    try:
        r = requests.post(
            search_url,
            auth=("", pat),
            headers={"Content-Type": "application/json"},
            json=payload,
        )
        if r.status_code == 200:
            results = r.json().get("results", [])
            items = []
            for res in results:
                fields = res.get("fields", {})
                wi_id = fields.get("system.id", "")
                items.append({
                    "id": int(wi_id) if wi_id else None,
                    "title": fields.get("system.title", ""),
                    "type": fields.get("system.workitemtype", ""),
                    "state": fields.get("system.state", ""),
                    "assigned_to": fields.get("system.assignedto", ""),
                })
            return items
    except Exception:
        pass

    # Fallback: WIQL (title + description CONTAINS)
    base_url = _build_base_url(config)
    wiql_url = f"{base_url}/_apis/wit/wiql?api-version=7.0"
    safe_kw = keyword.replace("'", "''")
    query = (
        f"SELECT [System.Id] FROM WorkItems "
        f"WHERE ([System.Title] CONTAINS '{safe_kw}' "
        f"OR [System.Description] CONTAINS '{safe_kw}') "
        f"ORDER BY [System.ChangedDate] DESC"
    )
    r = requests.post(
        wiql_url,
        auth=("", pat),
        headers={"Content-Type": "application/json"},
        json={"query": query},
    )
    r.raise_for_status()
    refs = r.json().get("workItems", [])
    if not refs:
        return []

    ids = [str(wi["id"]) for wi in refs[:limit]]
    fields_param = ",".join(_FIELDS)
    details_url = (
        f"{base_url}/_apis/wit/workitems"
        f'?ids={",".join(ids)}&fields={fields_param}&api-version=7.0'
    )
    dr = requests.get(details_url, auth=("", pat), headers={"Content-Type": "application/json"})
    dr.raise_for_status()

    items = []
    for item in dr.json().get("value", []):
        flds = item.get("fields", {})
        assigned = flds.get("System.AssignedTo") or {}
        items.append({
            "id": item["id"],
            "title": flds.get("System.Title", ""),
            "type": flds.get("System.WorkItemType", ""),
            "state": flds.get("System.State", ""),
            "assigned_to": assigned.get("displayName", "") if isinstance(assigned, dict) else str(assigned),
        })
    return items


# ─────────────────────────────────────────────────────────────────────────────
# Commands
# ─────────────────────────────────────────────────────────────────────────────

def cmd_search(config: Dict[str, Any], pat: str, keyword: str, limit: int = 20) -> None:
    print(f'🔍 正在搜索 Azure DevOps: "{keyword}" ...\n')
    items = _search_work_items(config, pat, keyword, limit=limit)
    if not items:
        print(f'未找到包含 "{keyword}" 的需求。')
        return
    base_url = _build_base_url(config)
    print(f'找到 {len(items)} 条匹配需求（关键词: "{keyword}"）\n')
    for item in items:
        wi_id = item["id"]
        print(f"#{wi_id}  [{item['type']}] [{item['state']}]")
        print(f"标题: {item['title']}")
        if item.get("assigned_to"):
            print(f"负责人: {item['assigned_to']}")
        print(f"链接: {base_url}/_workitems/edit/{wi_id}")
        print("─" * 60)
    if len(items) == limit:
        print(f"（已达到返回上限 {limit} 条；使用 --limit 调整）")


def cmd_view(config: Dict[str, Any], pat: str, wi_id: int) -> None:
    print(f"🔍 正在查询 Work Item #{wi_id} ...\n")
    item = _fetch_work_item(config, pat, wi_id)
    if item is None:
        print(f"❌ Work Item #{wi_id} 不存在或无权访问。")
        return
    flds = item.get("fields", {})
    title = flds.get("System.Title", "")
    wi_type = flds.get("System.WorkItemType", "")
    state = flds.get("System.State", "")
    assigned = flds.get("System.AssignedTo") or {}
    assigned_to = assigned.get("displayName", "") if isinstance(assigned, dict) else str(assigned)
    created = flds.get("System.CreatedBy") or {}
    created_by = created.get("displayName", "") if isinstance(created, dict) else str(created)
    tags = flds.get("System.Tags", "") or ""
    description = _strip_html(flds.get("System.Description", "") or "").strip()
    base_url = _build_base_url(config)
    azure_url = f"{base_url}/_workitems/edit/{wi_id}"

    print("═" * 80)
    print(f"📋 Work Item #{wi_id}")
    print("═" * 80)
    print(f"标题: {title}")
    print(f"类型: {wi_type}")
    print(f"状态: {state}")
    if assigned_to:
        print(f"负责人: {assigned_to}")
    if created_by:
        print(f"创建人: {created_by}")
    if tags:
        print(f"标签: {tags}")
    print(f"链接: {azure_url}")
    print(f"\n{'─' * 80}")
    print(description if description else "（无描述）")
    print("═" * 80)


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="query_requirements",
        description="直接从 Azure DevOps 查询 ServiceMe-NEXT 需求（只读）。",
    )
    parser.add_argument("--search", metavar="KEYWORD", help="按关键词搜索需求")
    parser.add_argument("--id", type=int, metavar="ID", help="查看指定 Work Item ID 的需求详情")
    parser.add_argument("--limit", type=int, default=20, help="搜索结果最大返回数（默认 20）")
    return parser


def main(argv: List[str] | None = None) -> None:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if not args.search and args.id is None:
        parser.print_help()
        sys.exit(0)

    if not _HAS_YAML:
        sys.exit("PyYAML 未安装。运行: uv sync")
    if not _HAS_REQUESTS:
        sys.exit("requests 未安装。运行: uv sync")

    config = _load_config()
    pat = _get_pat(config)

    if args.search:
        cmd_search(config, pat, args.search, limit=args.limit)
        return

    if args.id is not None:
        cmd_view(config, pat, args.id)
        return


if __name__ == "__main__":
    main()
