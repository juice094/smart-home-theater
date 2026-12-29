"""
检索效果评测脚本
================
对项目中的两种检索能力做离线评测：
1. 基础全文搜索（web/services/movies.py::search_movies）
2. TF-IDF RAG 召回（web/rag_engine.py::search_movies）

评测指标：Recall@K、Precision@K、F1@K、HitRate@K、MRR、MAP、NDCG@K。
运行：python scripts/evaluation/eval_retrieval.py
"""

from __future__ import annotations

import logging
import math
import sys
from dataclasses import dataclass
from pathlib import Path

# 把项目根目录加入 PYTHONPATH，方便直接运行
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from web import rag_engine
from web.services import movies as movie_service

# 评测脚本独立运行时没有 Flask 请求上下文，关闭用户服务的日志噪音。
logging.getLogger("web.services.user").setLevel(logging.CRITICAL)


@dataclass(frozen=True)
class EvalCase:
    """单个评测用例。"""

    query: str
    case_type: str
    # ground_truth 是相关电影的片名集合；若为 None，则根据 type/target 动态构建
    ground_truth: set[str] | None = None
    # 动态构建 ground_truth 所需字段
    target: str = ""
    # 额外过滤条件，例如 {"年份": "1994"}
    extra_filters: dict[str, str] | None = None


# 评测用例集：覆盖导演、类型、国家、片名子串、复合条件
EVAL_CASES: list[EvalCase] = [
    # 导演
    EvalCase(query="诺兰的电影", case_type="director", target="诺兰"),
    EvalCase(query="宫崎骏动画", case_type="director", target="宫崎骏"),
    EvalCase(query="王家卫作品", case_type="director", target="王家卫"),
    EvalCase(query="李安导演", case_type="director", target="李安"),
    # 类型
    EvalCase(query="科幻片", case_type="genre", target="科幻"),
    EvalCase(query="动画电影", case_type="genre", target="动画"),
    EvalCase(query="悬疑犯罪", case_type="genre", target="悬疑"),
    EvalCase(query="纪录片", case_type="genre", target="纪录片"),
    # 国家 / 复合
    EvalCase(query="中国电影", case_type="country", target="中国大陆"),
    EvalCase(
        query="日本动画", case_type="country_genre", target="日本", extra_filters={"类型": "动画"}
    ),
    # 片名子串 / 系列
    EvalCase(query="指环王", case_type="title_contains", target="指环王"),
    EvalCase(query="黑客帝国", case_type="title_contains", target="黑客帝国"),
    EvalCase(query="大话西游", case_type="title_contains", target="大话西游"),
    # 模糊语义： manually 指定 ground truth
    EvalCase(
        query="人工智能与机器人",
        case_type="manual",
        ground_truth={"机器人总动员", "机器人之梦", "黑客帝国", "人工智能", "她", "我，机器人"},
    ),
    EvalCase(
        query="二战题材",
        case_type="manual",
        ground_truth={
            "辛德勒的名单",
            "钢琴家",
            "敦刻尔克",
            "美丽人生",
            "拯救大兵瑞恩",
            "鬼子来了",
            "无耻混蛋",
            "血战钢锯岭",
        },
    ),
]


def _matches_case(m: dict, case: EvalCase) -> bool:
    """判断一部电影是否属于某评测用例的 ground truth。"""
    if case.case_type == "director":
        return case.target in str(m.get("导演", ""))
    if case.case_type == "genre":
        return case.target in str(m.get("类型", ""))
    if case.case_type == "country":
        return case.target in str(m.get("制片国家", ""))
    if case.case_type == "country_genre":
        country_ok = case.target in str(m.get("制片国家", ""))
        genre_ok = all(
            g in str(m.get("类型", ""))
            for g in (case.extra_filters or {}).get("类型", "").split("/")
        )
        return country_ok and genre_ok
    if case.case_type == "title_contains":
        return case.target in str(m.get("片名", ""))
    if case.case_type == "manual":
        return str(m.get("片名", "")) in (case.ground_truth or set())
    return False


def build_ground_truth(movies: list[dict], case: EvalCase) -> set[str]:
    """构建某用例的 ground truth 片名集合。"""
    if case.ground_truth is not None:
        return case.ground_truth
    return {str(m.get("片名", "")) for m in movies if _matches_case(m, case)}


def recall_at_k(relevant: set[str], retrieved: list[str], k: int) -> float:
    """Recall@K：召回的相关结果 / 全部相关结果。"""
    if not relevant:
        return 0.0
    retrieved_k = set(retrieved[:k])
    return len(relevant & retrieved_k) / len(relevant)


def precision_at_k(relevant: set[str], retrieved: list[str], k: int) -> float:
    """Precision@K：前 K 个结果中相关的比例。"""
    if k <= 0:
        return 0.0
    retrieved_k = set(retrieved[:k])
    return len(relevant & retrieved_k) / k


