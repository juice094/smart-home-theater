# 智能家庭影院 · 项目目录结构

> 本文件按业务模块整理项目结构，便于在报告、答辩或交接时快速了解项目全貌。
> 数据来源、缓存、海报等大量生成文件已做折叠，具体文件数量以本地实际为准。

```text
<项目根目录>
├── core/                          # 共享基础层
│   ├── __init__.py
│   ├── base_crawler.py            # 爬虫基础类
│   ├── config.py                  # 集中配置（路径、API、缓存 TTL、常量）
│   └── utils.py                   # 通用工具（truncate、escape_html、format_number 等）
│
├── data/                          # 项目数据资产
│   ├── raw/movie/                 # 原始爬取数据（movies_enriched.csv 为分析输入）
│   ├── processed/movie/           # 清洗后数据
│   ├── cache/                     # 通用缓存
│   ├── external/                  # 外部配置、Cookie 等
│   ├── bilibili/                  # Bilibili 数据源（可选扩展）
│   ├── github/                    # GitHub 数据源（可选扩展）
│   └── xiaoheihe/                 # 小黑盒数据源（可选扩展）
│
├── docs/                          # 文档与截图
│   ├── defense/                   # 答辩材料（PPT、技术报告、问答预判等）
│   ├── screenshots/               # 页面截图
│   ├── FULL_TEST_CHECKLIST.md     # 全量功能测试清单
│   ├── TESTING.md                 # 测试指南
│   ├── CHANGELOG.md               # 更新日志
│   ├── CONTRIBUTING.md            # 贡献指南
│   └── PROJECT_WORKTREE.md        # 本文件
│
├── logs/                          # 运行日志
│   ├── crawler_output.log
│   ├── dashboard.log
│   └── server.log
│
├── output/                        # 输出产物（图表、PPT 导出等）
│
├── pipelines/                     # 数据采集与分析流程
│   └── movie/                     # 电影业务线
│       ├── analyzer/              # 数据清洗与分析
│       │   ├── analyze.py         # 分析主入口
│       │   ├── cleaners.py        # 数据清洗工具
│       │   ├── dimensions.py      # 各维度统计
│       │   └── indexer.py         # TF-IDF 索引构建
│       ├── core/
│       │   └── movie_store.py     # 电影数据存储与去重合并
│       └── crawler/               # 发现/爬取/API 补全/海报下载
│           ├── discover_movies.py
│           ├── douban_spider.py
│           ├── selenium_crawler.py
│           ├── enrich_from_api.py
│           ├── batch_enrich.py
│           ├── deep_enrich.py
│           └── download_posters.py
│
├── scripts/                       # 工具脚本
│   ├── refresh_movies.py          # 一键刷新：爬虫（可选）+ 分析
│   ├── merge_datasets.py          # 数据集合并
│   ├── tag_movies.py              # 电影标签处理
│   ├── evaluation/                # 性能/检索评估
│   ├── ppt/                       # 答辩 PPT 生成脚本
│   ├── development/               # 开发调试脚本
│   └── archive/                   # 历史归档脚本
│
├── sources/                       # 第三方源接入
│   └── tvbox/
│       ├── engine.py              # TVBox 配置加载/搜索/详情/解析
│       └── data/
│           └── tvbox_config.json  # TVBox 配置文件
│
├── tests/                         # pytest 测试套件
│   ├── conftest.py                # 共享 fixtures
│   ├── evaluation/                # 检索效果评估
│   ├── integration/               # Flask 应用集成测试
│   └── unit/                      # 单元测试
│       ├── test_core_utils.py
│       ├── test_movies_*.py
│       ├── test_analyzer_*.py
│       ├── test_routes_*.py
│       ├── test_ai_service.py
│       ├── test_tvbox_*.py
│       └── ...
│
├── tmp/                           # 临时文件（git 中保留 .gitkeep）
│
├── web/                           # Flask Web 应用
│   ├── app.py                     # 应用工厂、Blueprint 注册、数据库初始化
│   ├── rag_engine.py              # TF-IDF 检索引擎
│   ├── utils.py                   # Web 层通用工具
│   ├── data/                      # 运行时数据
│   │   ├── *.csv                  # 分析生成的数据集
│   │   ├── movies.db              # SQLite 用户状态与 KV 缓存
│   │   ├── tfidf_index.pkl        # TF-IDF 索引
│   │   ├── cache/                 # KV 缓存
│   │   │   └── posters/           # 海报本地缓存（约 580+ 张图片）
│   │   └── backup/                # 数据备份
│   ├── routes/                    # Flask Blueprints
│   │   ├── pages.py               # 页面路由
│   │   ├── datasets.py            # 数据集 API
│   │   ├── movies.py              # 电影相关 API
│   │   ├── users.py               # 用户状态 API
│   │   ├── images.py              # 图片代理 API
│   │   ├── tvbox.py               # TVBox API
│   │   ├── sse.py                 # AI SSE 流式接口
│   │   └── admin.py               # 管理接口
│   ├── services/                  # 业务服务层
│   │   ├── ai/                    # AI 服务子包
│   │   │   ├── core.py
│   │   │   ├── prompts.py
│   │   │   ├── query_expansion.py
│   │   │   └── mock.py
│   │   ├── movies/                # 电影服务子包
│   │   │   ├── loader.py
│   │   │   ├── filter.py
│   │   │   └── insights.py
│   │   ├── db.py                  # SQLite 初始化与连接管理
│   │   ├── cache.py               # SQLite-backed KV 缓存
│   │   ├── user.py                # 收藏夹/偏好/画像/聊天记录
│   │   ├── tvbox.py               # TVBox 业务服务
│   │   ├── enrichment.py          # 数据补全与后台刷新
│   │   ├── search_and_add.py      # TMDB 搜索并添加电影
│   │   └── tmdb_client.py         # TMDB API 客户端
│   ├── templates/                 # Jinja2 HTML 模板
│   ├── static/                    # CSS / JS / 截图 / 第三方库
│   │   ├── css/
│   │   ├── js/
│   │   ├── vendor/
│   │   └── screenshots/
│   └── __init__.py
│
├── .env                           # 环境变量（不提交到仓库）
├── .env.example                   # 环境变量示例
├── .gitignore
├── .pre-commit-config.yaml
├── AGENTS.md                      # AI 编码助手项目指南
├── CLAUDE.md                      # Claude 相关项目说明
├── CHANGELOG.md                   # 更新日志
├── CONTRIBUTING.md                # 贡献指南
├── LICENSE                        # 个人学习研究使用许可
├── Makefile                       # 常用命令快捷方式
├── pyproject.toml                 # ruff / pytest 配置
├── README.md                      # 项目说明
├── requirements.txt               # 依赖清单
└── run.py                         # 项目启动入口
```

