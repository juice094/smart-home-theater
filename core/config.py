"""
核心配置
集中管理环境变量、路径与全局常量。
"""

import os
from pathlib import Path

# ============================================================
# 路径
# ============================================================
PROJECT_ROOT = Path(__file__).parent.parent
WEB_DIR = PROJECT_ROOT / "web"
SOURCES_DIR = PROJECT_ROOT / "sources"

# 项目原始/持久化数据目录
RAW_DATA_DIR = PROJECT_ROOT / "data"
RAW_MOVIE_DIR = RAW_DATA_DIR / "raw" / "movie"

# Web 运行时数据目录（CSV、SQLite、缓存、TF-IDF 索引等）
WEB_DATA_DIR = WEB_DIR / "data"
WEB_STATIC_DIR = WEB_DIR / "static"
WEB_TEMPLATES_DIR = WEB_DIR / "templates"

# SQLite 用户状态数据库
DB_PATH = WEB_DATA_DIR / "movies.db"

# 海报本地缓存目录
POSTER_CACHE_DIR = WEB_DATA_DIR / "cache" / "posters"

# ============================================================
# AI / LLM 配置
# ============================================================
# AI 运行模式：
#   - mock:    团队调试模式，不调用真实 LLM，返回模拟流式输出
#   - production: 真实 LLM（由用户或环境变量指定 provider）
AI_MODE = os.environ.get("AI_MODE", "production")

# 默认 AI 服务商（可被前端设置覆盖）
AI_PROVIDER = os.environ.get("AI_PROVIDER", "deepseek")

# DeepSeek 直连配置
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = "deepseek-chat"

# 本地 LLM 网关（例如 clarity-gateway 的 OpenAI 兼容接口）
# 开启后，可作为可选 provider 供用户选择，由网关管理多 provider / 账密登录 / 离线模型
USE_CLARITY_GATEWAY = os.environ.get("USE_CLARITY_GATEWAY", "false").lower() == "true"
CLARITY_GATEWAY_URL = os.environ.get("CLARITY_GATEWAY_URL", "http://127.0.0.1:18790/v1")

# DeepSeek device-login 本地网关（deepseek-device-skill serve）
# 不需要官方 API Key，需先在本地启动 deepseek-device-skill serve
USE_DEEPSEEK_DEVICE = os.environ.get("USE_DEEPSEEK_DEVICE", "false").lower() == "true"
DEEPSEEK_DEVICE_BASE_URL = os.environ.get("DEEPSEEK_DEVICE_BASE_URL", "http://127.0.0.1:18791/v1")
DEEPSEEK_DEVICE_MODEL = os.environ.get("DEEPSEEK_DEVICE_MODEL", "deepseek-chat")