def f1_at_k(relevant: set[str], retrieved: list[str], k: int) -> float:
    """F1@K：Precision 与 Recall 的调和平均。"""
    p = precision_at_k(relevant, retrieved, k)
    r = recall_at_k(relevant, retrieved, k)
    if p + r == 0:
        return 0.0
    return 2 * p * r / (p + r)


def hit_rate_at_k(relevant: set[str], retrieved: list[str], k: int) -> float:
    """HitRate@K：前 K 是否命中至少一个相关结果。"""
    retrieved_k = set(retrieved[:k])
    return 1.0 if (relevant & retrieved_k) else 0.0


def mean_reciprocal_rank(relevant: set[str], retrieved: list[str]) -> float:
    """MRR：第一个相关结果排名的倒数。"""
    for i, title in enumerate(retrieved, start=1):
        if title in relevant:
            return 1.0 / i
    return 0.0


def average_precision(relevant: set[str], retrieved: list[str]) -> float:
    """AP：每个相关结果位置的 Precision 平均值。"""
    if not relevant:
        return 0.0
    hits = 0
    ap = 0.0
    for i, title in enumerate(retrieved, start=1):
        if title in relevant:
            hits += 1
            ap += hits / i
    return ap / len(relevant)


def dcg_at_k(relevant: set[str], retrieved: list[str], k: int) -> float:
    """DCG@K：折损累计增益。"""
    dcg = 0.0
    for i, title in enumerate(retrieved[:k], start=1):
        if title in relevant:
            dcg += 1.0 / math.log2(i + 1)
    return dcg


def ndcg_at_k(relevant: set[str], retrieved: list[str], k: int) -> float:
    """NDCG@K：归一化 DCG。"""
    ideal = min(k, len(relevant))
    ideal_dcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal + 1))
    if ideal_dcg == 0:
        return 0.0
    return dcg_at_k(relevant, retrieved, k) / ideal_dcg


@dataclass
class Metrics:
    """单个用例在单个检索器上的评测结果。"""

    recall_5: float
    recall_10: float
    recall_30: float
    precision_5: float
    precision_10: float
    precision_30: float
    f1_10: float
    hit_5: float
    hit_10: float
    mrr: float
    map: float
    ndcg_10: float
    relevant_count: int
    retrieved_count: int


@dataclass
class CaseResult:
    """单个用例的完整评测结果。"""

    query: str
    case_type: str
    relevant: set[str]
    basic_titles: list[str]
    rag_titles: list[str]
    basic: Metrics
    rag: Metrics


def evaluate_case(movies: list[dict], case: EvalCase) -> CaseResult:
    """对单个用例评测两种检索器。"""
    relevant = build_ground_truth(movies, case)

    # 基础搜索
    basic_results = movie_service.search_movies(movies, case.query)
    basic_titles = [str(m.get("片名", "")) for m in basic_results]

    # RAG 搜索
    rag_results = rag_engine.search_movies(case.query, top_k=30)
    rag_titles = [str(m.get("片名", "")) for m in rag_results]

    return CaseResult(
        query=case.query,
        case_type=case.case_type,
        relevant=relevant,
        basic_titles=basic_titles,
        rag_titles=rag_titles,
        basic=_compute_metrics(relevant, basic_titles),
        rag=_compute_metrics(relevant, rag_titles),
    )


def _dedupe_retrieved(retrieved: list[str]) -> list[str]:
    """按片名去重，保留第一次出现的位置（RAG 可能返回同一电影的不同版本）。"""
    seen: set[str] = set()
    result: list[str] = []
    for title in retrieved:
        if title not in seen:
            seen.add(title)
            result.append(title)
    return result


def _compute_metrics(relevant: set[str], retrieved: list[str]) -> Metrics:
    """根据检索结果列表计算全部指标（结果先去重）。"""
    retrieved = _dedupe_retrieved(retrieved)
    return Metrics(
        recall_5=recall_at_k(relevant, retrieved, 5),
        recall_10=recall_at_k(relevant, retrieved, 10),
        recall_30=recall_at_k(relevant, retrieved, 30),
        precision_5=precision_at_k(relevant, retrieved, 5),
        precision_10=precision_at_k(relevant, retrieved, 10),
        precision_30=precision_at_k(relevant, retrieved, 30),
        f1_10=f1_at_k(relevant, retrieved, 10),
        hit_5=hit_rate_at_k(relevant, retrieved, 5),
        hit_10=hit_rate_at_k(relevant, retrieved, 10),
        mrr=mean_reciprocal_rank(relevant, retrieved),
        map=average_precision(relevant, retrieved),
        ndcg_10=ndcg_at_k(relevant, retrieved, 10),
        relevant_count=len(relevant),
        retrieved_count=len(retrieved),
    )


