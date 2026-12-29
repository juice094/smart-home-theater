# 智能家庭影院 · AI Agent 项目指南

> 本文件面向 AI 编码助手。阅读前默认不了解本项目。
> 基于项目实际文件与配置编写，覆盖技术栈、构建流程、模块划分、编码规范、测试策略与安全注意事项。

---

## 1. 项目概述

- **名称**：smart-home-theater（智能家庭影院）
- **版本**：2.0.0
- **语言 / 运行时**：Python >= 3.10
- **核心目标**：基于豆瓣电影 Top250 / 高分片库的数据可视化与家庭影院点播系统。
  - 课程侧：数据分析大屏、统计图表、AI 推荐与简报。
  - 实用侧：电影浏览器、收藏夹、TVBox 源接入点击即播。
- **数据流**：`discover → crawl → enrich → analyze → web`

---

## 2. 技术栈

| 层级 | 技术 |
|------|------|
| Web 框架 | Flask 3.x |
| 爬虫 | requests, beautifulsoup4, lxml, selenium |
| 数据分析 | pandas, numpy, scikit-learn |
| AI 接口 | openai（支持 DeepSeek 官方 / OpenAI 兼容 / 本地 clarity-gateway / mock 调试模式） |
| 数据源 | 豆瓣（主数据源）、TMDB（补全/添加电影） |
| 数据存储 | CSV（数据集）+ SQLite（用户状态、KV 缓存）+ pickle（TF-IDF 索引） |
| 环境管理 | python-dotenv |
| 代码质量 | ruff（lint + format） |
| 测试 | pytest, pytest-cov |
| 前端 | Jinja2 模板 + 原生 JS/CSS，无框架；图表使用 ECharts |

---

## 3. 项目结构与模块划分

