# 更新日志

本文件遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/) 格式。

## [Unreleased]

### Added

- 新增 `docs/TESTING.md` 与 `docs/FULL_TEST_CHECKLIST.md`，完善跨设备测试文档。
- 新增单元测试：
  - `tests/unit/test_movies_loader.py`
  - `tests/unit/test_movies_insights.py`
  - `tests/unit/test_analyzer_cleaners.py`
  - `tests/unit/test_analyzer_dimensions.py`
  - `tests/unit/test_analyzer_indexer.py`
  - `tests/unit/test_routes_users.py`
  - `tests/unit/test_routes_admin.py`
  - `tests/unit/test_routes_images.py`
- 新增 GitHub 标准说明文件：README、LICENSE（MIT）、CONTRIBUTING.md、CHANGELOG.md。

### Changed

- 重构 `web/services/movies.py` 为包结构：`loader.py`、`filter.py`、`insights.py`。
- 重构 `web/routes/api.py` 为多个 Blueprint：`datasets.py`、`movies.py`、`users.py`、`images.py`、`admin.py`。
- 拆分 `pipelines/movie/analyzer/analyze.py` 为 `cleaners.py`、`dimensions.py`、`indexer.py`、`main.py`。
- 更新 README.md，补充 badges、功能特性、技术栈、部署建议、贡献指南等。

### Fixed

- 修复 routes 测试中 `monkeypatch.setattr` 字符串形式不生效的问题。
- 修复用户偏好/画像测试断言顺序，改为先 PUT 再 GET。

## [2.0.0] - 2026-07-02

### Added

- 智能家庭影院 v2 完整实现：数据可视化、AI 助手、TVBox 播放、用户状态、管理后台。
- Flask 3.x Web 应用与 Blueprint 架构。
- 基于 TF-IDF 的 RAG 检索与 LLM 重排。
- SQLite 持久化用户状态与 KV 缓存。
- pytest 测试套件与 ruff 代码规范。
- Makefile 常用命令快捷方式。

[Unreleased]: https://github.com/yourusername/smart-home-theater/compare/v2.0.0...HEAD
[2.0.0]: https://github.com/yourusername/smart-home-theater/releases/tag/v2.0.0
