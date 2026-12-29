"""
批量下载并校验电影海报
======================
读取 movies_enriched.csv 中的封面 URL，预下载到 web/data/cache/posters/，
校验图片魔数，把结果记录到 enrichment_state.json。

用法：
  python download_posters.py              # 处理所有缺失/未校验的海报
  python download_posters.py --limit 100  # 只处理前 100 个
  python download_posters.py --force      # 强制重新下载已缓存的海报
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from crawler.douban_parser import extract_subject_id

PROJ_ROOT = Path(__file__).parent.parent.parent.parent  # project root
DATA_DIR = PROJ_ROOT / "data" / "raw" / "movie"
IN_CSV = DATA_DIR / "movies_enriched.csv"
STATE_JSON = DATA_DIR / "enrichment_state.json"
POSTER_CACHE_DIR = PROJ_ROOT / "web" / "data" / "cache" / "posters"

HEADERS = {
    "Referer": "https://movie.douban.com/",
    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
}


def load_state() -> dict:
    if not STATE_JSON.exists():
        return {"subjects": {}, "version": 1}
    try:
        with open(STATE_JSON, encoding="utf-8") as f:
            data = json.load(f)
            data.setdefault("subjects", {})
            return data
    except Exception:
        return {"subjects": {}, "version": 1}


def save_state(state: dict):
    with open(STATE_JSON, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def is_valid_image(content: bytes) -> bool:
    if len(content) < 8:
        return False
    magic = content[:8]
    return (
        magic.startswith(b"\xff\xd8\xff")
        or magic.startswith(b"\x89PNG\r\n\x1a\n")
        or magic.startswith(b"GIF87a")
        or magic.startswith(b"GIF89a")
        or (magic.startswith(b"RIFF") and content[8:12] == b"WEBP")
    )


def poster_cache_path(url: str) -> Path:
    ext = ".jpg"
    if "." in url.rsplit("/", 1)[-1]:
        candidate = "." + url.rsplit("/", 1)[-1].rsplit(".", 1)[-1].split("?")[0]
        if candidate.lower() in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
            ext = candidate
    import hashlib

    name = hashlib.md5(url.encode("utf-8")).hexdigest() + ext
    return POSTER_CACHE_DIR / name


def download_poster(url: str, session: requests.Session, force: bool = False) -> tuple[bool, str]:
    """下载单张海报，返回 (是否成功, 状态说明)。"""
    if not url:
        return False, "missing_url"

    cache_path = poster_cache_path(url)
    POSTER_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    if cache_path.exists() and not force:
        content = cache_path.read_bytes()
        if is_valid_image(content):
            return True, "cached"
        cache_path.unlink()

    try:
        resp = session.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        content = resp.content
        if not is_valid_image(content):
            return False, "invalid_image"
        cache_path.write_bytes(content)
        return True, "downloaded"
    except Exception as e:
        return False, f"error:{e}"


def main():
    parser = argparse.ArgumentParser(description="批量下载电影海报")
    parser.add_argument("--limit", type=int, default=0, help="最多处理 N 个 URL")
    parser.add_argument("--force", action="store_true", help="强制重新下载")
    args = parser.parse_args()

    print("=" * 60)
    print("  批量下载电影海报")
    print("=" * 60)

    if not IN_CSV.exists():
        print(f"❌ 输入文件不存在: {IN_CSV}")
        sys.exit(1)

    state = load_state()
    with open(IN_CSV, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    targets: list[tuple[str, dict]] = []
    for row in rows:
        sid = extract_subject_id(row.get("详情URL", ""))
        if not sid:
            continue
        entry = state["subjects"].setdefault(sid, {})
        url = row.get("封面URL", "").strip()
        cache_path = poster_cache_path(url)
        # 需要处理的情况：URL 为空、缓存不存在、强制重下
        if not url:
            entry["poster_status"] = "missing_url"
            continue
        if not args.force and cache_path.exists():
            content = cache_path.read_bytes()
            if is_valid_image(content):
                entry["poster_status"] = "cached"
                continue
        targets.append((sid, row))

    if args.limit > 0:
        targets = targets[: args.limit]

    print(f"需要下载/校验: {len(targets)} 张海报")

    session = requests.Session()
    session.headers.update(HEADERS)

    ok = 0
    fail = 0

    for i, (sid, row) in enumerate(targets):
        url = row.get("封面URL", "").strip()
        success, detail = download_poster(url, session, force=args.force)
        entry = state["subjects"].setdefault(sid, {})
        entry["poster_status"] = "ok" if success else detail
        title = row.get("片名", "?")[:22]
        icon = "✅" if success else "❌"
        print(f"  [{i + 1:3d}/{len(targets)}] {icon} {title:22s} {detail}")
        if success:
            ok += 1
        else:
            fail += 1

    save_state(state)

    print(f"\n{'=' * 60}")
    print(f"  海报处理完成: 成功 {ok} | 失败 {fail}")
    print(f"  缓存目录: {POSTER_CACHE_DIR}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
