"""
一键刷新电影数据。

默认只运行分析流程（将 data/raw/movie/movies_enriched.csv 输出到 web/data/）。
使用 --crawl 会先运行发现 + API 补全；使用 --deep 会额外运行详情页深度补全 + 海报下载。

用法:
    python scripts/refresh_movies.py                  # 只跑分析
    python scripts/refresh_movies.py --crawl          # 发现 + API 补全 + 分析
    python scripts/refresh_movies.py --deep           # 完整流程（含 Selenium 深度补全）
    python scripts/refresh_movies.py --crawl --limit 200   # 限制 API 补全 200 部
"""

import argparse
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
CRAWLER_DIR = PROJECT_ROOT / "pipelines" / "movie" / "crawler"
ANALYZER_DIR = PROJECT_ROOT / "pipelines" / "movie" / "analyzer"


def run_script(path: Path, *args: str) -> int:
    """运行一个 Python 脚本，返回退出码。"""
    if not path.exists():
        print(f"⚠️  脚本不存在: {path}")
        return 1
    cmd = [sys.executable, str(path), *args]
    print(f"\n{'=' * 60}")
    print(f"  运行: {path.name} {' '.join(args)}")
    print(f"{'=' * 60}")
    return subprocess.call(cmd, cwd=PROJECT_ROOT)


def main():
    parser = argparse.ArgumentParser(description="刷新电影数据")
    parser.add_argument(
        "--crawl",
        action="store_true",
        help="同时运行发现 + API 补全（默认只运行分析）",
    )
    parser.add_argument(
        "--deep",
        action="store_true",
        help="运行完整流程，包括 Selenium 详情页深度补全和海报下载",
    )
    parser.add_argument(
        "--only-analyze",
        action="store_true",
        help="只运行分析流程",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="限制 API 补全/深度补全的电影数量（0 表示不限制）",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Selenium 无头模式（仅 --deep 有效）",
    )
    args = parser.parse_args()

    if args.deep:
        args.crawl = True

    if args.crawl:
        # 1. 发现电影 ID
        discover = CRAWLER_DIR / "discover_movies.py"
        if run_script(discover) != 0:
            print("⚠️  发现步骤未完成，继续尝试补全...")

        # 2. API 批量补全
        enrich = CRAWLER_DIR / "enrich_from_api.py"
        enrich_args = []
        if args.limit > 0:
            enrich_args.extend(["--limit", str(args.limit)])
        if run_script(enrich, *enrich_args) != 0:
            print("⚠️  API 补全步骤未完成，继续尝试深度补全...")

        if args.deep:
            # 3. Selenium 详情页深度补全
            deep = CRAWLER_DIR / "deep_enrich.py"
            deep_args = []
            if args.limit > 0:
                deep_args.extend(["--limit", str(args.limit)])
            if args.headless:
                deep_args.append("--headless")
            if run_script(deep, *deep_args) != 0:
                print("⚠️  深度补全步骤未完成，继续尝试海报下载...")

            # 4. 海报下载/校验
            posters = CRAWLER_DIR / "download_posters.py"
            poster_args = []
            if args.limit > 0:
                poster_args.extend(["--limit", str(args.limit)])
            if run_script(posters, *poster_args) != 0:
                print("⚠️  海报下载步骤未完成")

    # 5. 分析流程（始终运行）
    analyze = ANALYZER_DIR / "analyze.py"
    rc = run_script(analyze)

    if rc == 0:
        print("\n✅ 数据刷新完成")
    else:
        print("\n❌ 分析流程失败")
    return rc


if __name__ == "__main__":
    sys.exit(main())