```
run.py                         # 项目根目录启动入口（端口检查 + Flask 启动）
├── core/                      # 共享层
│   ├── __init__.py
│   ├── base_crawler.py        # 爬虫基础类
│   ├── config.py              # 集中配置：路径、API Key、默认值、缓存 TTL、TVBox 常量
│   └── utils.py               # 通用工具：truncate, format_number, escape_html, escape_js 等
├── web/                       # Flask Web 应用
│   ├── __init__.py            # 空文件，保留兼容
│   ├── app.py                 # 应用工厂：创建 app、注册 Blueprint、初始化数据库
│   ├── rag_engine.py          # TF-IDF 检索：加载 pickle 索引、余弦相似度搜索
│   ├── utils.py               # Web 层工具：图片缓存/校验/SSRF 检查
│   ├── routes/                # Flask Blueprints
│   │   ├── __init__.py
│   │   ├── pages.py           # 页面路由
│   │   ├── api.py             # REST API（电影/搜索/收藏/偏好/图片代理/大屏/缓存/管理接口）
│   │   ├── sse.py             # SSE 流式 AI API
│   │   └── tvbox.py           # TVBox 相关路由
│   ├── services/              # 业务服务层（不直接依赖 Flask 请求上下文）
│   │   ├── __init__.py
│   │   ├── db.py              # SQLite 初始化与请求级连接
│   │   ├── movies.py          # 电影数据加载、过滤、排序、分页、搜索、洞察
│   │   ├── user.py            # 收藏夹、偏好、画像、家庭模式过滤、AI 聊天记录
│   │   ├── cache.py           # SQLite-backed KV 缓存
│   │   ├── tvbox.py           # TVBox 配置、缓存、搜索/详情/解析
│   │   ├── enrichment.py      # 数据补全与后台刷新任务
│   │   ├── search_and_add.py  # 通过 TMDB 搜索并添加电影到本地片库
│   │   ├── tmdb_client.py     # TMDB API 客户端
│   │   └── ai/                # AI 服务子包
│   │       ├── __init__.py
│   │       ├── core.py        # OpenAI 兼容客户端、SSE 流、通用调用
│   │       ├── prompts.py     # Prompt 模板
│   │       ├── query_expansion.py
│   │       └── mock.py        # mock 模式流式输出
│   ├── templates/             # Jinja2 HTML 模板
│   │   ├── header.html
│   │   ├── index.html
│   │   ├── browse.html
│   │   ├── movie.html
│   │   ├── play.html
│   │   ├── tv.html
│   │   ├── dashboard.html
│   │   ├── watchlist.html
│   │   ├── ai_briefing.html
│   │   ├── ai_assistant.html
│   │   └── compare.html
│   ├── static/                # CSS / JS / 截图 / 第三方库
│   │   ├── css/style.css
│   │   ├── css/tv.css
│   │   ├── css/cinema.css
│   │   ├── js/app.js
│   │   ├── js/dashboard.js
│   │   ├── js/player.js
│   │   ├── vendor/echarts.min.js
│   │   ├── js/marked.min.js
│   │   ├── js/lucide.min.js
│   │   └── screenshots/
│   └── data/                  # 运行时数据：CSV、SQLite、缓存、TF-IDF 索引
├── pipelines/movie/           # 电影业务线：数据采集与分析
│   ├── __init__.py
│   ├── analyzer/
│   │   ├── __init__.py
│   │   └── analyze.py         # 清洗数据并生成 Web 所需 CSV + TF-IDF 索引
│   ├── core/
│   │   ├── __init__.py
│   │   └── movie_store.py     # 电影数据存储与去重合并
│   └── crawler/               # 发现/爬取/API 补全/深度补全/海报下载
│       ├── __init__.py
│       ├── schema.py
│       ├── discover_movies.py
│       ├── douban_spider.py
│       ├── douban_parser.py
│       ├── douban_api.py
│       ├── selenium_crawler.py
│       ├── fetch_high_rated.py
│       ├── fetch_high_rated_selenium.py
│       ├── fetch_high_rated_lite.py
│       ├── enrich_from_api.py
│       ├── batch_enrich.py
│       ├── deep_enrich.py
│       └── download_posters.py
├── sources/                   # 第三方源接入
│   ├── __init__.py
│   └── tvbox/
│       ├── __init__.py
│       ├── engine.py          # TVBoxConfig: 加载/搜索/详情/解析 CMS API 源
│       └── data/
│           └── tvbox_config.json   # 本地 TVBox 配置缓存
├── data/                      # 项目数据资产
│   ├── raw/movie/             # 原始爬取数据（movies_enriched.csv 是分析输入）
│   ├── processed/             # 清洗后数据
│   ├── cache/                 # 缓存
│   ├── external/              # 外部配置、Cookie 等
│   ├── bilibili/
│   ├── github/
│   └── xiaoheihe/
├── scripts/                   # 工具脚本
│   ├── refresh_movies.py      # 一键刷新：爬虫（可选）+ 分析
│   ├── generate_ppt.py        # 生成答辩 PPT
│   ├── build_ppt.py           # PPT 构建辅助
│   ├── _ppt_funcs.py          # PPT 函数封装
│   ├── ppt_helpers.py         # PPT 工具函数
│   ├── benchmark_scale.py     # 性能基准
│   ├── debug_static.py        # 静态文件调试
│   ├── eval_retrieval.py      # 检索评估
│   ├── merge_datasets.py      # 数据集合并
│   ├── tag_movies.py          # 电影标签处理
│   └── _tmdb_fetch.py         # TMDB 数据抓取
├── tests/                     # pytest 测试
│   ├── __init__.py
│   ├── conftest.py            # 共享 fixtures（Flask 测试客户端、临时数据库、TVBox 配置）
│   ├── unit/                  # 单元测试
│   │   ├── __init__.py
│   │   ├── test_core_utils.py
│   │   ├── test_movies_service.py
│   │   ├── test_user_service.py
│   │   ├── test_cache.py
│   │   ├── test_tvbox_service.py
│   │   ├── test_tvbox_engine.py
│   │   ├── test_ai_service.py
│   │   ├── test_enrichment_service.py
│   │   └── test_rag_engine.py
│   ├── integration/           # 集成测试（Flask app）
│   │   ├── __init__.py
│   │   └── test_web_app.py
│   └── evaluation/            # 检索评估测试
│       ├── __init__.py
│       └── test_retrieval_metrics.py
├── pyproject.toml             # ruff + pytest 配置
├── Makefile                   # 常用命令快捷方式
├── requirements.txt           # 依赖清单
├── .env.example               # 环境变量示例
├── .pre-commit-config.yaml    # pre-commit: ruff + pytest
└── README.md
```

---

## 4. 构建、运行与数据准备命令

