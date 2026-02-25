#!/usr/bin/env python3
"""standalone wiki script: access Azure DevOps Wiki pages and search content.

Usage:
    python wiki.py --list-wikis
    python wiki.py --wiki-id SERVICEME-NEXT.wiki --page-id 241
    python wiki.py --wiki-id SERVICEME-NEXT.wiki --page-path "/部署&配置文档/xxx"
    python wiki.py --wiki-id SERVICEME-NEXT.wiki --search 关键词
    python wiki.py --url https://dev.azure.com/.../_wiki/wikis/xxx/241/page-name
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import textwrap
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import quote, urlparse, urlunparse

import requests
import yaml

# ── Path resolution ────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[3]  # scripts/ → serviceme-dev/ → skills/ → .github/ → root
CONFIG_FILE = PROJECT_ROOT / "config" / "serviceme_config.yaml"
ENV_FILE = PROJECT_ROOT / ".env"

# ── .env loader ───────────────────────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    if ENV_FILE.exists():
        load_dotenv(str(ENV_FILE))
except ImportError:
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


# ── Config ────────────────────────────────────────────────────────────────────
def load_config() -> Dict[str, Any]:
    if not CONFIG_FILE.exists():
        sys.exit(f"❌ Config file not found: {CONFIG_FILE}")
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_pat(config: Dict[str, Any]) -> str:
    env_var = config.get("pat_env_var", "AZURE_DEVOPS_PAT")
    pat = os.environ.get(env_var)
    if not pat:
        msg = textwrap.dedent(f"""
            ❌ Azure DevOps PAT not found.
            请在项目根目录创建 .env 文件：
                {env_var}=你的PAT
        """).strip()
        sys.exit(msg)
    return pat


def build_base_url(config: Dict[str, Any]) -> str:
    return f"https://dev.azure.com/{config['organization']}/{config['project']}"


# ── API ───────────────────────────────────────────────────────────────────────
def _auth(pat: str):
    return ("", pat)


def list_wikis(config: Dict[str, Any], pat: str) -> List[Dict[str, Any]]:
    url = f"{build_base_url(config)}/_apis/wiki/wikis?api-version=7.0"
    resp = requests.get(url, auth=_auth(pat))
    resp.raise_for_status()
    return resp.json().get("value", [])


def get_wiki_page_tree(config: Dict[str, Any], pat: str, wiki_id: str) -> Dict[str, Any]:
    """Fetch full wiki page tree. Note: must use path=/ + recursionLevel=full."""
    encoded_path = quote("/", safe="/")
    url = (
        f"{build_base_url(config)}/_apis/wiki/wikis/{wiki_id}/pages"
        f"?path={encoded_path}&recursionLevel=full&includeContent=false&api-version=7.0"
    )
    resp = requests.get(url, auth=_auth(pat))
    resp.raise_for_status()
    return resp.json()


def get_page_by_path(config: Dict[str, Any], pat: str, wiki_id: str, path: str) -> Dict[str, Any]:
    if not path.startswith("/"):
        path = "/" + path
    encoded = quote(path, safe="/")  # encode & etc. but keep /
    url = (
        f"{build_base_url(config)}/_apis/wiki/wikis/{wiki_id}/pages"
        f"?path={encoded}&includeContent=true&api-version=7.0"
    )
    resp = requests.get(url, auth=_auth(pat))
    resp.raise_for_status()
    return resp.json()


def get_page_by_id(config: Dict[str, Any], pat: str, wiki_id: str, page_id: int) -> Dict[str, Any]:
    url = (
        f"{build_base_url(config)}/_apis/wiki/wikis/{wiki_id}/pages/{page_id}"
        f"?includeContent=true&api-version=7.0"
    )
    resp = requests.get(url, auth=_auth(pat))
    resp.raise_for_status()
    return resp.json()


# ── Helpers ───────────────────────────────────────────────────────────────────
class _HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.convert_charrefs = True
        self.text: List[str] = []

    def handle_data(self, data: str):
        self.text.append(data)

    def get_data(self) -> str:
        return "".join(self.text)


def _strip_html(content: str) -> str:
    s = _HTMLStripper()
    try:
        s.feed(content)
        return s.get_data().strip()
    except Exception:
        return content


def _flatten_tree(page: Dict[str, Any], result: Optional[List[str]] = None) -> List[str]:
    if result is None:
        result = []
    if path := page.get("path"):
        result.append(path)
    for sub in page.get("subPages", []):
        _flatten_tree(sub, result)
    return result


def _parse_wiki_url(url: str) -> Tuple[Optional[str], Optional[int], Optional[str]]:
    path = urlparse(url).path
    marker = "/_wiki/wikis/"
    idx = path.find(marker)
    if idx == -1:
        return None, None, None
    parts = path[idx + len(marker):].strip("/").split("/")
    if not parts:
        return None, None, None
    wiki_id = parts[0]
    page_id: Optional[int] = None
    page_path: Optional[str] = None
    if len(parts) >= 2:
        if parts[1].isdigit():
            page_id = int(parts[1])
            if len(parts) > 2:
                page_path = "/" + "/".join(parts[2:])
        else:
            page_path = "/" + "/".join(parts[1:])
    return wiki_id, page_id, page_path


def _print_page(page_data: Dict[str, Any]) -> None:
    path = page_data.get("path", "")
    page_id = page_data.get("id")
    content = _strip_html(page_data.get("content", "") or "")
    print("═" * 80)
    print(f"📄 Wiki Page #{page_id}" if page_id else "📄 Wiki Page")
    print("═" * 80)
    if path:
        print(f"路径: {path}")
    print("\n内容:\n" + "-" * 80)
    print(content or "(无内容)")
    print("\n" + "═" * 80)


# ── Search ───────────────────────────────────────────────────────────────────
def _search(
    config: Dict[str, Any], pat: str, wiki_id: str,
    keyword: str, max_pages: int, limit: int,
) -> List[Tuple[str, str]]:
    pattern = re.compile(re.escape(keyword), re.IGNORECASE)
    tree = get_wiki_page_tree(config, pat, wiki_id)
    all_paths = _flatten_tree(tree)
    results: List[Tuple[str, str]] = []

    for i, path in enumerate(all_paths):
        if i >= max_pages:
            break
        try:
            page_data = get_page_by_path(config, pat, wiki_id, path)
        except Exception as exc:
            print(f"  ⚠️  跳过 {path}: {exc}", file=sys.stderr)
            continue
        text = _strip_html(page_data.get("content", "") or "")
        m = pattern.search(text)
        if not m:
            continue
        s, e = max(m.start() - 40, 0), min(m.end() + 40, len(text))
        snippet = text[s:e].replace("\n", " ").strip()
        results.append((path, snippet))
        if len(results) >= limit:
            break

    return results


# ── CLI ───────────────────────────────────────────────────────────────────────
def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        prog="wiki",
        description="Access Azure DevOps Wiki pages and search content.",
    )
    parser.add_argument("--url", help="Wiki page URL")
    parser.add_argument("--wiki-id", help="Wiki id, e.g. SERVICEME-NEXT.wiki")
    parser.add_argument("--page-path", help="Page path, e.g. /home-page")
    parser.add_argument("--page-id", type=int, help="Page id (integer)")
    parser.add_argument("--search", help="Keyword to search")
    parser.add_argument("--limit", type=int, default=None, help="Max search results")
    parser.add_argument("--max-pages", type=int, default=None, help="Max pages to scan")
    parser.add_argument("--list-wikis", action="store_true", help="List available wikis")
    args = parser.parse_args(argv)

    config = load_config()
    pat = get_pat(config)
    wiki_cfg = config.get("wiki", {}) or {}
    default_wiki_id: Optional[str] = wiki_cfg.get("default_wiki")
    default_limit = int(wiki_cfg.get("search_result_limit", 20))
    default_max_pages = int(wiki_cfg.get("search_max_pages", 200))

    if args.list_wikis:
        wikis = list_wikis(config, pat)
        if not wikis:
            print("No wikis found.")
            return
        for w in wikis:
            print(f"- {w.get('name', '')} ({w.get('id', '')})")
        return

    wiki_id = args.wiki_id or default_wiki_id
    page_id = args.page_id
    page_path = args.page_path

    if args.url:
        parsed_wiki_id, parsed_page_id, parsed_page_path = _parse_wiki_url(args.url)
        wiki_id = parsed_wiki_id or wiki_id
        page_id = parsed_page_id or page_id
        page_path = parsed_page_path or page_path

    if not wiki_id:
        sys.exit("❌ 请提供 --wiki-id 或在配置中设置默认值。")

    if args.search:
        limit = args.limit or default_limit
        max_pages = args.max_pages or default_max_pages
        print(f"🔎 搜索 {wiki_id} (max_pages={max_pages}, limit={limit})")
        results = _search(config, pat, wiki_id, args.search, max_pages, limit)
        if not results:
            print("未找到匹配内容。")
            return
        print("\n匹配结果:")
        for i, (path, snippet) in enumerate(results, 1):
            print(f"{i}. {path}")
            print(f"   {snippet}")
        return

    if page_id is not None:
        _print_page(get_page_by_id(config, pat, wiki_id, page_id))
        return

    if not page_path:
        sys.exit("❌ 请提供 --page-path、--page-id 或 --search。")

    _print_page(get_page_by_path(config, pat, wiki_id, page_path))


if __name__ == "__main__":
    main()
