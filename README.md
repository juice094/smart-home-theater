# 智能家庭影院 · 数据可视化与 TVBox 源播放

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.x-black)](https://flask.palletsprojects.com/)
[![pytest](https://img.shields.io/badge/tests-pytest-brightgreen)](https://docs.pytest.org/)
[![ruff](https://img.shields.io/badge/lint-ruff-261230)](https://docs.astral.sh/ruff/)
[![License](https://img.shields.io/badge/license-Personal%20Research%20Only-red.svg)](LICENSE)

> 基于豆瓣电影 Top250 / 高分片库的可视化影院系统。
> 课程侧满足数据分析大屏展示；实用侧支持家庭影院点播，并通过 TVBox 源接入实现点击即播。
>
> ⚠️ **本项目仅供个人学习与研究使用，严禁用于任何商业用途。**

---

## ✨ 功能特性

- **数据可视化**：首页统计摘要、ECharts 图表、数据探索大屏、影片数据名片。
- **电影浏览器**：搜索、过滤、排序、分页，支持多维度筛选。
- **AI 助手**：个性化推荐、RAG 模糊找片、影评简报、数据大屏解读、单部影片深度洞察。
- **TVBox 播放**：接入公开 TVBox 源，搜索影片、解析剧集、点击即播。
- **用户状态**：收藏夹、用户偏好、用户画像、AI 聊天记录持久化。
- **管理后台**：数据刷新、单部补全、TMDB 搜索预览/入库、缓存清理。
- **多层缓存**：SQLite KV 缓存、HTTP 缓存头、前端 localStorage 缓存，减少重复计算。
- **自动化测试**：165+ pytest 用例覆盖核心工具、服务、路由与集成场景。

---

## 🚀 快速开始

### 环境要求

- Python >= 3.10
- 稳定的网络环境（首次分析/爬虫时需要）

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，按需填写 AI、TMDB、代理等配置
```

关键变量说明：

| 变量 | 说明 | 必填 |
| --- | --- | --- |
| `AI_PROVIDER` | AI 服务商：`mock` / `deepseek` / `clarity_gateway` / `openai_compatible` | 否，默认 `mock` |
| `DEEPSEEK_API_KEY` | DeepSeek API Key | 否 |
| `TMDB_API_KEY` | TMDB API Key | 否 |
| `ADMIN_TOKEN` | 管理接口鉴权令牌 | 否 |
| `FLASK_PORT` | 服务端口，默认 `5000` | 否 |

### 3. 准备数据

如果 `web/data/` 下已有生成好的数据集，可直接启动；否则先运行分析流程：

```bash
make analyze
# 或
python scripts/refresh_movies.py
```

输入文件默认为 `data/raw/movie/movies_enriched.csv`，输出到 `web/data/`。

如需同时重新抓取原始数据（需要有效网络与 Cookie）：

```bash
python scripts/refresh_movies.py --crawl
```

完整流程（发现 + API 补全 + Selenium 深度补全 + 海报下载 + 分析）：

```bash
python scripts/refresh_movies.py --deep
```

### 4. 启动服务

```bash
python run.py
```

然后访问 http://127.0.0.1:5000

如果端口被占用，可在 `.env` 中配置 `FLASK_PORT` 更换端口。

---

## 🧪 测试

```bash
# 全部测试
python -m pytest

# lint
make lint

# 自动格式化
make format

# lint + 测试
make check
```

跨设备全量测试清单与详细说明见 [docs/TESTING.md](docs/TESTING.md) 和 [docs/FULL_TEST_CHECKLIST.md](docs/FULL_TEST_CHECKLIST.md)。

---

## 🖼️ 页面预览

| 页面 | 路径 | 说明 |
| --- | --- | --- |
| 首页 | `/` | 统计摘要、AI 推荐、数据图表 |
| 电影浏览器 | `/browse` | 搜索、过滤、排序、分页 |
| 影片详情 | `/movie` | 影院感详情 + 数据洞察 |
| 播放页 | `/play` | 支持 TVBox 源与直链 |
| 大屏模式 | `/tv` | 大屏数据展示 |
| 收藏夹 | `/watchlist` | 我的收藏夹 |
| AI 简报 | `/ai-briefing` | AI 影评简报 |
| AI 助手 | `/ai-assistant` | 对话式 AI 助手 |
| 数据大屏 | `/dashboard` | 数据探索大屏 |
| 对比页 | `/compare` | 电影对比 |

截图目录：[docs/screenshots/](docs/screenshots/)

---

## 📡 主要 API

| 路径 | 说明 |
| --- | --- |
| `GET /api/summary` | 统计摘要 |
| `GET /api/movies` | 电影列表（支持过滤、排序、分页） |
| `GET /api/movies/<id>` | 电影详情 |
| `GET /api/movies/<id>/insights` | 影片数据洞察 |
| `GET /api/search` | 全文搜索 |
| `POST /api/smart-recommend` | RAG 模糊找片（SSE） |
| `POST /api/recommend` | AI 个性化推荐（SSE） |
| `POST /api/ai-briefing` | AI 影评简报（SSE） |
| `GET /api/tvbox/*` | TVBox 源代理 |
| `POST /api/cache/clear` | 清除应用/前端缓存 |

更多 API 详见 [docs/FULL_TEST_CHECKLIST.md](docs/FULL_TEST_CHECKLIST.md)。

---

## 🏗️ 项目结构

```
.
├── core/                     # 共享工具与配置
├── sources/                  # 第三方源接入（TVBox 等）
├── pipelines/                # 数据采集与分析流程
│   └── movie/                # 电影业务线
│       ├── crawler/          # 爬虫
│       └── analyzer/         # 清洗与分析
├── web/                      # Flask Web 应用
│   ├── app.py                # 应用工厂与 Blueprint 注册
│   ├── rag_engine.py         # RAG 检索
│   ├── utils.py              # Web 层通用工具
│   ├── routes/               # Flask Blueprints（页面/API/SSE/TVBox）
│   ├── services/             # 业务服务层（电影/AI/TVBox/用户状态）
│   ├── static/               # CSS / JS / 截图
│   ├── templates/            # HTML 模板
│   └── data/                 # 运行时数据（DB / 缓存 / 分析结果）
├── data/                     # 项目数据资产
│   ├── raw/movie/            # 原始爬取数据
│   ├── processed/            # 清洗后数据（可按业务扩展）
│   ├── cache/                # 缓存
│   └── external/             # 外部配置、Cookie 等
├── scripts/                  # 工具脚本
│   └── refresh_movies.py     # 一键刷新电影数据
├── tests/                    # 测试（pytest）
├── docs/                     # 文档与截图
├── pyproject.toml            # ruff / pytest 配置
├── Makefile                  # 常用命令快捷方式
├── requirements.txt
└── run.py
```

---

## 🧩 扩展其他业务线

新增业务（如图书、音乐）时，按相同模式创建目录：

```
pipelines/book/crawler/
pipelines/book/analyzer/
data/raw/book/
data/processed/book/
web/templates/book/
web/routes/book.py
web/services/book.py
```

并在 `web/app.py` 的 `create_app()` 中注册对应 Blueprint 即可。

---

## 🌐 部署建议

开发环境使用 `python run.py` 即可。生产环境建议：

1. 使用 Gunicorn / uWSGI 等 WSGI 服务器：

```bash
gunicorn -w 4 -b 0.0.0.0:5000 "web.app:create_app()"
```

2. 配置反向代理（Nginx / Caddy）。
3. 关闭 Flask Debug 模式，设置强 `ADMIN_TOKEN`。
4. 将 `.env` 中的敏感信息配置为环境变量，不提交到仓库。
5. 定期备份 `web/data/movies.db` 与分析生成的数据集。

---

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！请阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 了解贡献流程、代码规范与提交信息格式。

## 📜 更新日志

详见 [CHANGELOG.md](CHANGELOG.md)。

## 📄 许可证

本项目仅供个人学习与研究使用，严禁用于任何商业用途。详见 [LICENSE](LICENSE)。

## 🙏 致谢

- 豆瓣电影提供的数据与灵感
- TMDB 提供电影元数据补全接口
- TVBox 开源社区提供的播放源
- Flask、ECharts、scikit-learn 等开源项目

---

> 如果项目对你有帮助，欢迎 Star ⭐
