# 智能家庭影院 · Smart Home Theater

## Overview
- **Language / runtime**: Python 3
- **Framework**: Flask (no ORM; routes split into Blueprints, services hold business logic)
- **Purpose**: Douban Movie Top250 data visualization, AI-powered recommendation, and TVBox source streaming — serving both a data-analysis dashboard and a family home theater

## Common Commands

| Task | Command |
|------|---------|
| Install deps | `make install` 或 `pip install -r requirements.txt` |
| Run dev server | `python run.py` |
| Run tests (all) | `make test` 或 `python -m pytest` |
| Run tests + coverage | `python -m pytest --cov=core --cov=sources --cov=web` |
| Lint | `make lint` |
| Format | `make format` |
| Lint + test (CI gate) | `make check` |
| Prepare data (analyze) | `make analyze` 或 `python scripts/refresh_movies.py` |
| Refresh data (crawl + analyze) | `python scripts/refresh_movies.py --crawl` |
| Start (direct, skips port check) | `python web/app.py` |

## Architecture

```
run.py                         # Entry: path setup → web.app.run()
├── core/
│   ├── config.py              # 集中配置：路径、API、默认值、TVBox/图片代理常量
│   └── utils.py               # 通用工具：truncate, format, escape
├── web/
│   ├── app.py                 # 应用工厂：创建 Flask app 并注册 Blueprints
│   ├── __init__.py            # 保留兼容：from web import app 得到 web.app 模块
│   ├── rag_engine.py          # TF-IDF retrieval (pickle index, cosine similarity)
│   ├── utils.py               # Web 层通用工具：图片缓存/校验/SSRF 检查
│   ├── routes/                # Flask Blueprints
│   │   ├── pages.py           # 页面路由
│   │   ├── api.py             # REST API（电影/搜索/收藏/偏好/图片代理/大屏）
│   │   ├── sse.py             # SSE 流式 AI API
│   │   └── tvbox.py           # TVBox 相关路由
│   ├── services/              # 业务服务层（不直接依赖 Flask 请求上下文）
│   │   ├── db.py              # SQLite 初始化与请求级连接
│   │   ├── movies.py          # 电影数据加载、过滤、排序、分页、搜索、洞察
│   │   ├── ai.py              # OpenAI 客户端、SSE 流、prompt 构建、画像提取
│   │   ├── tvbox.py           # TVBox 配置、缓存、搜索/详情/解析
│   │   ├── user.py            # 收藏夹、偏好、画像、家庭模式过滤
│   │   ├── cache.py           # SQLite 应用级 KV 缓存（TVBox/insights/dashboard）
│   │   └── enrichment.py      # 电影数据动态补全与批量刷新触发
│   ├── templates/             # Jinja2: index, browse, movie, play, tv, watchlist, compare, dashboard, ai_*
│   ├── static/                # CSS, JS, screenshots
│   └── data/                  # Runtime outputs: CSVs, SQLite DB, TF-IDF index, poster cache
├── pipelines/movie/
│   ├── core/movie_store.py    # 统一存储：canonical-key 去重、多源合并、来源追溯
│   ├── crawler/               # discover → spider → enrich (Douban scraping + API)
│   └── analyzer/analyze.py    # Clean data → 11-dimension analysis → output CSVs + TF-IDF index
├── sources/tvbox/engine.py    # TVBoxConfig: load/search/detail/resolve CMS API sources
├── data/                      # Project data: raw/, processed/, cache/, external/
├── scripts/
│   ├── refresh_movies.py      # 一键刷新：爬虫（可选）+ 分析
│   └── archive/               # Historical one-off scripts (not maintained)
├── tests/                     # pytest: unit/ (core, services, tvbox), integration/ (web app)
├── pyproject.toml             # ruff + pytest 配置
├── Makefile                   # 常用命令快捷方式
└── .pre-commit-config.yaml    # pre-commit: ruff + pytest
```

