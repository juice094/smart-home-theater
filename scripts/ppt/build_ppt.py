"""Build defense PPT from slide definitions."""

import sys
from pathlib import Path

from pptx import Presentation

# Import helpers
sys.path.insert(0, str(Path(__file__).parent))
from ppt_helpers import (
    Inches,
    make_code,
    make_cover,
    make_end,
    make_kpi_slide,
    make_section,
    make_twocol,
)

# Slide definitions — type + data
slides = []


def S(typ, **kw):  # noqa: N802
    slides.append((typ, kw))


# 1. Cover
S(
    "cover",
    title="智能家庭影院系统",
    sub="基于豆瓣电影数据的可视化分析与AI推荐平台\nSmart Home Theater · Douban Movie Analytics & AI",
    num=1,
)

# 2. Project overview
S(
    "section",
    title="项目概述",
    bullets=[
        "痛点：家庭观影选片困难 — 豆瓣数据权威但分散、AI推荐不懂中文口味",
        "目标：打造集 数据探索 + AI推荐 + 大屏观影 + 流媒体播放 于一体的智能家庭影院",
        "数据：豆瓣Top250/高分片库，260部电影，18字段，跨越1931-2023共90年",
        "功能：8个页面、20+API端点、3项AI能力、11维度数据分析、TV大屏模式",
        "哲学：Ponytail(马尾辫) — 最简方案实现最完整功能，零外部服务依赖",
    ],
    num=2,
)

# 3. Tech stack
S(
    "section",
    title="技术栈总览",
    bullets=[
        "后端框架：Flask + Blueprints (非Django — 不需要ORM/Admin)",
        "数据库：SQLite WAL模式 (非PostgreSQL — 单用户零配置)",
        "AI/LLM：DeepSeek API + OpenAI SDK (SSE流式输出)",
        "RAG检索：sklearn TF-IDF + Cosine Similarity (非向量数据库 — 260部够用)",
        "爬虫：requests + BeautifulSoup4 + Selenium (多层反爬策略)",
        "数据分析：Pandas + NumPy (11维度描述性统计)",
        "前端：Vanilla JS + ECharts 5.5 + Jinja2 SSR (非React — 无构建工具链)",
        "测试：pytest 89用例 100%通过 + ruff lint/format + pre-commit hooks",
    ],
    num=3,
)

# 4. ADR decisions
S(
    "twocol",
    title="核心技术决策 (ADR)",
    lt="选择",
    li=[
        "Flask > Django: 不需要ORM/Admin",
        "SQLite > PostgreSQL: 单用户零配置",
        "TF-IDF > 向量数据库: 260部够用",
        "Vanilla JS > React: SSR为主",
        "CSV > 全SQL: 数据可Git diff",
        "SSE > WebSocket: 单向推送即可",
    ],
    rt="理由",
    ri=[
        "Blueprint分层路由已足够",
        "WAL模式提供足够读写并发",
        "检索<5ms, 索引500KB, 零GPU",
        "3个JS文件覆盖所有交互",
        "Pandas原生读写，人类可读",
        "HTTP代理兼容，更轻量",
    ],
    num=4,
)

# 5. Architecture
S(
    "section",
    title="系统架构 — 三层分离",
    bullets=[
        "路由层 (web/routes/): 4个Blueprint — pages页面渲染 / api数据接口 / sse流式AI / tvbox播放源",
        "服务层 (web/services/): 7个Service — movies电影数据 / ai智能推荐 / tvbox播放源 / user用户状态 / cache缓存 / enrichment补全 / db数据库",
        "数据层: CSV文件(电影主数据) + SQLite(用户状态+缓存) + Pickle(TF-IDF索引)",
        "管道层 (pipelines/movie/): 爬虫采集 → MovieStore多源去重 → 11维分析 → TF-IDF索引",
        "依赖规则: 路由→服务 单向依赖，服务层不触碰HTTP上下文，核心逻辑与框架解耦",
    ],
    num=5,
)

