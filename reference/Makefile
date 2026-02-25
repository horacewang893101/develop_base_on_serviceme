PYTHON := python3
VENV := .venv

.PHONY: help init uv-sync test pull new push push-all index view wiki

help:
	@echo "常用命令:"
	@echo "  make init     - 使用 pip 创建虚拟环境并安装依赖"
	@echo "  make uv-sync  - 使用 uv 根据 pyproject.toml 安装依赖"
	@echo "  make test     - 运行 pytest"
	@echo "  make pull     - 从 Azure DevOps 拉取需求到本地"
	@echo "  make new      - 在本地创建一个新需求"
	@echo "  make push     - 推送本地需求到 Azure DevOps（智能模式：仅推送 git 变更和新建文件）"
	@echo "  make push-all - 推送所有本地需求到 Azure DevOps（全量模式）"
	@echo "  make index    - 仅刷新本地需求索引"
	@echo "  make view STORY_ID=<id> - 查看指定 Work Item 的详细信息"
	@echo "  make wiki ARGS='--url <url>' - 查看/搜索 Wiki 内容"

init:
	$(PYTHON) -m venv $(VENV)
	. $(VENV)/bin/activate && pip install --upgrade pip && pip install -e '.[dev]'

uv-sync:
	uv sync

test:
	. $(VENV)/bin/activate && pytest

pull:
	. $(VENV)/bin/activate && $(PYTHON) -m requirements_sync pull

new:
	. $(VENV)/bin/activate && $(PYTHON) -m requirements_sync new

push:
	. $(VENV)/bin/activate && $(PYTHON) -m requirements_sync push

push-all:
	. $(VENV)/bin/activate && $(PYTHON) -m requirements_sync push --all

index:
	. $(VENV)/bin/activate && $(PYTHON) -m requirements_sync index

view:
	@if [ -z "$(STORY_ID)" ]; then \
		echo "❌ 请指定 STORY_ID 参数"; \
		echo "用法: make view STORY_ID=7120"; \
		exit 1; \
	fi
	. $(VENV)/bin/activate && $(PYTHON) -m requirements_sync view $(STORY_ID)

wiki:
	@if [ -z "$(ARGS)" ]; then \
		echo "❌ 请指定 ARGS 参数"; \
		echo "示例: make wiki ARGS='--url https://dev.azure.com/.../_wiki/wikis/xxx/123/home'"; \
		echo "示例: make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --search 关键字'"; \
		exit 1; \
	fi
	. $(VENV)/bin/activate && $(PYTHON) -m requirements_sync wiki $(ARGS)
