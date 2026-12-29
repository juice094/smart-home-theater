"""
片库规模性能测算
================
通过复制/扰动现有 movies_complete.csv 生成 1000/3000/10000 部规模的模拟数据，
分别测试加载、搜索、RAG、dashboard 等核心操作的耗时与内存占用。

用法:
    python scripts/evaluation/benchmark_scale.py
"""

import random
import shutil
import sys
import time
import tracemalloc
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

PROJ_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJ_ROOT))

from web.rag_engine import _tfidf_tokenizer

SRC_CSV = PROJ_ROOT / "web" / "data" / "movies_complete.csv"
BENCH_DIR = PROJ_ROOT / "tmp" / "benchmark_scale"
SIZES = [250, 1000, 3000, 10000]

# 用于扰动片名的后缀池
SUFFIXES = ["II", "III", "重返", "前传", "续集", "导演剪辑版", "终极版", "4K重制", "重映版", "特别篇"]


def build_text(row: dict) -> str:
    """与 analyze.py 中 TF-IDF 构建文本一致。"""
    parts = [
        str(row.get("片名", "")),
        str(row.get("原名", "")),
        str(row.get("又名", "")),
        str(row.get("类型", "")),
        str(row.get("导演", "")),
        str(row.get("主演", "")),
        str(row.get("制片国家", "")),
        str(row.get("语言", "")),
        str(row.get("年份", "")),
        str(row.get("简介", "")),
        str(row.get("短评", "")),
    ]
    return " ".join(p for p in parts if p and p != "nan")


def generate_dataset(base_df: pd.DataFrame, target_size: int) -> pd.DataFrame:
    """通过循环复制并扰动 base_df 生成目标规模数据集。"""
    n_base = len(base_df)
    rows = []
    for i in range(target_size):
        src = base_df.iloc[i % n_base].to_dict()
        row = dict(src)
        # 扰动片名、年份、评分等，避免完全重复导致索引异常
        cycle = i // n_base
        suffix = SUFFIXES[cycle % len(SUFFIXES)] if cycle > 0 else ""
        row["片名"] = f"{row.get('片名', '')}{suffix}{'' if cycle == 0 else f'·{cycle}'}"
        row["年份"] = str(int(row.get("年份", 2000)) + (cycle % 30))
        row["评分"] = round(min(10.0, max(1.0, float(row.get("评分", 8.0)) + random.uniform(-0.5, 0.5))), 1)
        row["_id"] = i
        rows.append(row)
    return pd.DataFrame(rows)


def save_dataset(df: pd.DataFrame, size: int) -> Path:
    """保存模拟数据集到临时目录。"""
    path = BENCH_DIR / f"movies_{size}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def build_tfidf_index(df: pd.DataFrame) -> tuple[TfidfVectorizer, object, list]:
    """为模拟数据集构建 TF-IDF 索引。"""
    texts = df.apply(build_text, axis=1).tolist()
    vectorizer = TfidfVectorizer(tokenizer=_tfidf_tokenizer, lowercase=False, max_features=5000)
    matrix = vectorizer.fit_transform(texts)
    return vectorizer, matrix, list(range(len(df)))


def benchmark_load(csv_path: Path) -> tuple[float, float]:
    """测试 CSV 加载耗时与峰值内存。"""
    tracemalloc.start()
    t0 = time.perf_counter()
    pd.read_csv(csv_path, encoding="utf-8-sig")
    t1 = time.perf_counter()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return (t1 - t0) * 1000, peak / 1024 / 1024


def benchmark_filter(df: pd.DataFrame) -> float:
    """测试过滤操作耗时（循环 100 次取平均）。"""
    t0 = time.perf_counter()
    for _ in range(100):
        mask = (
            (df["评分"] > 0)
            & df["导演"].astype(str).str.strip().ne("")
            & df["类型"].astype(str).str.contains("剧情", na=False)
            & (df["评分"] >= 8.5)
        )
        _ = df[mask].copy()
    t1 = time.perf_counter()
    return (t1 - t0) * 10  # 单次 ms


def benchmark_search(df: pd.DataFrame, queries: list[str]) -> float:
    """测试简单字符串搜索耗时。"""
    t0 = time.perf_counter()
    for _ in range(100):
        for q in queries:
            query = q.lower()
            mask = (
                df["片名"].astype(str).str.lower().str.contains(query, na=False)
                | df["导演"].astype(str).str.lower().str.contains(query, na=False)
                | df["主演"].astype(str).str.lower().str.contains(query, na=False)
                | df["简介"].astype(str).str.lower().str.contains(query, na=False)
                | df["类型"].astype(str).str.lower().str.contains(query, na=False)
            )
            _ = df[mask].copy()
    t1 = time.perf_counter()
    return (t1 - t0) * 10 / len(queries)


