# 多源爬虫与数据去重管理方案

> 状态：设计完成，核心模块待实现
> 时间：2026-07-01

---

## 1. 当前数据组织现状

### 1.1 现有文件

```
data/raw/movie/
├── discovered_ids.json        # 豆瓣发现端点抓到的 ID 列表（1,057 条）
├── movies_candidates.csv      # 候选最小集（片名/评分/详情URL）
├── movies_enriched.csv        # 主数据仓库（260 部，18 列标准字段）
├── movies_top250.csv          # 豆瓣 Top250 列表页原始数据
├── movies_top250_full.csv     # Top250 详情页补全数据
└── movies_detail.csv          # 早期详情页数据（50 部）

web/data/                      # 前端消费数据（由 analyze.py 生成）
├── movies_complete.csv
├── movies_full.csv
├── movies_top100.csv
├── movies_deep_complete.csv
└── summary_stats.csv 等统计文件
```

### 1.2 当前去重能力

- **详情URL 去重**：基于 `详情URL`（豆瓣 subject id），目前 260 部无重复。
- **片名+年份去重**：目前无重复。
- **无来源字段**：`movies_enriched.csv` 没有记录数据来自哪个源、哪次爬取。
- **无状态文件**：`enrichment_state.json` 当前不存在，增量运行依赖 CSV 内容判断。

### 1.3 数据质量快照

| 指标 | 数值 |
|---|---|
| 总影片 | 260 |
| 核心完整（片名/评分/导演/类型/年份） | 260 |
| 深度完整（+语言/片长/上映日期/简介/封面） | 50 |
| 详情URL 重复 | 0 |
| 片名+年份重复 | 0 |

---

## 2. 多源场景下的问题

当后续接入 TMDB、IMDb、OMDb、多账号豆瓣等来源时，会遇到：

1. **同一部电影多个来源**：如《肖申克的救赎》同时有豆瓣、TMDB、IMDb 记录。
2. **字段冲突**：不同源评分、片长、简介可能不一致。
3. **ID 体系不同**：豆瓣用 subject id，TMDB 用 tmdb_id，IMDb 用 tt 编号。
4. **来源优先级**：豆瓣负责中文短评/评分，TMDB 负责海报/英文元数据。
5. **增量更新**：新增源时不能重新全量覆盖，需要只补充缺失字段。
6. **来源追溯**：用户质疑数据时，需要知道来自哪个源、何时更新。

---

## 3. 推荐方案

### 3.1 核心原则

- **最小改动**：不破坏现有 18 列 `MOVIE_COLUMNS`，向后兼容。
- **单一事实源**：`movies_enriched.csv` 仍是消费端唯一入口。
- **来源可追溯**：新增来源字段，但用额外 JSON/CSV 存储详细来源信息，避免主 CSV 膨胀。
- **去重键稳定**：用 "片名 + 年份 + 首位导演" 作为主键，辅以详情URL 兜底。

### 3.2 数据架构调整

#### A. 主 CSV 增加轻量来源字段

在 `MOVIE_COLUMNS` 末尾追加两列（仍保持向后兼容，analyze.py 忽略未知列）：

```python
MOVIE_COLUMNS = [
    # ... 原有 18 列 ...
    "详情URL",
    "来源",          # 逗号分隔，如 "douban,tmdb"
    "来源IDs",       # JSON 字符串，如 {"douban":"1292052","tmdb":278}
]
```

> 如果担心破坏现有模板/排序，也可以把来源信息放到独立文件，主 CSV 保持不变。

#### B. 新增 `data/raw/movie/movie_sources.json`

记录每部电影的详细来源与抓取历史：

```json
{
  "subjects": {
    "1292052": {
      "canonical_key": "肖申克的救赎|1994|弗兰克·德拉邦特",
      "sources": {
        "douban": {
          "subject_id": "1292052",
          "url": "https://movie.douban.com/subject/1292052/",
          "fetched_at": "2026-07-01T20:00:00Z",
          "fields": ["片名", "评分", "导演", "类型", "简介"]
        },
        "tmdb": {
          "id": 278,
          "url": "https://www.themoviedb.org/movie/278",
          "fetched_at": "2026-07-02T10:00:00Z",
          "fields": ["封面URL", "语言", "片长", "上映日期"]
        }
      }
    }
  }
}
```

#### C. 新增 `data/raw/movie/source_registry.json`

统一管理来源定义与优先级：