```bash
# 安装依赖
pip install -r requirements.txt

# 启动开发服务
python run.py
# 或直接启动（跳过端口占用检查）
python web/app.py

# 准备/刷新运行时数据（仅分析流程）
make analyze
# 或
python scripts/refresh_movies.py

# 重新抓取 + 分析（需要有效网络与 Cookie）
python scripts/refresh_movies.py --crawl

# 完整流程：发现 + API 补全 + Selenium 深度补全 + 海报下载 + 分析
python scripts/refresh_movies.py --deep

# 仅运行分析流程
python scripts/refresh_movies.py --only-analyze
```

Makefile 可用命令：

| 命令 | 说明 |
|------|------|
| `make install` | 安装依赖 |
| `make analyze` | 运行数据分析流程 |
| `make refresh` | `analyze` 的别名 |
| `make test` | 运行测试 |
| `make lint` | 运行 ruff 检查 |
| `make format` | 运行 ruff 格式化 |
| `make check` | 运行 lint + test |

- 默认服务地址：`http://127.0.0.1:5000`
- 端口可通过环境变量 `FLASK_PORT` 修改。
- 分析流程输入：`data/raw/movie/movies_enriched.csv`
- 分析流程输出：`web/data/*.csv`、`web/data/tfidf_index.pkl`、`web/data/movies.db` 等。

---

## 5. 测试命令

```bash
# 运行全部测试
python -m pytest

# 带覆盖率
python -m pytest --cov=core --cov=sources --cov=web

# lint
make lint

# 自动格式化
make format

# lint + test
make check
```

- 测试配置位于 `pyproject.toml` 的 `[tool.pytest.ini_options]`。
- `tests/conftest.py` 提供 `client` fixture，使用临时 SQLite 数据库，避免污染生产数据。
- pre-commit 配置在 `.pre-commit-config.yaml` 中，提交前会自动运行 ruff（含 fix）与 pytest。
- 当前测试套件共 101 项，全部通过。

---

## 6. 代码风格规范

- **Linter / Formatter**：ruff（配置见 `pyproject.toml`）。
- **Python 版本目标**：3.10。
- **行长度**：100 字符。
- **引号**：双引号。
- **缩进**：空格。
- **Docstring**：Google 风格。
- **注释语言**：业务逻辑解释使用中文；代码标识符（变量/函数/类/模块名）使用英文。
- **导入**：项目通过 `sys.path.insert(0, str(ROOT))` 支持多种导入方式，因此 `E402`（非顶部导入）被 ruff 忽略。
- **最小可行原则**：项目偏好简单方案，例如 TF-IDF 而非 sentence-transformers、正则分词而非 jieba、裸 SQL 而非 ORM。

---

## 7. 架构关键约定

- **Flask Blueprints**：`web/app.py` 只负责创建应用与注册 Blueprint；业务逻辑在 `web/services/`。
- **集中配置**：所有路径、API Key、默认值、魔法常量均来自 `core/config.py`，通常以 `app_config` 别名导入。
- **CSV 数据集缓存**：`movies.load_movies()` 使用模块级 `_movies_cache`，TTL 60 秒；URL 加 `refresh=1` 可强制刷新。
- **KV 缓存**：`web/services/cache.py` 提供 SQLite-backed `kv_store`，用于 TVBox 搜索/解析、影片洞察、大屏聚合数据、AI 模型列表；TTL 见 `core/config.py`。
- **SQLite 用户状态**：`web/data/movies.db` 存储收藏夹、偏好、画像、TVBox 缓存、AI 聊天记录；WAL 模式；无迁移脚本，启动时 `db.init_db()` 建表。
- **SSE 流式接口**：AI 相关端点使用 `stream_with_context` + `text/event-stream` 返回流式响应。
- **图片代理**：`/api/proxy-image` 缓存外部海报到本地，并通过 magic-byte 校验拒绝反爬 HTML。
- **TF-IDF RAG**：`analyze.py` 构建 pickle 索引，`rag_engine.py` 加载后做余弦相似度搜索，再交 LLM 重排。分词采用中文 2-4 字滑动窗口 + 2 字符以上字母/数字，不依赖 jieba。
- **静态文件路由**：显式注册 `/static/<path:filename>`，附加长期 `Cache-Control`。
- **前端缓存**：`web/static/js/app.js` 的 `cachedFetch` 缓存 `/api/summary`、数据集、大屏数据 5 分钟。
- **AI 服务商**：`core/config.py` 中 `AI_PROVIDERS` 定义可选 provider（mock / deepseek / clarity_gateway / openai_compatible），前端设置面板可动态选择并覆盖 base_url / model / api_key。
- **TVBox 配置**：实际本地缓存路径为 `sources/tvbox/data/tvbox_config.json`。启动时若本地无有效配置，引擎会自动尝试从 `core/config.py` 中的 `DEFAULT_TVBOX_SOURCE` 加载精简源；若配置源数量超过 20 个，会自动切换为精简源以避免首次搜索超时。