def benchmark_rag(vectorizer, matrix, queries: list[str]) -> float:
    """测试 RAG TF-IDF 检索耗时。"""
    from sklearn.metrics.pairwise import cosine_similarity

    t0 = time.perf_counter()
    for _ in range(100):
        for q in queries:
            qvec = vectorizer.transform([q])
            _ = cosine_similarity(qvec, matrix).flatten().argsort()[::-1][:10]
    t1 = time.perf_counter()
    return (t1 - t0) * 10 / len(queries)


def benchmark_dashboard(df: pd.DataFrame) -> float:
    """测试 dashboard 聚合统计耗时。"""
    t0 = time.perf_counter()
    for _ in range(100):
        _ = df["评分"].mean()
        _ = df["类型"].astype(str).str.split("/").explode().value_counts().head(15)
        _ = df["制片国家"].astype(str).str.split("/").explode().value_counts().head(10)
        _ = df["年份"].astype(str).str.extract(r"(\\d{4})")[0].value_counts().sort_index()
    t1 = time.perf_counter()
    return (t1 - t0) * 10


def main():
    print("=" * 70)
    print("  片库规模性能测算")
    print("=" * 70)

    if not SRC_CSV.exists():
        print(f"❌ 源文件不存在: {SRC_CSV}")
        sys.exit(1)

    base_df = pd.read_csv(SRC_CSV, encoding="utf-8-sig")
    print(f"\n源数据集: {len(base_df)} 部电影")

    queries = ["肖申克", "爱情", "科幻", "日本", "悬疑", "憨豆先生"]
    results = []

    for size in SIZES:
        print(f"\n--- 规模: {size} 部 ---")
        df = generate_dataset(base_df, size)
        csv_path = save_dataset(df, size)
        print(f"  生成模拟数据: {csv_path} ({csv_path.stat().st_size / 1024:.1f} KB)")

        # 构建索引
        t0 = time.perf_counter()
        vectorizer, matrix, movie_ids = build_tfidf_index(df)
        idx_time = (time.perf_counter() - t0) * 1000
        print(f"  TF-IDF 索引构建: {idx_time:.2f} ms, shape={matrix.shape}")

        # 加载
        load_ms, load_mem_mb = benchmark_load(csv_path)
        print(f"  CSV 加载: {load_ms:.2f} ms, 峰值内存 {load_mem_mb:.2f} MB")

        # 过滤
        filter_ms = benchmark_filter(df)
        print(f"  filter 单次: {filter_ms:.3f} ms")

        # 搜索
        search_ms = benchmark_search(df, queries)
        print(f"  search 单次: {search_ms:.3f} ms")

        # RAG
        rag_ms = benchmark_rag(vectorizer, matrix, queries)
        print(f"  RAG 单次: {rag_ms:.3f} ms")

        # Dashboard
        dash_ms = benchmark_dashboard(df)
        print(f"  dashboard 单次: {dash_ms:.3f} ms")

        results.append({
            "size": size,
            "csv_kb": csv_path.stat().st_size / 1024,
            "index_ms": idx_time,
            "load_ms": load_ms,
            "load_mem_mb": load_mem_mb,
            "filter_ms": filter_ms,
            "search_ms": search_ms,
            "rag_ms": rag_ms,
            "dash_ms": dash_ms,
        })

    print("\n" + "=" * 70)
    print("  汇总对比")
    print("=" * 70)
    print(f"{'规模':>8} {'CSV(KB)':>10} {'索引(ms)':>10} {'加载(ms)':>10} {'内存(MB)':>10} {'过滤(ms)':>10} {'搜索(ms)':>10} {'RAG(ms)':>10} {'仪表板(ms)':>12}")
    for r in results:
        print(
            f"{r['size']:>8} {r['csv_kb']:>10.1f} {r['index_ms']:>10.2f} {r['load_ms']:>10.2f} "
            f"{r['load_mem_mb']:>10.2f} {r['filter_ms']:>10.3f} {r['search_ms']:>10.3f} "
            f"{r['rag_ms']:>10.3f} {r['dash_ms']:>12.3f}"
        )

    # 清理临时文件
    shutil.rmtree(BENCH_DIR, ignore_errors=True)
    print(f"\n  ✅ 已清理临时文件: {BENCH_DIR}")


if __name__ == "__main__":
    main()
