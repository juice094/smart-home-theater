"""
通过豆瓣移动端 API 批量补充电影详情数据
==========================================
输入：data/raw/movie/movies_candidates.csv（优先）或 movies_top250.csv
输出：data/raw/movie/movies_enriched.csv（完整 18 字段）
      data/raw/movie/enrichment_state.json（增量状态：success/partial/failed）

支持增量运行：已存在且核心字段完整的记录不会重复请求；
仅对新增、API 失败或核心字段缺失的记录调用移动端 API。
"""

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# 支持直接运行脚本时导入 crawler 包
sys.path.insert(0, str(Path(__file__).parent.parent))

from crawler.douban_api import fetch_and_extract
from crawler.douban_parser import extract_subject_id
from crawler.schema import MOVIE_COLUMNS, normalize_row

PROJ_ROOT = Path(__file__).parent.parent.parent.parent  # project root
DATA_DIR = PROJ_ROOT / "data" / "raw" / "movie"
IN_CSV_CANDIDATES = DATA_DIR / "movies_candidates.csv"
IN_CSV_TOP250 = DATA_DIR / "movies_top250.csv"
OUT_CSV = DATA_DIR / "movies_enriched.csv"
STATE_JSON = DATA_DIR / "enrichment_state.json"

CORE_FIELDS = ["片名", "评分", "导演", "类型"]
DEEP_FIELDS = ["语言", "片长", "上映日期", "简介", "评论数", "封面URL"]


def load_state() -> dict:
    """加载增量状态文件。"""
    if not STATE_JSON.exists():
        return {"subjects": {}, "version": 1}
    try:
        with open(STATE_JSON, encoding="utf-8") as f:
            data = json.load(f)
            if "subjects" not in data:
                data["subjects"] = {}
            return data
    except Exception:
        return {"subjects": {}, "version": 1}


