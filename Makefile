PYTHON := python3
VENV   := .venv

.PHONY: help uv-sync test wiki new-css new-frontend

help:
	@echo "可用命令:"
	@echo "  make uv-sync                              - 使用 uv 安装依赖"
	@echo "  make test                                 - 运行测试"
	@echo "  make wiki ARGS='...'                      - 查看/搜索 Wiki 内容"
	@echo "  make new-css PROJECT_NAME=<name>          - 初始化 CSS 定制项目"
	@echo "  make new-frontend MODULE_NAME=<name> MOUNT_PATH=/<path>  - 初始化前端定制模块"
	@echo ""
	@echo "wiki 示例:"
	@echo "  make wiki ARGS='--list-wikis'"
	@echo "  make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 241'"
	@echo "  make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --search 定制化开发速查清单'"

uv-sync:
	uv sync

test:
	. $(VENV)/bin/activate && pytest

wiki:
	@if [ -z "$(ARGS)" ]; then \
		echo "❌ 请指定 ARGS 参数"; \
		echo "示例: make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --search 关键字'"; \
		exit 1; \
	fi
	. $(VENV)/bin/activate && $(PYTHON) -m serviceme_dev wiki $(ARGS)

new-css:
	@if [ -z "$(PROJECT_NAME)" ]; then \
		echo "❌ 请指定 PROJECT_NAME"; \
		echo "用法: make new-css PROJECT_NAME=elc-theme"; \
		exit 1; \
	fi
	. $(VENV)/bin/activate && $(PYTHON) -m serviceme_dev scaffold new-css $(PROJECT_NAME)

new-frontend:
	@if [ -z "$(MODULE_NAME)" ] || [ -z "$(MOUNT_PATH)" ]; then \
		echo "❌ 请指定 MODULE_NAME 和 MOUNT_PATH"; \
		echo "用法: make new-frontend MODULE_NAME=elc-portal MOUNT_PATH=/elc-portal"; \
		exit 1; \
	fi
	. $(VENV)/bin/activate && $(PYTHON) -m serviceme_dev scaffold new-frontend $(MODULE_NAME) $(MOUNT_PATH)
