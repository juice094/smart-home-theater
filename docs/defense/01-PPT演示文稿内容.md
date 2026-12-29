# 智能家庭影院 · Smart Home Theater — 答辩PPT内容

> 建议页数：20-25 页 | 演示时长：10-15 分钟

---

## 第1页：封面

**标题**：智能家庭影院 — 豆瓣电影数据可视化与AI推荐系统

**副标题**：Smart Home Theater · Douban Movie Analytics & AI Recommendation

**信息**：姓名 / 日期 / Python Flask 全栈项目

---

## 第2页：项目背景与动机

- **问题**：家庭观影场景下，选片决策困难 → "今晚看什么？" 是每周的难题
- **数据源**：豆瓣电影 Top250 是中文世界最权威的电影评分数据库
- **痛点分析**：
  - 豆瓣网站数据分散，无法集中浏览对比
  - 传统推荐"只看评分"，忽略个人口味
  - 家庭观影需要内容过滤（儿童/老人同看）
  - 缺少"一站式"找片→选片→看片的体验
- **目标**：打造集**数据探索 + AI推荐 + 大屏观影 + 流媒体播放**于一体的智能家庭影院

---

## 第3页：系统总览

```
┌─────────────────────────────────────────────────────┐
│                    智能家庭影院                        │
│                                                       │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐           │
│  │ 数据大屏  │  │ 电影浏览  │  │ AI 助手   │           │
│  │ Dashboard │  │ Browse   │  │ ChatBot   │           │
│  └──────────┘  └──────────┘  └──────────┘           │
│                                                       │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐           │
│  │ 大屏TV模式│  │ 视频播放  │  │ 数据对比  │           │
│  │ TV Mode  │  │ Play     │  │ Compare   │           │
│  └──────────┘  └──────────┘  └──────────┘           │
│                                                       │
│  底层：豆瓣爬虫 → 数据清洗 → 分析 → TF-IDF RAG       │
└─────────────────────────────────────────────────────┘
```

**一句话**：7大功能模块覆盖"找、选、看"全流程

---

## 第4页：技术栈

| 层级 | 技术 | 用途 |
|------|------|------|
| **后端框架** | Flask + Blueprints | 模块化路由，7个Blueprint |
| **数据库** | SQLite (WAL模式) | 用户状态、缓存、收藏 |
| **AI/LLM** | DeepSeek API + OpenAI SDK | 智能推荐、AI简报、电影解读 |
| **RAG检索** | TF-IDF + Cosine Similarity | 语义搜索，无外部依赖 |
| **爬虫** | requests + BeautifulSoup + Selenium | 豆瓣电影数据采集 |
| **数据分析** | Pandas + NumPy | 11维度分析 |
| **前端** | Vanilla JS + ECharts + Jinja2 | 数据可视化、SSE流式渲染 |
| **测试** | pytest (89个用例) | 单元测试 + 集成测试 |
| **代码质量** | ruff (lint + format) + pre-commit | 自动化检查 |

**核心理念**：Ponytail（马尾辫）哲学 — 最小可用方案，不引入重型框架

---

## 第5页：系统架构

```
run.py（入口）
    │
    ▼
web/app.py（应用工厂：Flask + Blueprints）
    │
    ├── web/routes/pages.py    → 页面路由（6个页面）
    ├── web/routes/api.py      → REST API（15+端点）
    ├── web/routes/sse.py      → SSE流式接口（6个AI端点）
    ├── web/routes/tvbox.py    → TVBox播放源路由
    │
    ├── web/services/          → 业务逻辑层
    │   ├── movies.py          → 电影数据 CRUD + 过滤/排序/分页
    │   ├── ai/                → AI核心：DeepSeek客户端 + Prompt + SSE
    │   ├── tvbox.py           → CMS播放源聚合
    │   ├── user.py            → 收藏/偏好/家庭模式
    │   ├── cache.py           → SQLite KV缓存
    │   └── enrichment.py      → 数据补全引擎
    │
    ├── core/config.py         → 集中配置中心
    ├── web/rag_engine.py      → TF-IDF检索引擎
    │
    └── pipelines/movie/       → 数据管道
        ├── crawler/           → 爬虫（15+脚本）
        ├── core/movie_store.py → 多源去重存储
        └── analyzer/          → 数据分析
```

