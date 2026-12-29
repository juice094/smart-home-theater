"""
豆瓣移动API 电影发现器
======================
从多个 collection/subject_collection 端点发现电影ID，
去重后输出候选列表，供下游 enrich_from_api.py 批量补全详情。

输出：
  - data/raw/movie/discovered_ids.json      全部去重 ID（含片名、评分、来源）
  - data/raw/movie/movies_candidates.csv    与 MOVIE_COLUMNS 兼容的最小候选表

用法：
  python discover_movies.py              # 不限制评分，收集所有可用 ID
  python discover_movies.py --min-rating 8.0   # 仅保留评分 >= 8.0 的 ID
"""

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import requests

PROJ_ROOT = Path(__file__).parent.parent.parent.parent  # project root
DATA_DIR = PROJ_ROOT / "data" / "raw" / "movie"
IDS_JSON = DATA_DIR / "discovered_ids.json"
CANDIDATES_CSV = DATA_DIR / "movies_candidates.csv"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Referer": "https://m.douban.com/",
}

# 已验证可用的发现端点。
# max_count 仅作为安全上限；当接口返回空或状态码异常时会提前停止。
SOURCES = [
    ("经典电影", "subject_collection/movie_classic/items", 500),
    ("高分电影", "subject_collection/movie_score/items", 500),
    ("Top250", "subject_collection/movie_top250/items", 250),
    ("热门电影", "movie/hot_gaia", 500),
    ("最新电影", "subject_collection/movie_latest/items", 500),
    ("华语电影", "subject_collection/movie_chinese/items", 200),
    ("欧美电影", "subject_collection/movie_american/items", 200),
    ("日本电影", "subject_collection/movie_japanese/items", 100),
    ("韩国电影", "subject_collection/movie_korean/items", 100),
    ("动作片", "subject_collection/movie_action/items", 100),
    ("喜剧片", "subject_collection/movie_comedy/items", 100),
]

# candidates CSV 的最小列集，与 crawler.schema.MOVIE_COLUMNS 兼容
CANDIDATE_COLUMNS = ["片名", "评分", "详情URL"]


def fetch_ids(source_name: str, endpoint: str, max_count: int) -> list[dict]:
    """从端点分页获取电影ID列表，直到接口返回空或异常。"""
    ids = []
    for start in range(0, max_count, 50):
        url = f"https://m.douban.com/rexxar/api/v2/{endpoint}"
        try:
            resp = requests.get(
                url, params={"start": start, "count": 50}, headers=HEADERS, timeout=15
            )
            if resp.status_code != 200:
                print(f"  ⚠️ {source_name}: start={start} status={resp.status_code}，停止")
                break
            data = resp.json()
            items = (
                data.get("subject_collection_items")
                or data.get("items")
                or data.get("subjects")
                or []
            )
            if not items:
                break
            for item in items:
                sid = str(item.get("id", ""))
                title = item.get("title", "")
                rating = item.get("rating", {})
                rate_val = rating.get("value", "") if isinstance(rating, dict) else ""
                ids.append(
                    {
                        "id": sid,
                        "title": title,
                        "rating": rate_val,
                        "source": source_name,
                    }
                )
            print(f"  {source_name}: start={start} → {len(items)} items")
            time.sleep(0.3)
        except Exception as e:
            print(f"  ⚠️ {source_name} start={start}: {e}")
            break
    return ids


def main():
    parser = argparse.ArgumentParser(description="发现豆瓣电影 ID")
    parser.add_argument(
        "--min-rating",
        type=float,
        default=0.0,
        help="最低评分阈值，默认 0（不限制）",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        default=True,
        help="跳过已存在于 MovieStore 的 subject id（默认开启）",
    )
    parser.add_argument(
        "--no-skip-existing",
        action="store_true",
        help="关闭已存在跳过",
    )
    args = parser.parse_args()

    skip_existing = args.skip_existing and not args.no_skip_existing

    print("=" * 60)
    print("  Phase 1: 发现电影 ID")
    print(f"  最低评分阈值: {args.min_rating}")
    print(f"  跳过已存在: {skip_existing}")
    print("=" * 60)

    # 加载 MovieStore 用于跳过已入库 ID
    existing_ids: set[str] = set()
    if skip_existing:
        try:
            sys.path.insert(0, str(PROJ_ROOT))
            from pipelines.movie.core.movie_store import MovieStore

            store = MovieStore()
            existing_ids = set(store.by_subject_id.keys())
            print(f"  已入库 ID: {len(existing_ids)} 个")
        except Exception as e:
            print(f"  ⚠️ 加载 MovieStore 失败: {e}，继续不跳过")

    all_ids: dict[str, dict] = {}
    for name, endpoint, max_count in SOURCES:
        items = fetch_ids(name, endpoint, max_count)
        for item in items:
            sid = item["id"]
            if skip_existing and sid in existing_ids:
                continue
            # 保留评分更高的来源记录
            if sid not in all_ids:
                all_ids[sid] = item
            else:
                old_rating = float(all_ids[sid].get("rating", 0) or 0)
                new_rating = float(item.get("rating", 0) or 0)
                if new_rating > old_rating:
                    all_ids[sid] = item
        skipped_total = len(existing_ids) if skip_existing else 0
        print(f"  累计: {len(all_ids)} 唯一ID（已跳过 {skipped_total} 个入库ID）")
        time.sleep(1)

    # 应用评分过滤
    filtered = [
        item
        for item in all_ids.values()
        if float(item.get("rating", 0) or 0) >= args.min_rating
    ]
    # 按评分降序排列，方便下游按优先级处理
    filtered.sort(key=lambda x: float(x.get("rating", 0) or 0), reverse=True)

    print(f"\n总计发现: {len(all_ids)} 部 | 评分 >= {args.min_rating}: {len(filtered)} 部")

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # 保存完整 ID 列表
    with open(IDS_JSON, "w", encoding="utf-8") as f:
        json.dump(filtered, f, ensure_ascii=False, indent=2)
    print(f"  💾 已保存 ID 列表: {IDS_JSON}")

    # 输出候选 CSV（供 enrich_from_api.py 读取）
    rows = [
        [item.get("title", ""), str(item.get("rating", "")), f"https://movie.douban.com/subject/{item['id']}/"]
        for item in filtered
        if item.get("id")
    ]
    with open(CANDIDATES_CSV, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(CANDIDATE_COLUMNS)
        w.writerows(rows)
    print(f"  💾 已保存候选列表: {CANDIDATES_CSV} ({len(rows)} 部)")

    print(f"\n{'=' * 60}")
    print(f"  ✅ 发现完成！共 {len(rows)} 部候选电影")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