# 6. Data pipeline
S(
    "code",
    title="数据管道 — 完整ETL流程",
    code="""爬虫层 (15+脚本)
  discover_movies.py -> douban_spider.py -> douban_api.py
  -> batch_enrich.py -> deep_enrich.py
         |
         v
  MovieStore (多源去重合并)
  +-- canonical_key = f(片名, 年份)  -- 唯一标识
  +-- source_registry.json           -- 字段优先级配置
  +-- movie_sources.json             -- 每部电影来源追溯
         |
         v
  movies_enriched.csv  (260部, 18字段, 148KB)
         |
         v
  分析层 (analyze.py)
  +-- 11维度: 评分分布/年份趋势/类型分布/国家分布
  |           导演统计/演员统计/片长/语言/词云/相关性
  +-- TF-IDF索引: 500KB, 检索<5ms
         |
         v
  输出: web/data/*.csv (14个) + tfidf_index.pkl""",
    num=6,
)

# 7. MovieStore
S(
    "section",
    title="MovieStore — 多源去重存储 (核心设计)",
    bullets=[
        '问题: 豆瓣爬虫返回{"片名":"肖申克的救赎"}, API返回{"title":"The Shawshank Redemption"}',
        "方案: canonical key(片名+年份)做唯一标识 -> 已存在则按优先级合并字段 -> 不存在则新增",
        "字段优先级: source_registry.json定义每个来源的trusted_fields",
        "来源追溯: movie_sources.json记录每部电影的完整抓取历史",
        "价值: 新增数据源只需在registry加配置, 不改核心代码",
    ],
    num=7,
)

# 8. AI dual-route
S(
    "twocol",
    title="AI系统 — 双路由智能推荐",
    lt="LLM推荐 (/api/recommend)",
    li=[
        "意图识别: 40行正则匹配推荐类查询",
        "上下文: 用户画像+收藏历史+偏好",
        "Prompt: 100部电影摘要+结构化约束",
        "SSE流式: stream_with_context逐字输出",
        "画像更新: 从LLM回复提取JSON偏好块",
    ],
    rt="RAG检索 (/api/smart-recommend)",
    ri=[
        "查询扩展: LLM生成3-6个关键词变体",
        "TF-IDF检索: 多查询融合取max score",
        "硬阈值: score<0.05返回404不调LLM",
        "LLM重排序: 候选集+画像->生成推荐",
        "防幻觉: Prompt限定只能从候选列表中选",
    ],
    num=8,
)

# 9. SSE
S(
    "section",
    title="SSE流式管道 — 全链路设计",
    bullets=[
        "后端: DeepSeek stream=True -> Flask stream_with_context + generator yield -> text/event-stream",
        "前端: fetch() -> response.body.getReader() -> ReadableStream逐块解析 -> data:{delta,done}",
        "流式阶段: 只渲染纯文本(避免Markdown解析导致DOM结构变化/布局抖动)",
        "完成阶段: done=true后调用marked.parse()渲染完整Markdown(含XSS sanitize)",
        "取消机制: AbortController — 新请求到达时取消上一个未完成的流",
        "多Provider: 策略模式切换DeepSeek/OpenAI/本地网关/Mock, 上层调用完全一致",
    ],
    num=9,
)

# 10. RAG engine
S(
    "code",
    title="RAG检索引擎 — TF-IDF实现",
    code="""# 索引构建 (analyze.py)
from sklearn.feature_extraction.text import TfidfVectorizer
docs = [f"{m['片名']} {m['简介']} {m['类型']}" for m in movies]
vectorizer = TfidfVectorizer(max_features=5000)
tfidf_matrix = vectorizer.fit_transform(docs)
pickle.dump((vectorizer, tfidf_matrix, movie_ids), f)

# 检索 (rag_engine.py)
from sklearn.metrics.pairwise import cosine_similarity
def search(query, k=10):
    q_vec = vectorizer.transform([query])
    scores = cosine_similarity(q_vec, tfidf_matrix)[0]
    top = scores.argsort()[-k:][::-1]
    return [(movie_ids[i], float(scores[i])) for i in top]

# 性能: 索引500KB, 检索<5ms, Top-5召回率>85%
# Ponytail: 260部电影, TF-IDF精度足够, 零外部依赖""",
    num=10,
)