**分层清晰**：路由 → 服务 → 数据，符合 MVC 分层架构

---

## 第6页：数据管道（核心亮点）

```
爬虫层（Crawler）
  ├── discover_movies.py     发现新电影ID
  ├── douban_spider.py       HTML页面爬取
  ├── douban_api.py          API接口调用
  ├── batch_enrich.py       批量补全
  └── deep_enrich.py        深度信息抓取
        │
        ▼
  movies_enriched.csv  ←── MovieStore 多源合并去重
        │
        ▼
分析层（Analyzer）
  11维度分析：
  ├── 评分分布、年份趋势、年代分布
  ├── 类型/国家/语言统计
  ├── 导演/演员作品数与均分
  ├── 片长分布、词云
  └── 评分-评论数相关性
        │
        ▼
  web/data/*.csv + tfidf_index.pkl
        │
        ▼
前端展示层（Dashboard + Browse）
```

**设计亮点**：
- **MovieStore**：canonical key 去重，多源字段按优先级合并，来源追溯
- **增量更新**：已抓取过的电影自动跳过，避免重复请求

---

## 第7页：MovieStore — 多源去重存储（技术亮点1）

**问题**：豆瓣爬虫和豆瓣API返回的同一部电影，字段格式不一致，如何合并？

**方案**：
```
爬虫数据 ──┐
           ├──→ MovieStore.merge(new_row, source, source_id)
API数据  ──┘         │
                     ▼
            canonical_key（片名+年份）
                     │
           ┌─────────┴─────────┐
           ▼                   ▼
    movies_enriched.csv   movie_sources.json
    （合并后数据）          （来源追溯）
```

**字段合并优先级**：source_registry.json 定义优先级 → 高优先级来源覆盖低优先级

**技术价值**：解决了多数据源同步的经典问题，可用于任何多源数据聚合场景

---

## 第8页：AI智能推荐系统（技术亮点2）

**架构**：
```
用户输入
   │
   ├── 智能路由（regex意图识别）
   │     ├── "推荐一部治愈系电影" → LLM推荐
   │     └── "肖申克的救赎" → RAG检索
   │
   ├── LLM推荐路径
   │     用户画像 → Prompt构建 → DeepSeek API → SSE流式返回
   │
   └── RAG检索路径
        查询扩展 → TF-IDF检索 → LLM重排序 → 结果返回
```

**SSE流式输出**：
```
HTTP Response
Content-Type: text/event-stream

data: {"delta": "推荐", "done": false}
data: {"delta": "《触不可及》", "done": false}
...
data: {"delta": "", "done": true}
```

**关键设计**：
- **多Provider支持**：DeepSeek / OpenAI Compatible / 本地网关 / Mock模式
- **历史持久化**：云端同步 + localStorage双写，切换设备不丢记录
- **电影名自动链接**：AI回复中的电影名自动替换为可点击链接

---

## 第9页：TF-IDF RAG 检索引擎（技术亮点3）

**为什么不用向量数据库？**
→ Ponytail哲学：TF-IDF对中文电影标题/简介检索效果优秀，无需GPU/外部服务

**实现**：
```python
# 索引构建（analyze.py）
vectorizer = TfidfVectorizer(max_features=5000)
tfidf_matrix = vectorizer.fit_transform(documents)
pickle.dump((vectorizer, tfidf_matrix, movie_ids), f)

# 检索（rag_engine.py）
query_vec = vectorizer.transform([query])
scores = cosine_similarity(query_vec, tfidf_matrix)
top_k = scores.argsort()[0][-k:][::-1]
```

**效果**：
- 260部电影，检索耗时 <5ms
- 索引文件大小 ~500KB（向量数据库方案的 1/100）
- 零外部依赖，离线可用

---

## 第10页：数据大屏 Dashboard（功能亮点1）

**11个维度的数据可视化**：

