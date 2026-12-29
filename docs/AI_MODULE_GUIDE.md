# 智能家庭影院 · AI 模块功能与实现详解

> 本文档面向对项目 AI 模块感兴趣的老师/同学，系统讲解 AI 功能的设计思路、实现细节、可能遇到的阻塞及优化建议。
> 文档基于项目当前代码（v2.0.0+）编写。

---

## 目录

1. [模块概述](#1-模块概述)
2. [系统架构](#2-系统架构)
3. [运行模式：Mock vs Production](#3-运行模式mock-vs-production)
4. [核心功能详解](#4-核心功能详解)
5. [RAG 检索增强生成](#5-rag-检索增强生成)
6. [SSE 流式输出机制](#6-sse-流式输出机制)
7. [配置与多服务商支持](#7-配置与多服务商支持)
8. [常见阻塞与排查](#8-常见阻塞与排查)
9. [已做的优化](#9-已做的优化)
10. [仍可优化的方向](#10-仍可优化的方向)

---

## 1. 模块概述

项目 AI 模块为智能家庭影院提供五类智能化能力：

| 功能 | 入口 | 说明 |
| --- | --- | --- |
| 个性化推荐 | `POST /api/recommend` | 基于片库统计、用户收藏与偏好，生成 5 部推荐 |
| RAG 模糊找片 | `POST /api/smart-recommend` | 自然语言描述 → 查询扩展 → TF-IDF 检索 → LLM 重排推荐 |
| AI 影评简报 | `POST /api/ai-briefing` | 基于 Top100/Top250 数据生成影评分析简报 |
| 数据大屏解读 | `POST /api/dashboard-insight` | 基于当前筛选条件的大屏数据生成数据洞察 |
| 单部影片深度洞察 | `POST /api/movie-insight` | 针对单部电影生成观影解读与同类型推荐 |

所有 AI 接口均采用 **SSE（Server-Sent Events）流式输出**，让前端能够实时看到"打字机"效果。

---

## 2. 系统架构

AI 模块整体架构如下：

```
┌─────────────────────────────────────────────────────────────┐
│                        前端页面                               │
│  (AI 助手 / AI 简报 / 数据大屏 / 影片详情 / 首页推荐)            │
└──────────────────────────┬──────────────────────────────────┘
                           │ POST /api/xxx (SSE)
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                    web/routes/sse.py                         │
│  - 参数校验、provider 选择、用户上下文收集                      │
│  - 调用 RAG 检索（smart-recommend）                            │
│  - 返回 Response(stream_with_context(...))                   │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                  web/services/ai/__init__.py                 │
│  - 根据 AI_MODE 自动选择 mock 或 production 实现               │
│  - 统一导出 prompt 构建、query expansion、流式生成函数         │
└──────────────┬─────────────────────────────┬────────────────┘
               │                             │
               ▼                             ▼
┌─────────────────────────┐      ┌──────────────────────────────┐
│  web/services/ai/core.py │      │  web/services/ai/mock.py      │
│  真实 LLM 调用 / SSE 转换 │      │  团队调试，返回模拟流式输出    │
└─────────────┬───────────┘      └──────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────────────────────┐
│           web/services/ai/prompts.py                         │
│  - build_recommend_prompt                                    │
│  - build_smart_recommend_prompt                              │
│  - build_briefing_prompt                                     │
│  - build_dashboard_insight_prompt                            │
│  - build_movie_insight_prompt                                │
│  - extract_profile_updates                                   │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│          web/services/ai/query_expansion.py                  │
│  - LLM 查询扩展，提升 RAG 召回率                              │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│                  web/rag_engine.py                          │
│  - TF-IDF 索引加载                                           │
│  - 余弦相似度检索                                            │
│  - search_movies / search_movies_multi                      │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. 运行模式：Mock vs Production

AI 模块支持两种运行模式，通过环境变量 `AI_MODE` 控制：

### 3.1 Mock 模式（团队调试）

- 设置：`AI_MODE=mock`（默认不设置时为 production）
- 实现：`web/services/ai/mock.py`
- 特点：
  - 不调用任何真实 LLM，不消耗 API Key。
  - 返回预设的模拟文本，但以 SSE 流式方式输出，前端体验一致。
  - 适合无网络、无 API Key、保护账号时的界面联调。

### 3.2 Production 模式（真实 LLM）

- 设置：`AI_MODE=production` 或不设置
- 实现：`web/services/ai/core.py`
- 特点：
  - 通过 OpenAI 兼容客户端调用真实 LLM。
  - 支持 DeepSeek 官方、Clarity 本地网关、OpenAI 兼容自定义服务商。
  - 支持用户在前端设置面板动态覆盖 base_url / model / api_key。

---

## 4. 核心功能详解

### 4.1 个性化推荐（`/api/recommend`）

**实现流程：**

1. 路由层收集用户上下文：收藏夹前 20 部片名、用户偏好。
2. 调用 `movie_service.load_movies()` 加载片库。
3. `build_recommend_prompt()` 构造 prompt，包含：
   - 片库概况（总数、平均分、热门类型、主要国家）
   - 用户信息（收藏、家庭模式、额外偏好）
   - 片库列表（最多 100 部摘要）
   - 任务要求（推荐 5 部，每部给出理由与场景标签）
4. 调用 `stream_recommend(prompt, provider)` 流式生成。

**Prompt 关键点：**

- 明确推荐数量、输出格式、字数限制。
- 当用户收藏为空时，要求按片库整体质量与多样性推荐。
- 家庭模式会过滤指定类型。

### 4.2 RAG 模糊找片（`/api/smart-recommend`）

**实现流程：**

1. 用户输入自然语言查询（如"适合下雨天看的治愈电影"）。
2. 路由层调用 `expand_query(query, provider)`：
   - mock 模式直接返回原查询。
   - production 模式调用 LLM 将查询扩展为 3-6 个关键词。
   - 扩展结果被缓存 1 小时。
3. 使用扩展后的多个查询词调用 `rag_engine.search_movies_multi()`：
   - 对每个查询计算 TF-IDF 余弦相似度。
   - 合并去重，取每部电影的最高得分。
   - 返回 Top-30 候选。
4. 路由层检查最相关候选得分，若低于 `SMART_RECOMMEND_MIN_SCORE = 0.05`，直接返回 404 提示用户换描述。
5. 调用 `build_smart_recommend_prompt()` 构造带候选列表的 prompt。
6. LLM 从候选列表中挑选并生成推荐理由。
7. LLM 输出末尾若包含 ```json 画像更新块，则自动合并到用户画像。

**Prompt 约束：**

- 明确要求"只能从候选电影列表中挑选"。
- 禁止编造不存在的情节、演员或导演关联。
- 若无直接匹配，需明确说明并给出延伸推荐。

### 4.3 AI 影评简报（`/api/ai-briefing`）

**实现流程：**

1. 调用 `build_briefing_prompt(top_n=100)` 加载 Top100 电影数据。
2. Prompt 包含：样本数量、平均评分、国家 Top10、类型 Top10、高产量年份 Top10、电影列表。
3. 要求 LLM 从总体评价、国家/地区、类型、时间趋势、推荐策略、精选片单六个维度分析。
4. 调用 `stream_briefing()` 流式生成。

### 4.4 数据大屏 AI 解读（`/api/dashboard-insight`）

**实现流程：**

1. 路由层接收前端传入的 `year_min`、`year_max`、`genre` 筛选条件。
2. 调用 `movie_service.get_dashboard_data(...)` 获取与大屏图表口径一致的聚合数据。
3. `build_dashboard_insight_prompt()` 构造包含总览、评分分布、类型/国家/导演/演员 Top10、年份趋势、高分影片的 prompt。
4. 复用 `stream_briefing()` 进行流式生成。

### 4.5 单部影片深度洞察（`/api/movie-insight`）

**实现流程：**

1. 路由层根据 `id` 或 `title` 查找电影。
2. `build_movie_insight_prompt()`：
   - 填充目标影片的片名、评分、类型、年份、导演、演员、片长、国家、简介。
   - 从片库中按主类型筛选同类型候选，按评分排序取前 15 部。
3. Prompt 要求 LLM 输出：一句话总结、适合人群/场景、看点/亮点、同类型片库推荐 2-3 部。
4. 调用 `stream_movie_insight()` 流式生成。

---

## 5. RAG 检索增强生成

### 5.1 索引构建

在 `pipelines/movie/analyzer/indexer.py` 中：

1. 对每部电影拼接检索文本：`片名 + 原名 + 又名 + 类型 + 导演 + 主演 + 制片国家 + 语言 + 年份 + 简介 + 短评`。
2. 使用 `TfidfVectorizer` 训练模型，自定义分词器 `_tfidf_tokenizer`：
   - 中文：2-4 字滑动窗口，兼顾自然语言查询与专有名词。
   - 英文/数字：保留 2 字符以上片段。
3. 保存为 `web/data/tfidf_index.pkl`，包含：
   - `vectorizer`：TF-IDF 向量化器
   - `matrix`：文档-词项矩阵
   - `movie_ids`：电影 ID 列表

### 5.2 检索过程

`web/rag_engine.py`：

```python
def search_movies_multi(queries, top_k=30, min_score=0.0):
    # 1. 加载索引与电影数据（模块级缓存）
    # 2. 对每个查询计算 query 向量与矩阵的余弦相似度
    # 3. 合并多个查询结果，取每部电影最高得分
    # 4. 按得分降序返回 top_k
```

**设计考量：**

- 不使用 jieba 等重型分词库，保持项目轻量。
- 滑动窗口能匹配"诺兰的电影"、"千与千寻"等多种查询形式。
- 多查询扩展后分别检索，可提高召回率。

### 5.3 RAG 流程中的质量守门

- **查询扩展失败降级**：若 LLM 扩展失败，直接返回原查询。
- **相关度阈值**：低于 0.05 的 top 结果直接返回 404，避免 LLM 在无关候选上" hallucinate"。
- **候选约束 Prompt**：明确要求 LLM 不能推荐候选列表外的影片。

---

## 6. SSE 流式输出机制

### 6.1 为什么用 SSE？

AI 生成内容通常需要数秒甚至更长时间。SSE 允许服务端逐字推送给前端，提供更好的用户体验（打字机效果），同时避免长连接等待超时。

### 6.2 SSE 数据格式

每条消息格式为：

```text
data: {"content": "新 chunk", "full": "已生成的全部文本"}\n\n
```

结束时发送：

```text
data: {"done": true, "full": "完整文本"}\n\n
```

若出错：

```text
data: {"error": "错误信息"}\n\n
```

### 6.3 关键代码

`web/services/ai/core.py` 中的 `_stream_sse`：

```python
def _stream_sse(chunks) -> Iterable[str]:
    full = ""
    for chunk in chunks:
        if chunk.choices[0].delta.content:
            text = chunk.choices[0].delta.content
            full += text
            yield f"data: {json.dumps({'content': text, 'full': full}, ensure_ascii=False)}\n\n"
    yield f"data: {json.dumps({'done': True, 'full': full}, ensure_ascii=False)}\n\n"
```

路由层使用 `stream_with_context` 包装生成器并设置响应头：

```python
return Response(
    stream_with_context(ai_service.stream_recommend(prompt, provider)),
    mimetype="text/event-stream",
    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
)
```

---

## 7. 配置与多服务商支持

### 7.1 环境变量

| 变量 | 说明 | 默认值 |
| --- | --- | --- |
| `AI_MODE` | `mock` / `production` | `production` |
| `AI_PROVIDER` | 默认服务商 | `deepseek` |
| `DEEPSEEK_API_KEY` | DeepSeek API Key | 空 |
| `DEEPSEEK_BASE_URL` | DeepSeek Base URL | `https://api.deepseek.com` |
| `USE_CLARITY_GATEWAY` | 是否启用本地网关 | `false` |
| `CLARITY_GATEWAY_URL` | 本地网关地址 | `http://127.0.0.1:18790/v1` |

### 7.2 前端动态覆盖

用户可在前端设置面板选择 provider，并覆盖：

- `base_url`
- `model`
- `api_key`

路由层 `_provider_from_request()` 负责合并前端参数与服务端默认配置。

### 7.3 支持的 Provider

- **mock**：模拟模式。
- **deepseek**：DeepSeek 官方。
- **clarity_gateway**：本地 LLM 网关，api_key 仅作占位。
- **openai_compatible**：任意 OpenAI 兼容接口，需用户填写 key。

---

## 8. 常见阻塞与排查

### 8.1 TF-IDF 索引不存在

**现象**：调用 `/api/smart-recommend` 时报错：

```text
TF-IDF 索引不存在: .../tfidf_index.pkl，请先运行 pipelines/movie/analyzer/analyze.py
```

**原因**：首次运行未执行分析流程，索引文件未生成。

**解决**：

```bash
python pipelines/movie/analyzer/analyze.py
# 或
make analyze
```

### 8.2 API Key 无效或过期

**现象**：返回 401，`API Key 无效或已过期，请检查 AI 设置`。

**原因**：`.env` 中 `DEEPSEEK_API_KEY` 未填或已失效，或用户在前端填写的 key 错误。

**解决**：检查 `.env` 或前端设置面板中的 API Key。

### 8.3 AI 接口限流

**现象**：返回 429，`AI 接口限流，请稍后再试`。

**原因**：短时间内调用次数过多，触发了 LLM 服务商的速率限制。

**解决**：降低调用频率，或切换到 mock 模式进行调试。

### 8.4 网络/代理问题

**现象**：LLM 调用超时或无法连接。

**原因**：中国大陆访问某些境外 LLM 接口可能需要代理。

**解决**：在 `.env` 中配置 `HTTP_PROXY`。

### 8.5 RAG 找不到相关电影

**现象**：返回 404，`片库中未找到直接匹配的电影，请尝试输入更具体的片名、演员或导演`。

**原因**：

- 查询过于抽象，TF-IDF 无法匹配到相关影片。
- 片库中确实没有相关影片。
- 查询扩展引入了噪声词，拉低了 top 得分。

**解决**：尝试输入更具体的片名、演员、导演或类型。

### 8.6 前端收不到 SSE 流

**现象**：请求成功但前端没有逐字显示。

**原因**：

- 中间代理（如 Nginx）默认缓冲响应，导致 SSE 被缓存。
- 响应头中已设置 `X-Accel-Buffering: no`，若仍有问题，检查代理配置。

**解决**：在 Nginx 中关闭代理缓冲：

```nginx
location /api/ {
    proxy_buffering off;
    proxy_cache off;
}
```

### 8.7 Mock 模式与 Production 行为不一致

**现象**：mock 模式正常，切到 production 后报错。

**原因**：mock 不调用真实 LLM，不检查 API Key、网络、模型名称等。

**解决**：检查 `.env` 配置、API Key、base_url、model 是否有效。

---

## 9. 已做的优化

本次检查中已对 AI 模块做了以下简单但关键的优化：

### 9.1 空 base_url / 空 model 保护

- 当用户未正确配置 base_url 时，不再构造出 `/v1` 这类非法 URL，而是回退到 DeepSeek 官方地址。
- `_base_payload` 中对空 model 进行回退，避免 LLM 接口因空模型名报错。

### 9.2 消息截断更稳健

- 修复 `_truncate_messages_by_bytes` 中 "没有 user 消息时 last_user 索引错误" 的问题。
- 当消息体过大时，优先删除最旧的非 system 消息，保留 system 与最后一条 user/assistant 消息。

### 9.3 统一 SSE 输出格式

- `stream_smart_recommend` 改为复用 `_stream_sse`，确保所有流式接口的输出格式一致（包括 `ensure_ascii=False`）。

### 9.4 fallback HTTP 请求增加错误处理

- `_stream_via_requests`（当 openai 包不可用时回退使用 requests）增加 `resp.ok` 检查，失败时通过 SSE 返回友好错误。

### 9.5 SSE 路由错误处理统一

- `web/routes/sse.py` 中各 AI 路由的异常处理统一使用 `_handle_ai_error()`，返回更精确的状态码（400/401/429/500）。

---

## 10. 仍可优化的方向

以下优化可在未来迭代中考虑，当前实现已满足教学实习与基础使用需求：

### 10.1 缓存 LLM 结果

- **简报类接口**：输入固定（Top100 数据变化不频繁），可缓存结果 1-24 小时，显著降低 token 消耗。
- **实现位置**：在 `stream_briefing` 或路由层增加基于 prompt hash 的缓存。

### 10.2 使用语义向量检索替换 TF-IDF

- 当前 TF-IDF 基于词频匹配，对"心情低落时想看的电影"这类语义查询召回能力有限。
- 可引入 sentence-transformers / BGE 等向量模型，将查询与影片嵌入到同一向量空间进行检索。

### 10.3 查询扩展策略调优

- 当前完全依赖 LLM 做查询扩展，可能引入噪声。
- 可增加规则校验：扩展词需在片库词汇表中有一定覆盖，否则丢弃。

### 10.4 Prompt 版本管理

- 当前 Prompt 直接写在代码中，修改后需要重新部署。
- 可将 Prompt 抽离到配置文件或数据库，支持 A/B 测试与热更新。

### 10.5 增加 LLM 输出校验

- 对 `extract_profile_updates` 提取的 JSON 增加字段白名单校验，避免 LLM 输出异常字段污染用户画像。

### 10.6 流式错误处理增强

- 当前 SSE 流一旦开始，若中间 LLM 报错，错误事件会混入正常流中。
- 可考虑增加更清晰的错误事件类型与前端统一处理逻辑。

### 10.7 多轮对话支持

- 当前 AI 助手仅支持单轮对话，可将 `ai_chat_history` 作为上下文传入 LLM，实现多轮对话。

---

## 附录：核心文件速查

| 文件 | 说明 |
| --- | --- |
| `web/services/ai/__init__.py` | 统一入口，按 AI_MODE 分发 |
| `web/services/ai/core.py` | 真实 LLM 调用、SSE 转换、消息截断 |
| `web/services/ai/mock.py` | Mock 模式实现 |
| `web/services/ai/prompts.py` | 所有 Prompt 构建与用户画像更新 |
| `web/services/ai/query_expansion.py` | LLM 查询扩展 |
| `web/routes/sse.py` | AI SSE 路由与 provider 选择 |
| `web/rag_engine.py` | TF-IDF 检索引擎 |
| `core/config.py` | AI 相关环境变量与 provider 配置 |