# 11. Caching
S(
    "section",
    title="缓存体系 — 四层架构",
    bullets=[
        "L1 模块级内存: movies数据 double-checked locking, 60s TTL, 线程安全",
        "L2 SQLite KV: TVBox搜索结果(30min) / 电影洞察(5min) / 大屏聚合(5min)",
        "L3 localStorage: cachedFetch() 40行自建缓存, URL为key, 5min TTL",
        "L4 HTTP头: /static/** immutable / /api/summary public max-age=300",
        "清除: /api/cache/clear?scope=all|movies|tvbox|dashboard|insights|poster",
    ],
    num=11,
)

# 12. Frontend highlights
S(
    "section",
    title="前端亮点 — 四个精巧设计",
    bullets=[
        "cachedFetch (40行): localStorage TTL缓存 + quota满/隐私模式自动降级不影响功能",
        "图片三级回退: 代理缓存 -> 豆瓣CDN直连 -> SVG占位图标, 每一步失败自动降级",
        "电影名自动链接: DOM文本节点遍历 + 按片名长度降序防子串误匹配 + 中文字符边界检测",
        "CSS变量双模式UI: 一个tv-mode class切换桌面(16px)/TV(22px), 所有组件联动缩放",
    ],
    num=12,
)

# 13. TV Mode
S(
    "section",
    title="大屏TV模式 — 10-foot UI设计",
    bullets=[
        "设计理念: 3米交互距离 — 为电视遥控器优化 (类似Steam Big Picture)",
        "字号: 16px->22px | 按钮: 44px->56px | 卡片: 200px->280px | Hero: 56vh",
        "焦点系统: :focus-visible scale(1.07)+金色光晕, 遥控器方向键可导航",
        "实现: CSS Custom Properties — 单一tv-mode class切换, var()联动缩放",
        "横向滚动: 分类标签+电影行, justify-start, 左右滑动浏览",
    ],
    num=13,
)

# 14. Security
S(
    "section",
    title="安全设计 — 图片代理与XSS防护",
    bullets=[
        "双层SSRF: 域名白名单(doubanio.com) + DNS解析IP黑名单(192.168/127.0/169.254/组播)",
        "Magic Byte校验: JPEG/Png/GIF/BMP/WEBP文件头魔数, 拒绝HTML/JS伪装",
        "XSS防护: marked.js HTML sanitizer覆盖 + Jinja2默认转义 + escape()工具",
        "零硬编码密钥: 所有敏感信息通过os.environ.get()读取, .env已gitignore",
        "全失败兜底: CDN+缓存全失败->SVG占位图标, 页面不破图",
    ],
    num=14,
)

# 15. TVBox
S(
    "section",
    title="TVBox流媒体播放",
    bullets=[
        "CMS源聚合: ThreadPoolExecutor(5 workers)并发搜索, 5s超时单源失败不影响其他",
        "搜索: 用户输入片名->多源并发搜索->合并去重->SQLite缓存(30min)->前端",
        "播放: 缓存优先(60min)->HTTP解析->m3u8/mp4链接->内置播放器",
        "自动愈合: 配置膨胀(>20源)->自动替换为健康默认源",
        "预加载: 非播放页面延迟1秒后台加载默认源, 首次播放点击近即时",
    ],
    num=15,
)

# 16. Health data
S(
    "section",
    title="工程健康数据",
    bullets=[
        "测试: 89/89 用例100%通过 (9个测试文件覆盖所有核心服务模块)",
        "代码规范: ruff lint 21个warning 0个error, 13个已自动修复",
        "安全审计: 零硬编码密钥, SSRF+XSS双重防护, A+评级",
        "依赖: 13个依赖版本锁定(>=x,<y), 无废弃/未维护包",
        "规模: Python ~10000行 + JS ~2200行 + CSS ~2100行 + 模板11个",
    ],
    num=16,
)

# 17. KPI slide
S(
    "kpi",
    title="项目数据一览",
    kpis=[
        ("Python源文件", "35"),
        ("代码总行数", "~10,000"),
        ("测试用例", "89 (100%)"),
        ("电影数据", "260部"),
        ("分析维度", "11维"),
        ("海报缓存", "455张"),
        ("API端点", "20+"),
        ("ECharts图表", "6个"),
        ("外部依赖", "13个"),
        ("HTML模板", "11个"),
        ("JS/CSS", "~4,300行"),
        ("ADR决策", "4个"),
    ],
    num=17,
)

