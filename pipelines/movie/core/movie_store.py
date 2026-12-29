"""
电影数据统一存储与多源去重模块
================================
为电影爬虫提供：
  - 基于 canonical_key 的去重
  - 多源字段按优先级合并
  - 来源追溯与增量跳过

核心文件：
  - data/raw/movie/movies_enriched.csv   主数据仓库
  - data/raw/movie/movie_sources.json    每部电影的来源与抓取历史
  - data/raw/movie/source_registry.json  来源配置与优先级

用法:
    from pipelines.movie.core.movie_store import MovieStore

    store = MovieStore()
    store.merge(new_row, source="douban", source_id="1292052")
    store.save()
"""

import csv
import json
import re

# 支持直接运行脚本时导入 crawler schema
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJ_ROOT = Path(__file__).parent.parent.parent.parent
if str(PROJ_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJ_ROOT))

from pipelines.movie.crawler.douban_parser import extract_subject_id  # noqa: E402
from pipelines.movie.crawler.schema import MOVIE_COLUMNS  # noqa: E402

DATA_DIR = PROJ_ROOT / "data" / "raw" / "movie"
ENRICHED_CSV = DATA_DIR / "movies_enriched.csv"
SOURCES_JSON = DATA_DIR / "movie_sources.json"
REGISTRY_JSON = DATA_DIR / "source_registry.json"