| 维度 | 图表类型 | 交互 |
|------|---------|------|
| 评分分布 | 玫瑰饼图 | 悬停详情 |
| 年份趋势 | 柱状图+折线图 | 点击跳转 |
| 类型分布 | 横向柱状图 | 点击钻取 |
| 国家TOP10 | 柱状图 | 点击筛选 |
| 导演/演员 | 柱状图 | — |
| KPI指标卡 | 数字动画 | 实时更新 |

- **AI数据洞察**：SSE流式解读当前筛选条件下的数据
- **筛选联动**：年份/类型筛选 → 所有图表联动更新
- **数据导出**：JSON格式一键下载

---

## 第11页：大屏TV模式（功能亮点2）

**设计理念**：10-foot UI — 为电视遥控器优化的3米交互体验

| 特性 | 桌面模式 | TV模式 |
|------|---------|--------|
| 字号 | 16px | 22px |
| 按钮高度 | 40px | 56px |
| 卡片宽度 | 200px | 280px |
| 焦点 | 无 | scale(1.07) + 金色光晕 |
| Hero区域 | 无 | 56vh全宽海报 |
| 导航 | 顶部导航栏 | 横向分类滚动 |

**技术实现**：单一 `tv-mode` CSS class 切换，所有组件通过 CSS 变量联动缩放

---

## 第12页：AI助手面板（功能亮点3）

- **双位置模式**：右侧边栏 / 底部抽屉，用户可切换
- **多Provider切换**：DeepSeek / 自定义API / 本地Mock
- **智能路由**：自动识别推荐请求 vs 知识问答
- **电影卡片**：AI回复中提到的电影自动展示海报卡片
- **Markdown渲染**：代码块、表格、列表完整支持
- **历史同步**：云端+本地双写，状态持久化
- **流式渲染**：逐字输出，降低等待焦虑

---

## 第13页：前端架构亮点

**cachedFetch — 自建客户端缓存**（~40行）：
```javascript
// localStorage TTL缓存，5分钟内不重复请求
const data = await cachedFetch('/api/movies?page=1', 300000);
```

**分级图片加载**：
```
代理缓存 → 豆瓣CDN直连 → 占位图标
（防反爬）  （回退）     （兜底）
```

**WatchlistStore — 收藏状态管理**：
- 懒加载 + 内存缓存
- URL去重（幂等添加）
- 跨页面状态同步

**图表懒加载**：ECharts CDN三级回退 + ResizeObserver自适应

---

## 第14页：TVBox流媒体播放（功能亮点4）

**CMS源聚合**：
```
用户搜索 "肖申克的救赎"
  → TVBox 引擎搜索所有CMS源
  → 返回可用播放链接
  → 内置播放器播放
```

**特性**：
- 支持多CMS源（饭太硬、PG等）
- 自动缓存搜索结果（减少重复请求）
- 图片代理防反爬（magic byte校验）
- SSRF防护（URL安全检查）

---

## 第15页：家庭模式与用户系统

- **家庭模式**：一键过滤不适内容（默认排除：恐怖、情色、惊悚）
- **收藏夹**：URL去重，跨页面状态同步
- **用户画像**：AI自动从对话中提取偏好，存入profile
- **偏好持久化**：SQLite存储，重启不丢失

---

## 第16页：工程质量

| 维度 | 数据 |
|------|------|
| **测试用例** | 89个，100%通过 |
| **测试覆盖** | 9个核心服务模块 |
| **代码规范** | ruff检查，21个轻微warning |
| **Pre-commit** | 提交前自动 lint + test |
| **依赖管理** | 13个依赖，版本锁定 |
| **注释规范** | 中文业务注释，英文代码标识 |
| **API设计** | RESTful，JSON统一返回格式 |
| **错误处理** | try/except + 日志 + HTTP状态码 |
| **安全** | 无硬编码密钥，SSRF防护，XSS过滤 |

---

## 第17页：测试策略

```
测试金字塔
     ╱──╲
    ╱ 集成测试 ╲        23个 — Flask test client，测试完整请求链路
   ╱──────────╲
  ╱  单元测试    ╲      66个 — mock/stub，覆盖所有service + engine
 ╱──────────────╲
╱  类型安全（ruff） ╲   lint自动检查，pre-commit强制
╱──────────────────╲
```

