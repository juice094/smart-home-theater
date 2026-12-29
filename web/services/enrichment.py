"""
电影数据动态补全服务
====================
为 web 端和 agent 提供触发全库刷新、单部电影补全的能力。

所有补全操作最终都落盘到：
  - data/raw/movie/movies_enriched.csv
  - data/raw/movie/enrichment_state.json
  - web/data/ 下的分析结果

并通过 web.services.movies.clear_movies_cache() 让前端重新加载。
"""

import csv
import json
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

from core import config as app_config
from web.services import movies as movie_service

# 把 crawler 包加入路径，方便直接复用已有函数
CRAWLER_DIR = app_config.PROJECT_ROOT / "pipelines" / "movie" / "crawler"
if str(CRAWLER_DIR.parent) not in sys.path:
    sys.path.insert(0, str(CRAWLER_DIR.parent))

from crawler.douban_api import fetch_and_extract  # noqa: E402
from crawler.douban_parser import extract_subject_id  # noqa: E402
from crawler.schema import MOVIE_COLUMNS, normalize_row  # noqa: E402

DATA_DIR = app_config.RAW_MOVIE_DIR
ENRIChed_CSV = DATA_DIR / "movies_enriched.csv"
STATE_JSON = DATA_DIR / "enrichment_state.json"
REFRESH_LOG = DATA_DIR / "refresh.log"

