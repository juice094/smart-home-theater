# 智能家庭影院 · 全量功能测试清单

> 本清单用于在全新环境或打包部署后，逐页、逐接口验证项目功能是否正常。
> 测试前请确保：依赖已安装、分析流程已运行、服务已启动（`python run.py`）。

---

## 1. 启动与基础检查

| 编号 | 检查项 | 操作 | 预期结果 |
| --- | --- | --- | --- |
| 1.1 | 端口占用检查 | 运行 `python run.py` | 若端口被占用，提示并自动尝试 `5001`；否则启动于 `5000` |
| 1.2 | 首页访问 | 浏览器打开 `http://127.0.0.1:5000/` | 页面正常渲染，显示统计摘要、推荐卡片、图表 |
| 1.3 | 静态资源 | 查看页面源码中的 CSS/JS 引用 | 资源 `200`，响应头含长期 `Cache-Control` |
| 1.4 | 错误页面 | 访问不存在的路由如 `/not-exist` | 返回 404，不暴露堆栈（DEBUG 模式除外） |

---

## 2. 页面渲染

| 编号 | 页面 | 路径 | 检查点 |
| --- | --- | --- | --- |
| 2.1 | 首页 | `/` | 统计数字加载、图表渲染、推荐卡片可点击 |
| 2.2 | 电影浏览器 | `/browse` | 列表加载、分页正常、筛选器可展开 |
| 2.3 | 影片详情 | `/movie?id=1` | 海报、简介、评分、演员、数据洞察展示 |
| 2.4 | 播放页 | `/play` | TVBox 源列表或直链输入框可渲染 |
| 2.5 | 大屏模式 | `/tv` | 大屏布局正常、数据卡片完整 |
| 2.6 | 收藏夹 | `/watchlist` | 空状态或已收藏列表展示 |
| 2.7 | AI 简报 | `/ai-briefing` | 页面加载、可点击生成简报 |
| 2.8 | AI 助手 | `/ai-assistant` | 对话框可输入、流式响应正常 |
| 2.9 | 数据大屏 | `/dashboard` | 图表加载、筛选器可交互 |
| 2.10 | 对比页 | `/compare` | 可选择两部电影进行对比 |

---

## 3. 数据集与搜索 API

| 编号 | 接口 | 示例请求 | 预期结果 |
| --- | --- | --- | --- |
| 3.1 | 统计摘要 | `GET /api/summary` | 返回 `total_movies`、`avg_rating` 等字段 |
| 3.2 | 电影列表 | `GET /api/movies?page=1&per_page=12` | 返回分页列表与总数 |
| 3.3 | 电影详情 | `GET /api/movies/1` | 返回指定电影详情 |
| 3.4 | 影片洞察 | `GET /api/movies/1/insights` | 返回 `summary`、`keywords`、`similar` 等 |
| 3.5 | 随机推荐 | `GET /api/movies/random` | 返回一部电影 |
| 3.6 | 批量随机 | `GET /api/movies/random/batch?n=5` | 返回 5 部不重复电影 |
| 3.7 | 全文搜索 | `GET /api/search?q=诺兰` | 返回 `{"results": [...]}` |
| 3.8 | 数据集 | `GET /api/score_distribution` | 返回对应数据集 JSON |
| 3.9 | 片名对照 | `GET /api/movies/titles` | 返回 `{id: title}` 映射 |
| 3.10 | 大屏数据 | `GET /api/dashboard-data` | 返回聚合指标 |

---

## 4. 用户状态 API

| 编号 | 接口 | 示例请求 | 预期结果 |
| --- | --- | --- | --- |
| 4.1 | 添加收藏 | `POST /api/watchlist` body `{"id":"1","title":"..."}` | 返回 `{"added":true}` |
| 4.2 | 获取收藏 | `GET /api/watchlist` | 返回已收藏列表 |
| 4.3 | 删除收藏 | `DELETE /api/watchlist/1` | 返回 `{"deleted":true}` |
| 4.4 | 更新偏好 | `PUT /api/preferences` body `{"family_mode":true}` | 返回 `{"updated":true}` |
| 4.5 | 获取偏好 | `GET /api/preferences` | 返回保存的偏好 |
| 4.6 | 更新画像 | `PUT /api/user-profile` body `{"favorite_genres":"科幻"}` | 返回 `{"updated":true}` |
| 4.7 | 获取画像 | `GET /api/user-profile` | 返回保存的画像 |
| 4.8 | 保存聊天记录 | `POST /api/ai/chat-history` body `{"messages":[{"role":"user","content":"hi"}]}` | 返回 `{"saved":true}` |
| 4.9 | 获取聊天记录 | `GET /api/ai/chat-history` | 返回消息数组 |