---

## 8. 主要页面与 API

### 页面

| 路径 | 说明 |
|------|------|
| `/` | 首页：统计摘要、AI 推荐、数据图表 |
| `/browse` | 电影浏览器：搜索、过滤、排序、分页 |
| `/movie` | 影片数据名片：影院感详情 + 数据洞察 |
| `/play` | 视频播放页（支持 TVBox 源与直链） |
| `/tv` | 大屏模式 |
| `/watchlist` | 我的收藏夹 |
| `/ai-briefing` | AI 影评简报 |
| `/ai-assistant` | AI 助手对话页 |
| `/compare` | 电影对比 |
| `/dashboard` | 数据探索大屏 |

### 主要 API

#### 数据集与电影

| 路径 | 说明 |
|------|------|
| `GET /api/<dataset>` | 通用分析数据集返回，`dataset` 需在 `core/config.py` 的 `DATASETS` 列表中 |
| `GET /api/summary` | 统计摘要 |
| `GET /api/movies` | 电影列表（支持过滤、排序、分页） |
| `GET /api/movies/<id>` | 电影详情 |
| `GET /api/movies/<id>/insights` | 影片数据洞察 |
| `GET /api/movies/random` | 随机推荐一部电影 |
| `GET /api/movies/random/batch` | 批量随机推荐（去重） |
| `GET /api/movies/titles` | 所有电影片名与 id 对照表 |
| `GET /api/search` | 全文搜索 |
| `GET /api/dashboard-data` | 数据大屏聚合指标 |

#### 用户状态

| 路径 | 说明 |
|------|------|
| `GET /api/watchlist` | 获取收藏夹 |
| `POST /api/watchlist` | 添加收藏 |
| `DELETE /api/watchlist/<id>` | 删除收藏 |
| `GET /api/preferences` | 获取用户偏好 |
| `PUT /api/preferences` | 更新用户偏好 |
| `GET /api/user-profile` | 获取用户画像 |
| `PUT /api/user-profile` | 更新用户画像 |
| `GET /api/ai/chat-history` | 获取 AI 聊天记录 |
| `POST /api/ai/chat-history` | 保存 AI 聊天记录 |

#### AI（SSE 流式，除 providers/models 外）

| 路径 | 说明 |
|------|------|
| `GET /api/ai/providers` | 可用 AI 服务商列表（不含敏感凭据） |
| `GET /api/ai/models` | 按 provider 拉取远端可用模型列表 |
| `POST /api/recommend` | AI 个性化推荐（SSE） |
| `POST /api/smart-recommend` | RAG 模糊找片（SSE） |
| `POST /api/ai-briefing` | AI 影评简报（SSE） |
| `POST /api/dashboard-insight` | 数据大屏 AI 解读（SSE） |
| `POST /api/movie-insight` | AI 单部影片深度洞察（SSE） |

#### TVBox

| 路径 | 说明 |
|------|------|
| `GET /api/tvbox/config` | 获取当前 TVBox 配置状态 |
| `POST /api/tvbox/config` | 加载 TVBox 配置（url 或 raw json） |
| `GET /api/tvbox/sources` | 列出已加载源 |
| `GET /api/tvbox/search` | 搜索影片 |
| `GET /api/tvbox/detail` | 影片详情 |
| `GET /api/tvbox/resolve` | 解析播放直链 |
| `GET /api/tvbox/community-sources` | 社区源列表 |

#### 图片代理与缓存

| 路径 | 说明 |
|------|------|
| `GET /api/proxy-image?url=...` | 代理外部海报图片，带本地缓存与 SSRF 校验 |
| `POST /api/cache/clear` | 清除应用/前端缓存（scope: all/movies/tvbox/dashboard/insights/poster） |

#### 管理接口（可选 ADMIN_TOKEN 鉴权）

| 路径 | 说明 |
|------|------|
| `POST /api/admin/refresh` | 后台启动全库刷新/扩展（mode: analyze/crawl/deep） |
| `GET /api/admin/refresh/status` | 获取后台刷新任务状态与日志末尾 |
| `POST /api/admin/enrich-movie` | 单部电影 API 补全 |
| `POST /api/admin/search-preview` | 预览 TMDB 搜索结果，不入库 |
| `POST /api/admin/search-and-add` | 搜索 TMDB 并添加电影到本地片库 |
| `POST /api/admin/analyze` | 立即触发 analyze.py 重新生成 web/data/ |