def average_metrics(results: list[CaseResult], field: str) -> dict[str, float]:
    """对所有用例求某检索器指标的平均值。"""
    keys = [
        "recall_5",
        "recall_10",
        "recall_30",
        "precision_5",
        "precision_10",
        "precision_30",
        "f1_10",
        "hit_5",
        "hit_10",
        "mrr",
        "map",
        "ndcg_10",
    ]
    values = {k: [] for k in keys}
    for r in results:
        metrics = getattr(r, field)
        for k in keys:
            values[k].append(getattr(metrics, k))
    return {k: round(sum(v) / len(v), 4) if v else 0.0 for k, v in values.items()}


def _fmt_set(s: set[str]) -> str:
    """格式化集合用于打印。"""
    if not s:
        return "(无)"
    return ", ".join(sorted(s)[:10]) + (" ..." if len(s) > 10 else "")


def print_report(results: list[CaseResult]) -> None:
    """打印评测报告。"""
    basic_avg = average_metrics(results, "basic")
    rag_avg = average_metrics(results, "rag")

    print("=" * 80)
    print("检索效果评测报告")
    print("=" * 80)
    print(f"用例数: {len(results)}")
    print()

    # 整体平均
    print("整体平均指标")
    print("-" * 80)
    print(f"{'指标':<18} {'基础搜索':>12} {'RAG(TF-IDF)':>14} {'提升':>10}")
    for key in [
        "recall_5",
        "recall_10",
        "recall_30",
        "precision_5",
        "precision_10",
        "precision_30",
        "f1_10",
        "hit_5",
        "hit_10",
        "mrr",
        "map",
        "ndcg_10",
    ]:
        b = basic_avg[key]
        r = rag_avg[key]
        delta = r - b
        print(f"{key:<18} {b:>12.4f} {r:>14.4f} {delta:>+10.4f}")
    print()

    # 逐用例明细
    print("逐用例明细（Recall@10 / Precision@10 / Hit@10 / MRR / MAP / NDCG@10）")
    print("-" * 110)
    print(
        f"{'查询':<16} {'类型':<14} {'相关数':>6} "
        f"{'基础 R@10':>10} {'RAG R@10':>10} "
        f"{'基础 P@10':>10} {'RAG P@10':>10} "
        f"{'基础 H@10':>10} {'RAG H@10':>10} "
        f"{'基础 MRR':>8} {'RAG MRR':>8}"
    )
    for r in results:
        print(
            f"{r.query:<16} {r.case_type:<14} {r.basic.relevant_count:>6} "
            f"{r.basic.recall_10:>10.4f} {r.rag.recall_10:>10.4f} "
            f"{r.basic.precision_10:>10.4f} {r.rag.precision_10:>10.4f} "
            f"{r.basic.hit_10:>10.4f} {r.rag.hit_10:>10.4f} "
            f"{r.basic.mrr:>8.4f} {r.rag.mrr:>8.4f}"
        )
    print()

    # 展示 RAG 表现突出的用例
    print("RAG 相对基础搜索提升最大的 3 个用例（按 Recall@10 提升）")
    print("-" * 80)
    improved = sorted(results, key=lambda r: r.rag.recall_10 - r.basic.recall_10, reverse=True)[:3]
    for r in improved:
        delta = r.rag.recall_10 - r.basic.recall_10
        print(
            f"{r.query} ({r.case_type}): 基础={r.basic.recall_10:.4f}, "
            f"RAG={r.rag.recall_10:.4f}, +{delta:.4f}"
        )
    print()

    # 展示失败的用例
    print("需要关注的用例（RAG Recall@10 = 0）")
    print("-" * 80)
    zero_recall = [r for r in results if r.rag.recall_10 == 0]
    if not zero_recall:
        print("无")
    else:
        for r in zero_recall:
            print(
                f"{r.query} ({r.case_type}) | 相关: {_fmt_set(r.relevant)} | "
                f"RAG 返回: {_fmt_set(set(r.rag_titles[:10]))}"
            )
    print()


def run_evaluation() -> list[CaseResult]:
    """运行完整评测。"""
    movies = movie_service.load_movies(refresh=True)
    # 家庭模式会过滤部分影片，评测时关闭以保证 ground truth 完整
    for m in movies:
        m.setdefault("家庭模式", "")

    results = []
    for case in EVAL_CASES:
        result = evaluate_case(movies, case)
        results.append(result)
    return results


def main() -> int:
    """命令行入口。"""
    try:
        results = run_evaluation()
    except FileNotFoundError as e:
        print(f"数据文件缺失: {e}", file=sys.stderr)
        print(
            "请先运行分析流程：python scripts/refresh_movies.py 或 python pipelines/movie/analyzer/analyze.py",
            file=sys.stderr,
        )
        return 1

    print_report(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
