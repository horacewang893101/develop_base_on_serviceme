import os

import yaml

from requirements_sync.models import WorkItem
from requirements_sync.commands.pull import _iter_config_queries
from requirements_sync.file_utils import (
    read_front_matter_and_body,
    extract_local_notes,
    build_front_matter,
)
from requirements_sync.config import build_base_url


def test_iter_config_queries_multi_and_legacy():
    cfg_multi = {
        "organization": "org",
        "project": "proj",
        "queries": [
            {"id": "1", "key": "a"},
            {"id": "2", "key": "b"},
        ],
    }
    qs = _iter_config_queries(cfg_multi)
    assert qs == [("1", "a"), ("2", "b")]

    cfg_legacy = {"organization": "org", "project": "proj", "query_id": "3"}
    qs2 = _iter_config_queries(cfg_legacy)
    assert qs2 == [("3", "default")]


def test_read_front_matter_and_body(tmp_path):
    p = tmp_path / "item.md"
    p.write_text("---\nid: 1\n---\n\nBody text", encoding="utf-8")

    fm, body = read_front_matter_and_body(str(p))
    assert fm["id"] == 1
    assert "Body text" in body


def test_extract_local_notes_when_missing():
    body = "# Title\n\nSome description.\n"
    notes = extract_local_notes(body)
    # 默认模板里应包含 标题 和 TODO 字样
    assert "本地备注" in notes
    assert "TODO" in notes


def test_build_front_matter_preserves_custom_fields():
    cfg = {"organization": "org", "project": "proj"}
    wi = WorkItem(
        id=123,
        url="u",
        title="Title",
        work_item_type="User Story",
        state="Active",
        assigned_to="A",
        created_by="C",
        description="desc",
    )
    existing = {"custom": "keep"}

    fm_text = build_front_matter(cfg, wi, existing, azure_deleted=False)
    assert fm_text.startswith("---")
    # 去掉包裹再解析，验证字段
    yaml_text = fm_text.strip()[3:].strip("-").strip()
    data = yaml.safe_load(yaml_text)
    assert data["id"] == 123
    assert data["title"] == "Title"
    assert data["custom"] == "keep"
    assert data["azure_deleted"] is False


def test_build_base_url():
    cfg = {"organization": "org", "project": "proj"}
    assert build_base_url(cfg) == "https://dev.azure.com/org/proj"