# 模块级后台刷新任务状态
_refresh_lock = threading.Lock()
_refresh_process: subprocess.Popen | None = None
_refresh_meta: dict = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_csv_rows() -> list[dict]:
    if not ENRIChed_CSV.exists():
        return []
    with open(ENRIChed_CSV, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _save_csv_rows(rows: list[dict]):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(ENRIChed_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(MOVIE_COLUMNS)
        writer.writerows([normalize_row(r) for r in rows])


def _load_state() -> dict:
    if not STATE_JSON.exists():
        return {"subjects": {}, "version": 1}
    try:
        with open(STATE_JSON, encoding="utf-8") as f:
            data = json.load(f)
            data.setdefault("subjects", {})
            return data
    except Exception:
        return {"subjects": {}, "version": 1}


def _save_state(state: dict):
    with open(STATE_JSON, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def _classify(row: dict) -> tuple[str, list[str]]:
    """返回 (status, missing_fields)。"""
    core = ["片名", "评分", "导演", "类型"]
    deep = ["语言", "片长", "上映日期", "简介", "评论数", "封面URL"]
    core_missing = [f for f in core if not str(row.get(f, "")).strip()]
    if core_missing:
        return "failed", core_missing + [f for f in deep if not str(row.get(f, "")).strip()]
    deep_missing = [f for f in deep if not str(row.get(f, "")).strip()]
    if deep_missing:
        return "partial", deep_missing
    return "success", []


# ============================================================
# 全库刷新
# ============================================================


def start_refresh(mode: str = "analyze", limit: int = 0, headless: bool = False) -> dict:
    """在后台启动刷新流程。返回任务元信息。"""
    global _refresh_process, _refresh_meta

    script = app_config.PROJECT_ROOT / "scripts" / "refresh_movies.py"
    cmd = [sys.executable, str(script)]
    if mode == "crawl":
        cmd.append("--crawl")
    elif mode == "deep":
        cmd.append("--deep")
    else:
        cmd.append("--only-analyze")

    if limit > 0:
        cmd.extend(["--limit", str(limit)])
    if headless:
        cmd.append("--headless")

    # 清空旧日志
    REFRESH_LOG.write_text(f"[{_now_iso()}] 启动刷新: {' '.join(cmd)}\n", encoding="utf-8")

    with _refresh_lock:
        # 如果已有任务在跑，返回其信息
        if _refresh_process is not None and _refresh_process.poll() is None:
            return {
                "started": False,
                "reason": "已有刷新任务在运行",
                "task": _refresh_meta,
            }

        # ponytail: 日志文件需保持打开直到子进程结束，不能放入 with 关闭。
        _refresh_log_file = open(REFRESH_LOG, "a", encoding="utf-8")  # noqa: SIM115
        _refresh_process = subprocess.Popen(
            cmd,
            stdout=_refresh_log_file,
            stderr=subprocess.STDOUT,
            cwd=app_config.PROJECT_ROOT,
        )
        _refresh_meta = {
            "pid": _refresh_process.pid,
            "mode": mode,
            "limit": limit,
            "headless": headless,
            "started_at": _now_iso(),
        }

    return {"started": True, "task": _refresh_meta}


def get_refresh_status() -> dict:
    """获取后台刷新任务状态。"""
    global _refresh_process, _refresh_meta

    with _refresh_lock:
        proc = _refresh_process

    if not _refresh_meta:
        return {"running": False, "message": "尚无刷新记录"}

    running = proc is not None and proc.poll() is None
    status = {
        "running": running,
        "task": _refresh_meta,
    }

    if not running and proc is not None:
        status["exit_code"] = proc.poll()

    # 读取日志末尾
    log_tail = []
    if REFRESH_LOG.exists():
        try:
            lines = REFRESH_LOG.read_text(encoding="utf-8").splitlines()
            log_tail = lines[-50:]
        except Exception:
            pass
    status["log_tail"] = log_tail

    return status


def wait_for_refresh(timeout: float = 30.0) -> dict:
    """阻塞等待后台刷新结束（仅用于单测或短任务），返回状态。"""
    start = time.time()
    while time.time() - start < timeout:
        st = get_refresh_status()
        if not st.get("running"):
            return st
        time.sleep(0.5)
    return get_refresh_status()


# ============================================================
# 单部电影补全
# ============================================================


def enrich_single_movie(
    movie_id: int | None = None,
    subject_id: str | None = None,
    title: str | None = None,
) -> dict:
    """对单部电影进行 API 补全，更新 CSV 和状态文件。

    优先级：movie_id > subject_id > title
    """
    rows = _load_csv_rows()
    target_idx: int | None = None
    target_row: dict | None = None
    found_subject: str | None = None

    if movie_id is not None and 0 <= movie_id < len(rows):
        target_idx = movie_id
        target_row = dict(rows[movie_id])
        found_subject = extract_subject_id(target_row.get("详情URL", ""))

    if target_row is None and subject_id:
        found_subject = subject_id
        for i, row in enumerate(rows):
            sid = extract_subject_id(row.get("详情URL", ""))
            if sid == subject_id:
                target_idx = i
                target_row = dict(row)
                break

    if target_row is None and title:
        title_clean = str(title).strip().lower()
        for i, row in enumerate(rows):
            if str(row.get("片名", "")).strip().lower() == title_clean:
                target_idx = i
                target_row = dict(row)
                found_subject = extract_subject_id(row.get("详情URL", ""))
                break

    if target_row is None:
        return {"ok": False, "error": "未找到指定电影"}

    if not found_subject:
        return {"ok": False, "error": "该电影没有豆瓣 subject id，无法补全"}

    # 调用豆瓣移动 API
    api_data = fetch_and_extract(found_subject, delay=True)

    # 合并：API 字段优先，原数据作为 fallback
    for col in MOVIE_COLUMNS:
        if col == "详情URL":
            continue
        val = api_data.get(col) if api_data else None
        if val and str(val).strip():
            target_row[col] = val

    # 如果 API 没返回封面但原有也没有，详情 URL 保持不变即可；
    # 这里不触发 Selenium，保持轻量。需要详情页补全请用 deep_enrich.py 或 refresh --deep。
    if not api_data:
        status, missing = _classify(target_row)
        return {
            "ok": False,
            "error": "豆瓣 API 未返回数据（可能触发风控）",
            "subject_id": found_subject,
            "title": target_row.get("片名"),
            "status": status,
            "missing_fields": missing,
        }

    # 更新行
    rows[target_idx] = target_row

    # 更新状态
    state = _load_state()
    status, missing = _classify(target_row)
    entry = state["subjects"].setdefault(found_subject, {})
    entry.update(
        {
            "api_status": "success",
            "status": status,
            "missing_fields": missing,
            "last_api_at": _now_iso(),
        }
    )

    # 写出
    _save_csv_rows(rows)
    _save_state(state)

    # 让 web 缓存失效
    movie_service.clear_movies_cache()

    return {
        "ok": True,
        "subject_id": found_subject,
        "title": target_row.get("片名"),
        "status": status,
        "missing_fields": missing,
    }


# ============================================================
# 触发分析（analyze.py）
# ============================================================


def trigger_analyze() -> dict:
    """触发 analyze.py 重新生成 web/data/。"""
    script = app_config.PROJECT_ROOT / "pipelines" / "movie" / "analyzer" / "analyze.py"
    try:
        result = subprocess.run(
            [sys.executable, str(script)],
            cwd=app_config.PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        movie_service.clear_movies_cache()
        return {
            "ok": result.returncode == 0,
            "exit_code": result.returncode,
            "stdout": result.stdout[-2000:] if result.stdout else "",
            "stderr": result.stderr[-2000:] if result.stderr else "",
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}