---

## 模块职责速查

| 目录 | 职责 |
| --- | --- |
| `core/` | 被全项目共享的配置、工具、爬虫基类 |
| `pipelines/movie/` | 电影数据的发现、爬取、补全、清洗、分析 |
| `sources/tvbox/` | 第三方 TVBox 源接入与解析 |
| `web/` | Flask Web 应用：页面、API、SSE、业务服务、静态资源 |
| `web/services/` | 不依赖 Flask 请求上下文的业务逻辑 |
| `web/routes/` | Flask Blueprint，负责 HTTP 层编排 |
| `tests/` | 单元测试、集成测试、检索评估 |
| `scripts/` | 一键刷新、评估、PPT 生成等工具脚本 |
| `docs/` | 文档、截图、答辩材料、测试清单 |
| `data/` | 原始与处理后的项目数据资产 |
| `logs/` | 运行时日志 |

---

## 数据流转

```
discover → crawl → enrich → analyze → web
```

1. **发现**：`discover_movies.py` 从豆瓣榜单/片单收集候选 ID。
2. **爬取**：`douban_spider.py` / `selenium_crawler.py` 抓取详情。
3. **补全**：`enrich_from_api.py` / `batch_enrich.py` 通过豆瓣移动 API 补全字段。
4. **分析**：`analyzer/` 清洗数据，生成 Web 端 CSV 数据集与 TF-IDF 索引。
5. **展示**：`web/app.py` 提供页面与 API，支持可视化、AI、TVBox 播放。