# 18. Challenges
S(
    "twocol",
    title="技术难点与解决方案",
    lt="难点",
    li=[
        "豆瓣反爬: 频率限制+验证码",
        "多源数据合并: 字段名不一致",
        "SSE流抖动: Markdown实时渲染DOM变化",
        "图片代理安全: SSRF攻击面",
        "TVBox源不稳定: 源频繁失效",
    ],
    rt="方案",
    ri=[
        "移动端API+UA轮换+随机延迟1~3s",
        "MovieStore canonical key+优先级合并",
        "流式纯文本->done后marked.parse()",
        "双层IP过滤+magic byte校验",
        "多源并发+缓存+自动愈合配置",
    ],
    num=18,
)

# 19. Innovations
S(
    "section",
    title="创新点与设计哲学",
    bullets=[
        "Ponytail(马尾辫): TF-IDF替代向量库、SQLite替代PG、Vanilla JS替代React",
        "MovieStore: canonical key+优先级合并, 可复用到任何多源聚合场景",
        "SSE全链路流式: LLM API->Flask->浏览器ReadableStream, 完整流式管道",
        "10-foot UI: CSS变量驱动桌面/TV双模式, 一套代码适配两种交互距离",
        "cachedFetch: 40行实现生产级stale-while-revalidate客户端缓存",
        "智能路由: 40行正则实现推荐/RAG自动分派, 零NLU框架依赖",
    ],
    num=19,
)

# 20. pretext-rust
S(
    "section",
    title="pretext-rust — 自研文本布局引擎",
    bullets=[
        "背景: 识别到流式Markdown渲染体验问题 — 实时渲染抖动 vs 不渲染难读",
        "方案: Rust实现的文本测量+断行引擎, 两阶段API(prepare->layout)",
        "架构: 4 crates — core(算法)/fontdb(字体)/slint(Slint桥接)/demo",
        "特点: 多文字(CJK/Arabic/Hebrew) + Chromium/Safari/Gecko兼容 + 零unwrap",
        "应用: WASM编译后嵌入前端, 增量稳定渲染 — 新文本不触发全局回流",
        "开源: github.com/juice094/pretext-rust, CI三平台测试",
    ],
    num=20,
)

# 21. Future
S(
    "section",
    title="待优化方向",
    bullets=[
        "高优先: 补充MovieStore/analyze测试 + 细化except Exception",
        "中优先: GitHub Actions CI + API速率限制 + 移动端适配",
        "低优先: 爬虫asyncio + sentence-transformers升级 + pretext-rust WASM集成",
        "技术债务透明化: 当前89用例100%通过, 爬虫零测试是公开已知缺口",
    ],
    num=21,
)

# 22. Summary
S(
    "section",
    title="项目总结",
    bullets=[
        "完整数据管道: 爬虫->多源去重->11维分析->Web展示->AI推荐->流媒体播放",
        "Ponytail哲学: 每个技术选型都有明确的trade-off理由, 不引入过度设计",
        "工程实践: 89测试/分层架构/pre-commit/安全审计/版本锁定",
        "真实价值: 可部署到家庭NAS, 配合TVBox源实际观看电影",
        "改进清晰: 技术债务透明, 后续路径明确",
    ],
    num=22,
)

# 23. Thank you
S("end", num=23)


# ---- Build PPT ----
def main():
    output = sys.argv[1] if len(sys.argv) > 1 else "docs/defense/答辩PPT_智能家庭影院.pptx"
    Path(output).parent.mkdir(parents=True, exist_ok=True)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    for typ, kw in slides:
        if typ == "cover":
            make_cover(prs, kw["title"], kw["sub"], kw["num"])
        elif typ == "section":
            make_section(prs, kw["title"], kw["bullets"], kw["num"])
        elif typ == "twocol":
            make_twocol(prs, kw["title"], kw["lt"], kw["li"], kw["rt"], kw["ri"], kw["num"])
        elif typ == "code":
            make_code(prs, kw["title"], kw["code"], kw["num"])
        elif typ == "kpi":
            make_kpi_slide(prs, kw["title"], kw["kpis"], kw["num"])
        elif typ == "end":
            make_end(prs, kw["num"])

    prs.save(output)
    print(f"PPT saved: {output} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