DEFAULT_REGISTRY = {
    "sources": {
        "douban": {
            "priority": 1,
            "trusted_fields": [
                "片名",
                "评分",
                "评分人数",
                "导演",
                "主演",
                "类型",
                "制片国家",
                "简介",
                "短评",
            ],
            "enabled": True,
        },
        "douban-web": {
            "priority": 1,
            "trusted_fields": [
                "片名",
                "评分",
                "导演",
                "主演",
                "类型",
                "制片国家",
                "语言",
                "片长",
                "上映日期",
                "年份",
                "原名",
                "又名",
                "简介",
                "封面URL",
            ],
            "enabled": True,
        },
        "tmdb": {
            "priority": 2,
            "trusted_fields": [
                "原名",
                "又名",
                "语言",
                "片长",
                "上映日期",
                "封面URL",
                "简介",
                "制片国家",
            ],
            "enabled": False,
        },
        "omdb": {
            "priority": 3,
            "trusted_fields": ["语言", "片长", "上映日期", "导演", "类型"],
            "enabled": False,
        },
    },
    "merge_policy": "priority_then_non_empty",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(s: Any) -> str:
    if s is None:
        return ""
    return str(s).strip()


def canonical_key(title: str, year: str, director: str) -> str:
    """生成稳定主键：片名|年份|首位导演。

    用于跨源去重。年份只取 4 位数字；导演取第一位（通常是主要导演）。
    """
    title_clean = _clean(title).replace("|", " ")
    year_clean = ""
    if year:
        m = re.search(r"(\d{4})", _clean(year))
        if m:
            year_clean = m.group(1)
    first_director = ""
    if director:
        first_director = _clean(director).split("/")[0].strip()
    return f"{title_clean}|{year_clean}|{first_director}"


def _extract_source_id(row: dict, source: str) -> str | None:
    """从行数据中提取 source id。"""
    if source in ("douban", "douban-web"):
        return extract_subject_id(row.get("详情URL", ""))
    # tmdb/omdb 后续扩展
    return None


class MovieStore:
    """电影主数据存储，负责去重、合并、来源追溯。"""

    def __init__(
        self,
        csv_path: Path = ENRICHED_CSV,
        sources_path: Path = SOURCES_JSON,
        registry_path: Path = REGISTRY_JSON,
    ):
        self.csv_path = csv_path
        self.sources_path = sources_path
        self.registry_path = registry_path

        self.registry = self._load_registry()
        self.rows: list[dict[str, str]] = self._load_csv()
        self.sources: dict[str, dict] = self._load_sources()

        # 构建索引
        self._rebuild_index()

    # ----------------------------------------------------------
    # 加载
    # ----------------------------------------------------------

    def _load_registry(self) -> dict:
        if self.registry_path.exists():
            try:
                return json.loads(self.registry_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        self.registry_path.write_text(
            json.dumps(DEFAULT_REGISTRY, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return DEFAULT_REGISTRY

    def _load_csv(self) -> list[dict[str, str]]:
        if not self.csv_path.exists():
            return []
        with open(self.csv_path, encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    def _load_sources(self) -> dict[str, dict]:
        if self.sources_path.exists():
            try:
                return json.loads(self.sources_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"version": 1, "subjects": {}}

    def _rebuild_index(self):
        """重建索引。"""
        self.by_subject_id: dict[str, dict] = {}
        self.by_key: dict[str, dict] = {}

        for row in self.rows:
            sid = extract_subject_id(row.get("详情URL", ""))
            if sid:
                self.by_subject_id[sid] = row
            key = canonical_key(
                row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
            )
            # 理论上不应重复，若重复保留第一个
            if key not in self.by_key:
                self.by_key[key] = row

    # ----------------------------------------------------------
    # 查询
    # ----------------------------------------------------------

    def exists(
        self,
        row: dict | None = None,
        subject_id: str | None = None,
        canonical_key_str: str | None = None,
    ) -> bool:
        """判断影片是否已存在。"""
        if subject_id and subject_id in self.by_subject_id:
            return True
        if canonical_key_str and canonical_key_str in self.by_key:
            return True
        if row:
            sid = extract_subject_id(row.get("详情URL", ""))
            key = canonical_key(
                row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
            )
            return self.exists(subject_id=sid, canonical_key_str=key)
        return False

    def find(
        self,
        row: dict | None = None,
        subject_id: str | None = None,
        canonical_key_str: str | None = None,
    ) -> dict | None:
        """查找已存在的行。"""
        if subject_id and subject_id in self.by_subject_id:
            return self.by_subject_id[subject_id]
        if canonical_key_str and canonical_key_str in self.by_key:
            return self.by_key[canonical_key_str]
        if row:
            sid = extract_subject_id(row.get("详情URL", ""))
            key = canonical_key(
                row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
            )
            return self.find(subject_id=sid, canonical_key_str=key)
        return None

    # ----------------------------------------------------------
    # 合并
    # ----------------------------------------------------------

    def merge(
        self,
        row: dict,
        source: str,
        source_id: str | None = None,
        fetched_fields: list[str] | None = None,
    ) -> tuple[str, dict[str, str]]:
        """合并一条新数据。

        返回:
            action: "added" | "merged" | "skipped"
            row:    最终行数据
        """
        row = {k: _clean(v) for k, v in row.items()}
        sid = extract_subject_id(row.get("详情URL", ""))
        key = canonical_key(
            row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
        )

        # 1. 若详情URL 已存在：按字段优先级合并
        if sid and sid in self.by_subject_id:
            target = self.by_subject_id[sid]
            action = "merged"
        # 2. 若 canonical_key 已存在：合并到同一部
        elif key in self.by_key:
            target = self.by_key[key]
            action = "merged"
        else:
            # 3. 新影片
            target = dict.fromkeys(MOVIE_COLUMNS, "")
            target.update(row)
            self.rows.append(target)
            self.by_subject_id[sid] = target if sid else None  # type: ignore
            if key:
                self.by_key[key] = target
            action = "added"

        if action == "merged":
            self._merge_fields(target, row, source)

        # 记录来源
        self._record_source(target, source, source_id, fetched_fields)

        # 更新来源列（轻量展示）
        self._update_source_columns(target)

        return action, target

    def _merge_fields(self, target: dict, incoming: dict, source: str):
        """按来源优先级合并字段。"""
        source_cfg = self.registry.get("sources", {}).get(source, {})
        source_priority = source_cfg.get("priority", 99)

        for col in MOVIE_COLUMNS:
            if col in ("详情URL",):
                continue
            new_val = _clean(incoming.get(col, ""))
            if not new_val:
                continue

            old_val = _clean(target.get(col, ""))
            if not old_val:
                target[col] = new_val
                continue

            # 当前已有值，按优先级决定是否覆盖
            # ponytail: 简单策略——若新源优先级更高或字段属于其信任字段，则覆盖
            if self.registry.get("merge_policy") == "priority_then_non_empty":
                # 找到当前值来自哪个源（取优先级最高者）
                current_priority = self._field_source_priority(target, col)
                if source_priority <= current_priority:
                    target[col] = new_val

    def _field_source_priority(self, row: dict, field: str) -> int:
        """获取某字段当前值的来源优先级（最小优先级）。"""
        sid = extract_subject_id(row.get("详情URL", ""))
        key = canonical_key(
            row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
        )
        lookup_id = sid or key
        entry = self.sources.get("subjects", {}).get(str(lookup_id), {})
        min_prio = 99
        for src_name, src_info in entry.get("sources", {}).items():
            if field in src_info.get("fields", []):
                cfg = self.registry.get("sources", {}).get(src_name, {})
                min_prio = min(min_prio, cfg.get("priority", 99))
        return min_prio

    def _record_source(
        self,
        row: dict,
        source: str,
        source_id: str | None,
        fetched_fields: list[str] | None,
    ):
        """记录来源与抓取历史。"""
        sid = extract_subject_id(row.get("详情URL", ""))
        key = canonical_key(
            row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
        )
        lookup_id = sid or key
        lookup_id_str = str(lookup_id)

        subjects = self.sources.setdefault("subjects", {})
        entry = subjects.setdefault(lookup_id_str, {})
        entry["canonical_key"] = key
        entry["last_updated"] = _now_iso()

        src_entry = entry.setdefault("sources", {}).setdefault(source, {})
        src_entry["id"] = source_id
        src_entry["last_fetched"] = _now_iso()
        if fetched_fields:
            src_entry["fields"] = list(
                set(src_entry.get("fields", [])) | set(fetched_fields)
            )

    def _update_source_columns(self, row: dict):
        """更新轻量来源列（不影响现有 18 列消费）。"""
        sid = extract_subject_id(row.get("详情URL", ""))
        key = canonical_key(
            row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
        )
        lookup_id = sid or key
        entry = self.sources.get("subjects", {}).get(str(lookup_id), {})
        src_names = sorted(entry.get("sources", {}).keys())
        row["来源"] = ",".join(src_names)

        ids = {}
        for name, info in entry.get("sources", {}).items():
            if info.get("id"):
                ids[name] = info["id"]
        row["来源IDs"] = json.dumps(ids, ensure_ascii=False) if ids else ""

    # ----------------------------------------------------------
    # 保存
    # ----------------------------------------------------------

    def save(self):
        """持久化 CSV 与来源 JSON。"""
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)

        # 按评分降序
        self.rows.sort(
            key=lambda r: float(r.get("评分", 0) or 0) if r.get("评分") else 0.0,
            reverse=True,
        )

        # 列名：标准列 + 来源列
        columns = MOVIE_COLUMNS + ["来源", "来源IDs"]

        with open(self.csv_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            for row in self.rows:
                # 确保每列都有值
                out = {col: _clean(row.get(col, "")) for col in columns}
                writer.writerow(out)

        self.sources_path.write_text(
            json.dumps(self.sources, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # ----------------------------------------------------------
    # 统计
    # ----------------------------------------------------------

    def stats(self) -> dict:
        return {
            "total": len(self.rows),
            "by_source": self._count_by_source(),
            "duplicates": self._find_duplicates(),
        }

    def _count_by_source(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in self.rows:
            for src in row.get("来源", "").split(","):
                src = src.strip()
                if src:
                    counts[src] = counts.get(src, 0) + 1
        return counts

    def _find_duplicates(self) -> dict[str, int]:
        keys: dict[str, int] = {}
        for row in self.rows:
            key = canonical_key(
                row.get("片名", ""), row.get("年份", ""), row.get("导演", "")
            )
            keys[key] = keys.get(key, 0) + 1
        return {k: v for k, v in keys.items() if v > 1}


if __name__ == "__main__":
    store = MovieStore()
    print("当前片库统计:", store.stats())
