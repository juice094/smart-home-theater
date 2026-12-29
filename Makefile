.PHONY: help install analyze refresh test lint format check

help:
	@echo "可用命令:"
	@echo "  make install  - 安装依赖"
	@echo "  make analyze  - 运行数据分析流程"
	@echo "  make refresh  - 刷新运行时数据（analyze 别名）"
	@echo "  make test     - 运行测试"
	@echo "  make lint     - 运行 ruff 检查"
	@echo "  make format   - 运行 ruff 格式化"
	@echo "  make check    - 运行 lint + test"

install:
	pip install -r requirements.txt

analyze:
	python pipelines/movie/analyzer/analyze.py

refresh: analyze

test:
	python -m pytest

lint:
	python -m ruff check .

format:
	python -m ruff format .

check: lint test
