"""Azure DevOps API 调用模块（Wiki 相关）。"""
from typing import Any, Dict, List, Optional

import requests

from .config import build_base_url


def list_wikis(config: Dict[str, Any], pat: str) -> List[Dict[str, Any]]:
    """列出项目下所有 Wiki。"""
    base_url = build_base_url(config)
    api_version = "7.0"
    url = f"{base_url}/_apis/wiki/wikis?api-version={api_version}"

    auth = ("", pat)
    headers = {"Content-Type": "application/json"}

    resp = requests.get(url, auth=auth, headers=headers)
    resp.raise_for_status()
    return resp.json().get("value", [])


def get_wiki_page_tree(
    config: Dict[str, Any],
    pat: str,
    wiki_id: str,
    root_path: str = "/",
) -> Dict[str, Any]:
    """获取 Wiki 完整页面树（含所有子页面路径），返回扁平路径列表。

注意：Azure DevOps wiki pages 列表 API 在不带 path 时返回空；
正确用法是取 path=/ 加 recursionLevel=full，然后递归解析 subPages。
"""
    from urllib.parse import quote

    base_url = build_base_url(config)
    api_version = "7.0"
    encoded_path = quote(root_path, safe="/")
    url = (
        f"{base_url}/_apis/wiki/wikis/{wiki_id}/pages"
        f"?path={encoded_path}&recursionLevel=full&includeContent=false&api-version={api_version}"
    )

    auth = ("", pat)
    headers = {"Content-Type": "application/json"}

    resp = requests.get(url, auth=auth, headers=headers)
    resp.raise_for_status()
    return resp.json()


def get_wiki_page_by_path(
    config: Dict[str, Any],
    pat: str,
    wiki_id: str,
    page_path: str,
    include_content: bool = True,
) -> Dict[str, Any]:
    """通过路径获取 Wiki 页面内容。"""
    from urllib.parse import quote

    base_url = build_base_url(config)
    api_version = "7.0"
    path = page_path if page_path.startswith("/") else f"/{page_path}"
    include_content_str = "true" if include_content else "false"
    # path 中可能含有 & 等特殊字符，必须单独 encode 后再拼进查询串
    encoded_path = quote(path, safe="/")
    url = (
        f"{base_url}/_apis/wiki/wikis/{wiki_id}/pages"
        f"?path={encoded_path}&includeContent={include_content_str}&api-version={api_version}"
    )

    auth = ("", pat)
    headers = {"Content-Type": "application/json"}

    resp = requests.get(url, auth=auth, headers=headers)
    resp.raise_for_status()
    return resp.json()


def get_wiki_page_by_id(
    config: Dict[str, Any],
    pat: str,
    wiki_id: str,
    page_id: int,
    include_content: bool = True,
) -> Dict[str, Any]:
    """通过页面 ID 获取 Wiki 页面内容。"""
    base_url = build_base_url(config)
    api_version = "7.0"
    include_content_str = "true" if include_content else "false"
    url = (
        f"{base_url}/_apis/wiki/wikis/{wiki_id}/pages/{page_id}"
        f"?includeContent={include_content_str}&api-version={api_version}"
    )

    auth = ("", pat)
    headers = {"Content-Type": "application/json"}

    resp = requests.get(url, auth=auth, headers=headers)
    resp.raise_for_status()
    return resp.json()