# 可选 AI 服务商列表（供前端设置面板展示；不含真实 api_key）
# enabled 规则：mock 在调试模式启用；deepseek 在有 key 时启用；clarity_gateway 在开关开启时启用；
# openai_compatible 始终允许用户自行填写 key/base_url/model
AI_PROVIDERS = [
    {
        "id": "mock",
        "name": "模拟模式（团队调试）",
        "enabled": AI_MODE == "mock",
        "requires_api_key": False,
        "base_url": "",
        "model": "",
    },
    {
        "id": "deepseek",
        "name": "DeepSeek 官方",
        "enabled": bool(DEEPSEEK_API_KEY) or AI_MODE == "mock",
        "requires_api_key": True,
        "base_url": DEEPSEEK_BASE_URL,
        "model": DEEPSEEK_MODEL,
    },
    {
        "id": "clarity_gateway",
        "name": "Clarity 本地网关",
        "enabled": USE_CLARITY_GATEWAY or AI_MODE == "mock",
        "requires_api_key": False,
        "base_url": CLARITY_GATEWAY_URL,
        "model": "deepseek-chat",
    },
    {
        "id": "deepseek_device",
        "name": "DeepSeek Device 网关（本地）",
        "enabled": USE_DEEPSEEK_DEVICE or AI_MODE == "mock",
        "requires_api_key": False,
        "base_url": DEEPSEEK_DEVICE_BASE_URL,
        "model": DEEPSEEK_DEVICE_MODEL,
    },
    {
        "id": "openai_compatible",
        "name": "OpenAI 兼容（自定义）",
        "enabled": True,
        "requires_api_key": True,
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
]

# ============================================================
# 数据集名称（/api/<dataset> 支持的列表）
# ============================================================
DATASETS = [
    "score_distribution",
    "director_stats",
    "country_distribution",
    "genre_distribution",
    "year_trend",
    "rating_vs_comments",
    "duration_distribution",
    "language_distribution",
    "wordcloud",
    "movies_top100",
    "movies_full",
    "summary_stats",
]

# ============================================================
# 业务默认值
# ============================================================
# 家庭模式默认排除的类型（逗号分隔）
DEFAULT_EXCLUDED_GENRES = "恐怖,情色,惊悚"

# 电影列表分页
DEFAULT_PER_PAGE = 50
MAX_PER_PAGE = 200

# 随机推荐批量上限
MAX_RANDOM_BATCH = 20

# 模块级 CSV 缓存 TTL（秒）
MOVIES_CACHE_TTL = 60

# TVBox 缓存 TTL（秒）
TVBOX_DETAIL_CACHE_TTL = 3600
TVBOX_SEARCH_CACHE_TTL = 300  # 搜索结果缓存 5 分钟
TVBOX_RESOLVE_CACHE_TTL = 3600  # 解析结果缓存 1 小时

# 电影业务缓存 TTL（秒）
DASHBOARD_CACHE_TTL = 300  # 数据大屏聚合缓存 5 分钟
MOVIE_INSIGHTS_CACHE_TTL = 600  # 影片洞察缓存 10 分钟

# HTTP 缓存头 TTL（秒）
STATIC_CACHE_MAX_AGE = 31536000  # 静态资源 1 年（因为文件名不含 hash，实际依赖前端与缓存刷新）
API_CACHE_MAX_AGE = 300  # 准静态 API 5 分钟
POSTER_CACHE_MAX_AGE = 2592000  # 海报 30 天

# ============================================================
# 图片代理配置
# ============================================================
# 信任的图片域名白名单（不需要 DNS 解析，最快路径）
IMAGE_DOMAIN_WHITELIST = {".doubanio.com", "img9.doubanio.com", "image.tmdb.org"}
IMAGE_REFERER = "https://movie.douban.com/"
IMAGE_TIMEOUT = 15
IMAGE_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

# ============================================================
# TVBox 配置
# ============================================================
# 默认 TVBox 源（经验证精简可用）
DEFAULT_TVBOX_SOURCE = "https://dxawi.github.io/0/0.json"

# 社区源列表（/api/tvbox/community-sources 默认返回）
TVBOX_COMMUNITY_SOURCES = [
    {"name": "老刘备", "url": "https://raw.liucn.cc/box/m.json"},
    {"name": "CVKKJ", "url": "https://tv.cvkkj.top/1.json"},
    {
        "name": "1771245847 聚合",
        "url": "https://cdn.jsdelivr.net/gh/1771245847/TvBox@master/tvbox.json",
    },
    {"name": "dxawi 0.json", "url": "https://dxawi.github.io/0/0.json"},
    {
        "name": "高天流水 js.json",
        "url": "https://gcore.jsdelivr.net/gh/gaotianliuyun/gao@master/js.json",
    },
    {"name": "俊于 top98", "url": "http://home.jundie.top:81/top98.json"},
]

# ============================================================
# Flask 运行配置
# ============================================================
FLASK_DEBUG = os.environ.get("FLASK_DEBUG", "true").lower() in {"1", "true", "yes"}
FLASK_PORT = int(os.environ.get("FLASK_PORT", "5000"))