**测试覆盖模块**：
- ✅ AI服务（10个用例）
- ✅ 电影服务（17个用例）
- ✅ TVBox服务（14个用例）
- ✅ TVBox引擎（6个用例）
- ✅ 用户服务（6个用例）
- ✅ 缓存服务（5个用例）
- ✅ 工具函数（5个用例）
- ✅ 补全服务（3个用例）
- ✅ Web集成（23个用例）

---

## 第18页：项目数据一览

| 指标 | 数值 |
|------|------|
| Python源文件 | 35个 |
| 代码总行数 | ~10,000行 |
| 前端JS行数 | ~2,200行 |
| CSS行数 | ~2,100行 |
| 模板文件 | 11个 |
| 测试文件 | 9个 |
| 电影数据 | 260部 |
| 缓存海报 | 455张 |
| 数据分析维度 | 11个 |
| API端点 | 20+ |
| 大屏图表 | 6个ECharts实例 |

---

## 第19页：技术难点与解决方案

| 难点 | 方案 |
|------|------|
| 豆瓣反爬 | User-Agent轮换 + 请求延迟 + 图片代理 + 备用CDN |
| 多源数据合并 | MovieStore canonical key + 优先级覆盖 |
| SSE流中断 | ReadableStream + AbortController |
| 图片代理安全 | magic byte校验 + SSRF检查 |
| 前端缓存一致性 | localStorage TTL + refresh参数 + 缓存清除按钮 |
| TVBox源不稳定 | 多源检索 + 自动愈合臃肿配置 |
| AI响应Markdown | marked.js sanitize + 电影名后处理链接 |

---

## 第20页：创新点总结

1. **Ponytail哲学贯穿全栈** — TF-IDF替代向量数据库、SQLite替代PostgreSQL、Vanilla JS替代React，在功能完整前提下保持极简
2. **SSE全链路流式AI** — 从LLM API到前端渲染的完整流式管道
3. **多源数据聚合架构** — MovieStore的canonical key设计可复用至任意多源场景
4. **10-foot UI适配** — CSS变量驱动的桌面/TV双模式
5. **自建客户端缓存** — 40行代码实现的生产级stale-while-revalidate

---

## 第21页：待优化方向

| 方向 | 优先级 | 说明 |
|------|--------|------|
| 爬虫测试覆盖 | 高 | pipeline模块目前零测试 |
| 异常处理细化 | 中 | 60+处 `except Exception` 可细化为具体类型 |
| CI/CD管道 | 中 | 添加GitHub Actions自动测试 |
| 移动端适配 | 低 | 响应式布局完善 |
| 向量检索升级 | 低 | 可选sentence-transformers替代TF-IDF |

---

## 第22页：项目总结

**做对了什么**：
- ✅ 完整的数据管道（爬取→清洗→分析→展示）
- ✅ 实用的AI集成（LLM + RAG双路由）
- ✅ 良好的工程实践（测试、lint、pre-commit、分层架构）
- ✅ 用户体验细节（流式输出、图片回退、缓存优化）
- ✅ 平台差异适配（桌面模式 + TV大屏模式）

**一句话总结**：
> 一个用"够用就好"哲学打造的，功能完整、代码整洁、体验流畅的智能家庭影院系统。

---

## 第23页：Q&A

*谢谢！欢迎提问。*

---

## 附：演示流程建议

1. **首页** → 展示整体数据统计（10秒）
2. **数据大屏** → 重点演示筛选联动 + AI解读（90秒）
3. **电影浏览** → 搜索/过滤/排序（30秒）
4. **AI推荐** → 输入"推荐一部治愈系电影"，展示流式响应（60秒）
5. **TV大屏模式** → 切换效果展示（30秒）
6. **视频播放** → 搜索片源→播放（30秒）
7. **收藏/偏好** → 家庭模式切换（20秒）

**总演示时长**：约4-5分钟，留10分钟讲解PPT和Q&A