def save_state(state: dict):
    """保存增量状态文件。"""
    with open(STATE_JSON, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def row_missing_fields(row: dict, fields: list[str]) -> list[str]:
    """返回指定字段中为空字符串的字段名列表。"""
    return [f for f in fields if not str(row.get(f, "")).strip()]


def classify_row(row: dict) -> tuple[str, list[str]]:
    """判断一行数据的状态和缺失字段。

    返回:
        status: "success" | "partial" | "failed"
        missing: 缺失字段列表
    """
    core_missing = row_missing_fields(row, CORE_FIELDS)
    if core_missing:
        return "failed", core_missing + row_missing_fields(row, DEEP_FIELDS)

    deep_missing = row_missing_fields(row, DEEP_FIELDS)
    if deep_missing:
        return "partial", deep_missing
    return "success", []


def update_state(state: dict, sid: str, row: dict, api_status: str):
    """更新某个 subject 的增量状态。"""
    status, missing = classify_row(row)
    now = datetime.now(timezone.utc).isoformat()
    state["subjects"][sid] = {
        "api_status": api_status,
        "status": status,
        "missing_fields": missing,
        "last_api_at": now,
    }


def load_existing() -> dict[str, dict]:
    """读取已有 movies_enriched.csv，按 subject ID 索引。"""
    if not OUT_CSV.exists():
        return {}
    existing: dict[str, dict] = {}
    with open(OUT_CSV, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sid = extract_subject_id(row.get("详情URL", ""))
            if sid:
                existing[sid] = row
    return existing


def load_candidates() -> list[dict]:
    """加载候选电影列表，优先 candidates CSV，回退到 top250 CSV。"""
    path = IN_CSV_CANDIDATES if IN_CSV_CANDIDATES.exists() else IN_CSV_TOP250
    if not path.exists():
        print(f"❌ 输入文件不存在: {path}")
        print("请先用 discover_movies.py 或 douban_spider.py 生成数据。")
        sys.exit(1)

    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def merge_with_api(existing_row: dict, api_data: dict[str, str]) -> dict[str, str]:
    """把 API 数据合并到已有行，API 字段优先。"""
    return {
        "片名": api_data.get("片名") or existing_row.get("片名", ""),
        "评分": api_data.get("评分") or existing_row.get("评分", ""),
        "评分人数": api_data.get("评分人数") or existing_row.get("评分人数", ""),
        "导演": api_data.get("导演") or existing_row.get("导演", ""),
        "主演": api_data.get("主演") or existing_row.get("主演", ""),
        "类型": api_data.get("类型") or existing_row.get("类型", ""),
        "制片国家": api_data.get("制片国家") or existing_row.get("制片国家", ""),
        "语言": api_data.get("语言") or existing_row.get("语言", ""),
        "片长": api_data.get("片长") or existing_row.get("片长", ""),
        "上映日期": api_data.get("上映日期") or existing_row.get("上映日期", ""),
        "年份": api_data.get("年份") or existing_row.get("年份", ""),
        "原名": api_data.get("原名") or existing_row.get("原名", ""),
        "又名": api_data.get("又名") or existing_row.get("又名", ""),
        "短评": existing_row.get("短评", ""),
        "简介": api_data.get("简介") or existing_row.get("简介", ""),
        "评论数": api_data.get("评论数") or existing_row.get("评论数", ""),
        "封面URL": api_data.get("封面URL") or existing_row.get("封面URL", ""),
        "详情URL": existing_row.get("详情URL", ""),
    }


def build_empty_row(candidate: dict) -> dict[str, str]:
    """从候选行生成一个空的标准行。"""
    return dict.fromkeys(MOVIE_COLUMNS, "")


def main():
    parser = argparse.ArgumentParser(description="豆瓣 API 批量补全电影详情")
    parser.add_argument(
        "--force",
        action="store_true",
        help="强制重新请求所有候选电影（忽略已有完整记录）",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="最多处理 N 部候选电影（0 表示不限制）",
    )
    parser.add_argument(
        "--use-store",
        action="store_true",
        default=True,
        help="使用 MovieStore 进行去重合并（默认开启）",
    )
    parser.add_argument(
        "--no-use-store",
        action="store_true",
        help="关闭 MovieStore，使用旧版 CSV 合并逻辑",
    )
    args = parser.parse_args()

    use_store = args.use_store and not args.no_use_store

    print("=" * 60)
    print("  豆瓣移动 API 批量补全")
    print("=" * 60)

    candidates = load_candidates()
    print(f"候选电影: {len(candidates)} 部")

    # 加载 MovieStore，实现统一去重合并
    store = None
    if use_store:
        try:
            sys.path.insert(0, str(PROJ_ROOT))
            from pipelines.movie.core.movie_store import MovieStore

            store = MovieStore()
            print(f"  MovieStore 已加载: {len(store.rows)} 部")
        except Exception as e:
            print(f"  ⚠️ MovieStore 加载失败: {e}，回退到旧版逻辑")

    existing = load_existing()
    print(f"现有 movies_enriched.csv: {len(existing)} 部")

    state = load_state()

    merged: dict[str, dict[str, str]] = {}
    to_fetch: list[tuple[str, dict]] = []  # (sid, candidate_or_existing)

    for m in candidates:
        url = m.get("详情URL", "")
        sid = extract_subject_id(url) or ""
        if not sid:
            continue

        # 使用 MovieStore 判断是否存在
        if store and store.exists(subject_id=sid):
            existing_row = store.find(subject_id=sid)
            status, _ = classify_row(existing_row)
            merged[sid] = existing_row
            update_state(state, sid, existing_row, "success" if status == "success" else "failed")
            if args.force or status in ("failed", "partial"):
                to_fetch.append((sid, existing_row))
            continue

        if sid in existing:
            row = existing[sid]
            status, _ = classify_row(row)
            # 无论如何先保留已有数据并更新状态，避免 limit 运行时丢失。
            merged[sid] = row
            update_state(state, sid, row, "success" if status == "success" else "failed")
            if args.force or status in ("failed", "partial"):
                to_fetch.append((sid, row))
        else:
            # 新记录：先用候选行占位，再请求 API
            placeholder = build_empty_row(m)
            placeholder["片名"] = m.get("片名", "")
            placeholder["评分"] = m.get("评分", "")
            placeholder["详情URL"] = url
            to_fetch.append((sid, placeholder))

    if args.limit > 0:
        to_fetch = to_fetch[: args.limit]

    print(f"需要调用 API: {len(to_fetch)} 部")

    api_success = 0
    api_failed = 0

    for i, (sid, base_row) in enumerate(to_fetch):
        api_data = fetch_and_extract(sid, delay=True)
        api_status = "failed"

        if api_data:
            row = merge_with_api(base_row, api_data)
            row["详情URL"] = f"https://movie.douban.com/subject/{sid}/"
            api_status = "success"
            api_success += 1
        else:
            # API 失败时保留 base_row（可能是已有数据或候选占位）
            row = dict(base_row)
            api_failed += 1

        merged[sid] = row
        update_state(state, sid, row, api_status)

        status, missing = classify_row(row)
        icon = "✅" if status == "success" else ("🟡" if status == "partial" else "❌")
        print(
            f"  [{i + 1:3d}/{len(to_fetch)}] {icon} {row['片名'][:22]:22s} "
            f"评分:{row['评分']:4s} 状态:{status}"
        )

        if (i + 1) % 20 == 0:
            print(f"  --- 已完成 {i + 1}/{len(to_fetch)}，API 成功 {api_success}，失败 {api_failed} ---")
            save_state(state)

    # 保存状态
    save_state(state)

    # 使用 MovieStore 合并结果（如果启用）
    if store:
        print("\n  🗄️  使用 MovieStore 合并结果...")
        for sid, row in merged.items():
            store.merge(row, source="douban", source_id=sid)
        store.save()
        rows = store.rows
        print(f"  MovieStore 保存完成，共 {len(rows)} 部")
    else:
        # 旧版：写出 CSV（按评分降序）
        rows = list(merged.values())
        rows.sort(key=lambda r: float(r.get("评分", 0) or 0), reverse=True)

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(OUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(MOVIE_COLUMNS)
            writer.writerows([normalize_row(r) for r in rows])

    # 统计
    status_counts = {"success": 0, "partial": 0, "failed": 0}
    for row in rows:
        st, _ = classify_row(row)
        status_counts[st] += 1

    print(f"\n{'=' * 60}")
    print(f"  完成！共 {len(rows)} 部")
    print(f"  API 调用: 成功 {api_success} | 失败 {api_failed}")
    print(f"  最终状态: 完整 {status_counts['success']} | 部分 {status_counts['partial']} | 失败 {status_counts['failed']}")
    print(f"  输出: {OUT_CSV}")
    print(f"  状态: {STATE_JSON}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