Data flow: `crawler → data/raw/movie/movies_enriched.csv → analyzer → web/data/*.csv + tfidf_index.pkl → web/routes/*`

## Key Patterns

- **Flask Blueprints**: routes are organized by domain (`pages`, `api`, `sse`, `tvbox`); `web/app.py` only creates the app and registers blueprints.
- **Service layer**: business logic lives in `web/services/*.py`; routes handle HTTP and call services.
- **Configuration centralization**: all paths, API keys, defaults, and magic constants live in `core/config.py` and imported as `app_config`.
- **Module-level CSV cache**: `movies.load_movies()` uses a global `_movies_cache` with 60s TTL — pass `refresh=1` query param to bust.
- **Application-level KV cache**: `web/services/cache.py` provides SQLite-backed `kv_store` for TVBox search/results, movie insights, and dashboard aggregations; TTLs live in `core/config.py`.
- **Data dashboard**: `/dashboard` is the single source for data visualization. It consumes `/api/dashboard-data`, which aggregates ratings, genres, countries, directors, actors, year trends, decade/duration distributions, wordcloud, and TOP movie lists.
- **HTTP cache headers**: `/static/**` serves `immutable` long-term cache; `/api/summary`, `/api/dashboard-data`, and `/api/proxy-image` attach `Cache-Control` with short/medium TTLs.
- **Frontend localStorage cache**: `cachedFetch()` in `web/static/js/app.js` caches `/api/summary`, `/api/<dataset>`, and `/api/dashboard-data` for 5 minutes to reduce repeated requests.
- **Cache clearing**: `/api/cache/clear` supports `scope=all|movies|tvbox|dashboard|insights|poster`; the settings menu exposes a "刷新缓存" button.
- **SSE streaming**: AI endpoints (`/api/recommend`, `/api/smart-recommend`, `/api/ai-briefing`, `/api/movie-insight`) use `stream_with_context` + `text/event-stream` for DeepSeek responses.
- **SQLite WAL mode**: user state (watchlist, preferences, user profile, TVBox cache) lives in `web/data/movies.db`. No migrations — schema created via `db.init_db()` on startup.
- **Image proxy**: `/api/proxy-image` caches external posters locally with magic-byte validation to reject anti-scraping HTML.
- **TF-IDF RAG**: `analyze.py` builds a pickle index; `rag_engine.py` loads it for cosine-similarity search before LLM reranking.
- **Multi-source dedup**: `MovieStore` in `pipelines/movie/core/` uses canonical keys to merge Douban scraping + API data, with `movie_sources.json` tracking provenance per film.
- **Dynamic enrichment**: `web/services/enrichment.py` triggers background crawl/refresh jobs and writes results back to `movies_enriched.csv`, then clears the movies cache.
- **Jinja2 templates**: mostly static HTML with inline `<script>` blocks for dynamic behavior.

## Conventions

- **Code comments**: Chinese for business logic explanations; code identifiers in English
- **Error handling**: try/except with specific messages returned as JSON `{"error": "..."}` + appropriate HTTP status; services log exceptions via `logging`.
- **Lazy/Ponytail**: the project favors minimal viable solutions — TF-IDF over sentence-transformers, simple regex tokenizer over jieba, raw SQL over ORM
- **Testing**: pytest with fixtures in `conftest.py`. Integration tests hit real Flask test client; unit tests cover services with mocks/temp databases.
- **Lint/Format**: ruff (configured in `pyproject.toml`); run `make lint` / `make format`.
- **Pre-commit hooks**: `.pre-commit-config.yaml` runs ruff (lint + format) and pytest on commit. No remote CI pipeline yet — add GitHub Actions before scaling.

## Environment

- Copy `.env.example` → `.env` and set `DEEPSEEK_API_KEY` for AI features
- Default port: 5000 (overridable via `FLASK_PORT` env var)
- TVBox config: loaded from `web/data/tvbox_config.json` or POSTed raw
- Python path: `run.py` inserts project root into `sys.path`; tests do the same in `conftest.py`
