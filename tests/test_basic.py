"""ServiceMe Dev 工具包基础测试。"""


def test_import():
    """包可以正常导入。"""
    from serviceme_dev import wiki_command  # noqa: F401
    assert wiki_command is not None


def test_config_load(tmp_path):
    """配置文件加载正常。"""
    import yaml
    cfg = tmp_path / "test_config.yaml"
    cfg.write_text("organization: test\nproject: test\n")

    from serviceme_dev.config import load_config
    data = load_config(str(cfg))
    assert data["organization"] == "test"
