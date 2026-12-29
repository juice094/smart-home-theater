# 智能家庭影院 · 测试指南

> 本文档面向开发/测试人员，说明如何在本项目（smart-home-theater）中运行自动化测试、补充测试，以及在不同设备上进行全量功能验证。

---

## 1. 环境准备

### 1.1 安装依赖

```bash
pip install -r requirements.txt
```

如需覆盖率报告，额外安装：

```bash
pip install pytest-cov
```

### 1.2 准备运行时数据

部分集成测试依赖 `web/data/` 下的 CSV / SQLite / pickle 文件。首次测试前建议执行分析流程：

```bash
python pipelines/movie/analyzer/analyze.py
```

或使用 Makefile 快捷命令：

```bash
make analyze
```

如果已有 `data/raw/movie/movies_enriched.csv`，分析流程会生成：

- `web/data/movies.csv`
- `web/data/movies_full.csv`
- `web/data/dashboard.csv`
- `web/data/tfidf_index.pkl`
- `web/data/movies.db`

### 1.3 环境变量

测试使用独立的临时 SQLite 数据库，不会污染生产 `web/data/movies.db`。但某些路由测试依赖 `.env` 中可选的 `ADMIN_TOKEN`，可通过环境变量临时设置：

```bash
# Windows (Git Bash)
export ADMIN_TOKEN=test-token

# Windows (CMD)
set ADMIN_TOKEN=test-token

# Windows (PowerShell)
$env:ADMIN_TOKEN="test-token"
```

---

## 2. 测试架构

测试目录结构：

```
tests/
├── conftest.py                 # 共享 fixtures
├── evaluation/                 # 检索效果评估
│   └── test_retrieval_metrics.py
├── integration/                # Flask 应用集成测试
│   └── test_web_app.py
└── unit/                       # 单元测试
    ├── test_ai_service.py
    ├── test_analyzer_cleaners.py
    ├── test_analyzer_dimensions.py
    ├── test_analyzer_indexer.py
    ├── test_cache.py
    ├── test_core_utils.py
    ├── test_enrichment_service.py
    ├── test_movies_insights.py
    ├── test_movies_loader.py
    ├── test_movies_service.py
    ├── test_rag_engine.py
    ├── test_routes_admin.py
    ├── test_routes_images.py
    ├── test_routes_users.py
    ├── test_tvbox_engine.py
    ├── test_tvbox_service.py
    └── test_user_service.py
```

主要 fixtures（见 `tests/conftest.py`）：

| Fixture | 说明 |
| ------- | ---- |
| `client` | Flask 测试客户端，使用临时数据库与内存缓存 |
| `sample_movies` | 用于服务层测试的小型电影列表 |
| `sample_movie` | 单部电影字典 |
| `tvbox_config_text` | 示例 TVBox 配置文本 |

---

## 3. 运行测试

### 3.1 运行全部测试

```bash
python -m pytest
```

### 3.2 运行指定目录/文件

```bash
# 仅单元测试
python -m pytest tests/unit

# 仅集成测试
python -m pytest tests/integration

# 单个文件
python -m pytest tests/unit/test_movies_loader.py -v
```

### 3.3 运行覆盖率（需安装 pytest-cov）

```bash
python -m pytest --cov=core --cov=sources --cov=web --cov-report=term-missing
```

### 3.4 lint 检查

```bash
python -m ruff check .
```

### 3.5 自动格式化

```bash
python -m ruff format .
```

### 3.6 一键 lint + 测试

```bash
make check
```

等价于：

```bash
python -m ruff check . && python -m pytest
```

---

## 4. 常见测试场景

### 4.1 新增服务函数

建议在 `tests/unit/test_<模块>.py` 中添加纯函数测试，使用 fixtures 准备输入数据，避免直接操作数据库或网络。

### 4.2 新增 Flask 路由

- 若路由属于现有 Blueprint（如 `movies` / `users` / `admin`），在对应 `test_routes_*.py` 中补充。
- 若新增 Blueprint，新建 `tests/unit/test_routes_<name>.py`，并通过 `client` fixture 发送请求。
- 管理接口测试若涉及 `ADMIN_TOKEN`，使用 `monkeypatch.setenv` 或 `monkeypatch.delenv` 控制。

### 4.3 新增 analyzer 子模块

`pipelines/movie/analyzer/` 已拆分为：

- `cleaners.py`
- `dimensions.py`
- `indexer.py`
- `main.py`

新增维度统计时，在 `tests/unit/test_analyzer_dimensions.py` 参考现有 `TestAnalyze`、`TestGenreDistribution` 等类添加断言。

### 4.4 新增 movies 子模块

`web/services/movies/` 已拆分为：

- `loader.py`
- `filter.py`
- `insights.py`
- `__init__.py`

请按子模块选择对应测试文件，避免继续使用旧的 `test_movies_service.py` 测试新函数。

---

## 5. 跨设备全量测试

将项目迁移到其他设备后，建议按以下顺序执行：

1. **环境检查**：`python --version` >= 3.10，`pip install -r requirements.txt` 成功。
2. **数据准备**：运行 `python pipelines/movie/analyzer/analyze.py`。
3. **lint**：`python -m ruff check .` 无报错。
4. **单测+集成**：`python -m pytest` 全部通过。
5. **启动服务**：`python run.py`，确认端口无占用。
6. **冒烟测试**：按 `docs/FULL_TEST_CHECKLIST.md` 逐项检查页面与 API。

详细清单见 `docs/FULL_TEST_CHECKLIST.md`。

---

## 6. 注意事项

- 测试不依赖真实网络，所有外部调用均已 mock。
- TVBox 搜索/解析测试使用内存中的 `tvbox_config_text`，不会请求远程 API。
- AI SSE 流测试使用 mock provider，避免消耗真实 API Key。
- 覆盖率工具可选；若未安装，运行普通 `python -m pytest` 即可。
- 遇到 `sklearn` 的 `token_pattern` 警告可忽略，不影响测试结果。
