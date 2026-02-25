"""wiki command: access Azure DevOps Wiki pages and search content."""
from __future__ import annotations

import argparse
import re
from html.parser import HTMLParser
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlparse

from ..api import (
    get_wiki_page_by_id,
    get_wiki_page_by_path,
    get_wiki_page_tree,
    list_wikis,
)
from ..config import LOGGER, get_pat, load_config


class HTMLStripper(HTMLParser):
    """HTML tag remover for plain text output."""

    def __init__(self) -> None:
        super().__init__()
        self.reset()
        self.strict = False
        self.convert_charrefs = True
        self.text: List[str] = []

    def handle_data(self, data: str) -> None:
        self.text.append(data)

    def get_data(self) -> str:
        return "".join(self.text)


def _strip_html(content: str) -> str:
    stripper = HTMLStripper()
    try:
        stripper.feed(content)
        return stripper.get_data().strip()
    except Exception:
        return content


def _parse_wiki_url(url: str) -> Tuple[Optional[str], Optional[int], Optional[str]]:
    """Parse wiki URL and return (wiki_id, page_id, page_path)."""
    parsed = urlparse(url)
    path = parsed.path
    marker = "/_wiki/wikis/"
    idx = path.find(marker)
    if idx == -1:
        return None, None, None

    # Example: /{project}/_wiki/wikis/{wikiId}/{pageId}/{pagePath}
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


def _flatten_tree(page: Dict[str, Any], result: Optional[List[str]] = None) -> List[str]:
    """Recursively flatten wiki page tree into a list of paths."""
    if result is None:
        result = []
    path = page.get("path")
    if path:
        result.append(path)
    for sub in page.get("subPages", []):
        _flatten_tree(sub, result)
    return result


def _iter_pages(
    config: Dict[str, Any],
    pat: str,
    wiki_id: str,
    max_pages: int,
) -> Iterable[str]:
    """Yield wiki page paths from the full tree, up to max_pages."""
    tree = get_wiki_page_tree(config, pat, wiki_id)
    all_paths = _flatten_tree(tree)
    for i, path in enumerate(all_paths):
        if i >= max_pages:
            return
        yield path


def _search_pages(
    config: Dict[str, Any],
    pat: str,
    wiki_id: str,
    keyword: str,
    max_pages: int,
    limit: int,
) -> List[Tuple[str, str]]:
    """Search wiki pages content and return matched (path, snippet)."""
    results: List[Tuple[str, str]] = []
    pattern = re.compile(re.escape(keyword), re.IGNORECASE)

    for path in _iter_pages(config, pat, wiki_id, max_pages=max_pages):
        try:
            page_data = get_wiki_page_by_path(config, pat, wiki_id, path, include_content=True)
        except Exception as exc:
            LOGGER.warning("Failed to fetch wiki page %s: %s", path, exc)
            continue

        content = page_data.get("content", "") or ""
        clean_text = _strip_html(content)
        match = pattern.search(clean_text)
        if not match:
            continue

        snippet_start = max(match.start() - 40, 0)
        snippet_end = min(match.end() + 40, len(clean_text))
        snippet = clean_text[snippet_start:snippet_end].replace("\n", " ").strip()
        results.append((path, snippet))
        if len(results) >= limit:
            return results

    return results


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="serviceme_dev wiki",
        description="Access Azure DevOps Wiki pages and search content.",
    )
    parser.add_argument("--url", help="Wiki page URL")
    parser.add_argument("--wiki-id", help="Wiki id, e.g. SERVICEME-NEXT.wiki")
    parser.add_argument("--page-path", help="Wiki page path, e.g. /home-page")
    parser.add_argument("--page-id", type=int, help="Wiki page id")
    parser.add_argument("--search", help="Keyword to search in wiki content")
    parser.add_argument("--limit", type=int, default=None, help="Max search results to return")
    parser.add_argument("--max-pages", type=int, default=None, help="Max pages to scan during search")
    parser.add_argument("--list-wikis", action="store_true", help="List available wikis")
    return parser


def _print_page(page_data: Dict[str, Any]) -> None:
    path = page_data.get("path", "")
    page_id = page_data.get("id")
    content = page_data.get("content", "") or ""
    clean_text = _strip_html(content)

    print("═" * 80)
    if page_id is not None:
        print(f"📄 Wiki Page #{page_id}")
    else:
        print("📄 Wiki Page")
    print("═" * 80)
    if path:
        print(f"路径: {path}")
    print("\n内容:\n" + "-" * 80)
    print(clean_text if clean_text else "(无内容)")
    print("\n" + "═" * 80)


def wiki_command(argv: List[str] | None = None) -> None:
    """Entry for wiki command."""
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    config = load_config()
    pat = get_pat(config)
    wiki_config = config.get("wiki", {}) or {}
    default_wiki_id = wiki_config.get("default_wiki")
    default_limit = int(wiki_config.get("search_result_limit", 20))
    default_max_pages = int(wiki_config.get("search_max_pages", 200))

    if args.list_wikis:
        wikis = list_wikis(config, pat)
        if not wikis:
            print("No wikis found.")
            return
        print("Available wikis:")
        for wiki in wikis:
            print(f"- {wiki.get('name', '')} ({wiki.get('id', '')})")
        return

    wiki_id = args.wiki_id or default_wiki_id
    page_id = args.page_id
    page_path = args.page_path

    if args.url:
        parsed_wiki_id, parsed_page_id, parsed_page_path = _parse_wiki_url(args.url)
        wiki_id = parsed_wiki_id or wiki_id
        page_id = parsed_page_id or page_id
        page_path = parsed_page_path or page_path

    if args.search:
        if not wiki_id:
            print("❌ 请提供 wiki id（--wiki-id）或在配置中设置默认值。")
            raise SystemExit(1)

        limit = args.limit or default_limit
        max_pages = args.max_pages or default_max_pages
        print(f"🔎 正在搜索 wiki: {wiki_id} (max_pages={max_pages}, limit={limit})")
        results = _search_pages(config, pat, wiki_id, args.search, max_pages=max_pages, limit=limit)
        if not results:
            print("未找到匹配内容。")
            return

        print("\n匹配结果:")
        for idx, (path, snippet) in enumerate(results, start=1):
            print(f"{idx}. {path}")
            print(f"   {snippet}")
        return

    if not wiki_id:
        print("❌ 请提供 wiki id（--wiki-id）或在配置中设置默认值。")
        raise SystemExit(1)

    if page_id is not None:
        page_data = get_wiki_page_by_id(config, pat, wiki_id, page_id, include_content=True)
        _print_page(page_data)
        return

    if not page_path:
        print("❌ 请提供 page path（--page-path）或 page id（--page-id），或使用 --search。")
        raise SystemExit(1)

    page_data = get_wiki_page_by_path(config, pat, wiki_id, page_path, include_content=True)
    _print_page(page_data)
    LOGGER.info("Viewed wiki page %s:%s", wiki_id, page_path)