---

## 5. TVBox 功能

| 编号 | 接口 | 示例请求 | 预期结果 |
| --- | --- | --- | --- |
| 5.1 | 社区源列表 | `GET /api/tvbox/community-sources` | 返回社区源列表 |
| 5.2 | 加载配置（URL） | `POST /api/tvbox/config` body `{"url":"..."}` | 若 URL 有效则加载成功 |
| 5.3 | 加载配置（raw） | `POST /api/tvbox/config` body `{"raw":"{...}"}` | 解析并加载 |
| 5.4 | 列出源 | `GET /api/tvbox/sources` | 返回已加载源数组 |
| 5.5 | 搜索影片 | `GET /api/tvbox/search?wd=流浪地球` | 返回搜索结果或空数组 |
| 5.6 | 影片详情 | `GET /api/tvbox/detail?id=xxx` | 返回详情与剧集列表 |
| 5.7 | 解析播放 | `GET /api/tvbox/resolve?source=...&id=...` | 返回播放直链或错误信息 |

---

## 6. AI 流式接口

测试前建议将 `AI_MODE=mock` 或 `AI_PROVIDER=mock`，避免消耗真实 API。

| 编号 | 接口 | 示例请求 | 预期结果 |
| --- | --- | --- | --- |
| 6.1 | 服务商列表 | `GET /api/ai/providers` | 返回 provider 列表（不含 API Key） |
| 6.2 | 模型列表 | `GET /api/ai/models?provider=mock` | 返回模型列表 |
| 6.3 | AI 推荐 | `POST /api/recommend` body `{"profile":{}}` | SSE 流式输出文本 |
| 6.4 | 智能找片 | `POST /api/smart-recommend` body `{"query":"科幻 高评分"}` | SSE 流式输出推荐 |
| 6.5 | 影评简报 | `POST /api/ai-briefing` body `{"movie_id":1}` | SSE 流式输出影评 |
| 6.6 | 大屏解读 | `POST /api/dashboard-insight` body `{"filters":{}}` | SSE 流式输出分析 |
| 6.7 | 单部洞察 | `POST /api/movie-insight` body `{"movie_id":1}` | SSE 流式输出洞察 |

---

## 7. 图片代理与缓存

| 编号 | 接口 | 示例请求 | 预期结果 |
| --- | --- | --- | --- |
| 7.1 | 代理合法图片 | `GET /api/proxy-image?url=https://img.doubanio.com/...` | 返回图片二进制或本地缓存 |
| 7.2 | 拦截非法 URL | `GET /api/proxy-image?url=http://127.0.0.1/private` | 返回 400/403 |
| 7.3 | 清除缓存 | `POST /api/cache/clear` body `{"scope":"all"}` | 返回 `{"cleared":true}` |

---

## 8. 管理接口（可选）

若已设置 `ADMIN_TOKEN`，请在请求头携带 `X-Admin-Token: <token>`。

| 编号 | 接口 | 示例请求 | 预期结果 |
| --- | --- | --- | --- |
| 8.1 | 刷新状态 | `GET /api/admin/refresh/status` | 返回任务状态与日志 |
| 8.2 | 触发分析 | `POST /api/admin/analyze` | 后台执行 analyze.py |
| 8.3 | 触发刷新 | `POST /api/admin/refresh` body `{"mode":"analyze"}` | 返回任务已启动 |
| 8.4 | 单部补全 | `POST /api/admin/enrich-movie` body `{"id":1}` | 返回补全结果 |
| 8.5 | TMDB 搜索预览 | `POST /api/admin/search-preview` body `{"query":"Inception"}` | 返回搜索结果，不入库 |
| 8.6 | TMDB 搜索并添加 | `POST /api/admin/search-and-add` body `{"query":"Inception"}` | 添加电影到本地片库 |

---

## 9. 自动化回归

在新环境中执行以下命令，全部通过视为基础功能正常：

```bash
python -m ruff check .
python -m pytest
python pipelines/movie/analyzer/analyze.py
python run.py
```

然后按本清单 2-8 节进行浏览器/接口冒烟测试。

---

## 10. 问题记录模板

若发现异常，请按以下格式记录：

```markdown
- 编号：X.X
- 环境：OS / Python / 浏览器
- 现象：...
- 复现步骤：...
- 期望结果：...
- 实际结果：...
- 日志/截图：...
```