```json
{
  "sources": {
    "douban": {
      "priority": 1,
      "trusted_fields": ["片名", "评分", "评分人数", "导演", "主演", "类型", "制片国家", "简介", "短评"],
      "enabled": true
    },
    "tmdb": {
      "priority": 2,
      "trusted_fields": ["原名", "又名", "语言", "片长", "上映日期", "封面URL", "简介"],
      "enabled": false
    },
    "omdb": {
      "priority": 3,
      "trusted_fields": ["语言", "片长", "上映日期"],
      "enabled": false
    }
  },
  "merge_policy": "priority_then_non_empty"
}
```

### 3.3 去重与合并流程

```
新源数据 -> 生成 canonical_key -> 查重 ->
  ├─ 已存在：按字段优先级合并，记录来源
  └─ 新影片：新增行，记录来源
```

#### canonical_key 生成

```python
def canonical_key(title: str, year: str, director: str) -> str:
    """稳定主键：片名|年份|首位导演。"""
    first_director = director.split('/')[0].strip() if director else ''
    year_clean = re.search(r'\d{4}', str(year)).group(0) if year else ''
    return f"{title.strip()}|{year_clean}|{first_director}"
```

#### 查重策略（按优先级）

1. **强匹配**：`canonical_key` 相同 → 视为同一部。
2. **次强匹配**：`详情URL` 相同 → 视为同一部。
3. **弱匹配**：片名相同 + 年份相同 → 疑似同一部，人工/算法确认。
4. **非常弱匹配**：片名相同 + 导演相同 → 疑似重制版/翻拍，需区分。

> 当前 260 部数据中，"控方证人"和"十二怒汉"各有两个版本（1957/1982、1957/1997），正好说明不能仅用片名去重，必须用 `片名+年份+导演`。

### 3.4 增量运行与跳过逻辑

#### 新增 `MovieStore` 类

建议新增 `web/services/movie_store.py` 或 `pipelines/movie/core/store.py`：

```python
class MovieStore:
    def __init__(self, csv_path, state_path):
        self.rows = load_csv(csv_path)
        self.state = load_json(state_path)
        self.index = build_index(self.rows)

    def exists(self, subject_id=None, canonical_key=None) -> bool:
        return subject_id in self.index['by_subject_id'] or \
               canonical_key in self.index['by_key']

    def merge(self, new_row: dict, source: str):
        key = canonical_key(...)
        existing = self.index['by_key'].get(key)
        if existing:
            merged = merge_by_priority(existing, new_row, source)
            # 记录来源
        else:
            self.rows.append(new_row)

    def save(self):
        write_csv(self.rows)
        write_json(self.state)
```

#### 跳过规则

- 若 `详情URL` 的 subject_id 已在库中，跳过（除非 `--force`）。
- 若 `canonical_key` 已在库中，按字段优先级合并，不新增行。
- 新源运行时，只抓取库中缺失 `canonical_key` 的影片。

### 3.5 现有代码需要修改的地方

| 文件 | 修改内容 |
|---|---|
| `pipelines/movie/crawler/schema.py` | 可选：追加 `来源`、`来源IDs` 列 |
| `pipelines/movie/crawler/enrich_from_api.py` | 加载 MovieStore，按 subject_id 去重 |
| `pipelines/movie/crawler/deep_enrich.py` | 读取 MovieStore，只处理缺失字段 |
| `tmp/batch_webbridge_extract.py` | 接入 MovieStore，避免重复写入 |
| `pipelines/movie/analyzer/analyze.py` | 兼容新增列，去重逻辑保持不变 |
| `web/services/enrichment.py` | `enrich_single_movie` 使用 MovieStore 索引 |
| 新增 `pipelines/movie/core/store.py` | 统一去重、合并、来源记录 |

---

## 4. 立即可以做的最小改动

为了让当前 WebBridge 批量采集脚本不再重复入库，并实现多源基础能力，建议：

1. **把 `tmp/batch_webbridge_extract.py` 中的合并逻辑提取为可复用模块**。
2. **引入 `canonical_key` 去重**，不依赖单一的 `详情URL`。
3. **增加来源标记**，至少记录 `"webbridge"` 或 `"douban-web"`。
4. **保存 `movie_sources.json`**，记录每部影片的抓取来源与时间。

---

## 5. 结论

**现有数据组织形式基本可管理，但不够完善。**

- ✅ 已有标准 18 列，analyze.py 可消费。
- ✅ 详情URL 可作为豆瓣源的去重键。
- ❌ 缺少来源字段与来源追溯。
- ❌ 缺少跨源统一 ID 与合并策略。
- ❌ 去重只依赖详情URL，多源场景下会失效。

**建议下一步**：实现 `MovieStore` 模块，将去重键从单一 `详情URL` 升级为 `canonical_key（片名+年份+导演）+ source IDs`，并记录来源。这样后续接入 TMDB/OMDb 时只需实现对应 crawler，统一走 `store.merge()` 即可。