---

## 9. 环境配置

复制 `.env.example` 为 `.env` 并根据需要填写：

```bash
cp .env.example .env
```

关键变量：

| 变量 | 说明 |
|------|------|
| `AI_MODE` | `mock`（团队调试，不调用真实 LLM） / `production`（真实 LLM） |
| `AI_PROVIDER` | 默认 AI 服务商，可选 `mock` / `deepseek` / `clarity_gateway` / `openai_compatible`；`.env.example` 未列出，但 `core/config.py` 会读取，默认 `deepseek` |
| `DEEPSEEK_API_KEY` | DeepSeek API Key |
| `DEEPSEEK_BASE_URL` | 默认 `https://api.deepseek.com` |
| `USE_CLARITY_GATEWAY` | 是否启用本地 LLM 网关 |
| `CLARITY_GATEWAY_URL` | 本地网关地址，默认 `http://127.0.0.1:18790/v1` |
| `ADMIN_TOKEN` | 管理接口鉴权令牌（可选，不设置则不启用鉴权） |
| `TMDB_API_KEY` | TMDB API Key（豆瓣 API 风控时的替代补全方案） |
| `HTTP_PROXY` | HTTP 代理（中国大陆访问 TMDB/豆瓣图片时可能需要） |
| `FLASK_DEBUG` | `true` / `false` |
| `FLASK_PORT` | 服务端口，默认 5000 |

- 敏感信息（API Key、Cookie、Admin Token）必须通过 `.env` 管理，不得提交到仓库。
- TVBox 配置本地缓存路径为 `sources/tvbox/data/tvbox_config.json`，也可通过接口 POST 原始配置或 URL 重新加载。
- 管理接口在设置 `ADMIN_TOKEN` 后，需在请求头中携带 `X-Admin-Token`。

---

## 10. 安全注意事项

- **API Key 与 Cookie**：存于 `.env`，`.gitignore` 中已排除 `.env`、数据库、pickle、缓存等文件，确保不提交。
- **Admin Token**：未设置时不启用管理接口鉴权；设置后务必保管好，避免未授权的数据刷新/入库。
- **图片代理 SSRF**：`/api/proxy-image` 对目标域名做白名单/校验，并通过 magic-byte 拒绝非图片响应。
- **外部 TVBox 源**：仅做解析与播放接入，不建源、不存储视频内容。
- **豆瓣爬虫**：遵守豆瓣 robots.txt 与服务条款，合理控制请求频率；Cookie 通过 `data/external/` 管理。
- **No ORM / 无迁移**：服务层直接写 SQL，修改表结构时需在 `web/services/db.py` 同步更新建表语句，并考虑旧数据兼容。
- **输入校验**：信任边界（图片 URL、TVBox API 地址、用户偏好、TMDB 搜索参数）应在服务层做校验，避免开放重定向或 SSRF。
- **代理与 SSL**：仅在配置了 `HTTP_PROXY` 时才使用代理并跳过 SSL 验证，避免无代理环境下的中间人风险。

---

## 11. 扩展其他业务线

新增业务（如图书、音乐）时，按电影业务线模式创建目录：

```
pipelines/book/crawler/
pipelines/book/analyzer/
data/raw/book/
data/processed/book/
web/templates/book/
web/routes/book.py
web/services/book.py
```

然后在 `web/app.py` 的 `create_app()` 中注册对应 Blueprint。

---

## 12. 已知约束

- 未配置 CI/CD，规模化前需自行添加 GitHub Actions 等。
- 无数据库迁移脚本；SQLite 表结构由 `db.init_db()` 在启动时创建。
- 静态资源文件名不含 hash，长期缓存依赖前端与手动刷新机制。
- 项目使用中文注释，AI 生成代码时建议保持中文业务注释 + 英文标识符的风格。
- AI 服务商配置在前端可动态覆盖，服务端默认值仅作为兜底。
- `web/services/tvbox.py` 中声明的 `CONFIG_PATH` 仅用于状态展示；实际 TVBox 配置读写由 `sources/tvbox/engine.py` 管理，路径为 `sources/tvbox/data/tvbox_config.json`。
