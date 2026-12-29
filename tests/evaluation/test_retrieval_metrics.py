"""
检索指标回归测试
================
对 scripts.evaluation.eval_retrieval 中的评测结果做阈值断言，防止后续改动导致召回率显著下降。

运行：python -m pytest tests/evaluation/test_retrieval_metrics.py -v
"""

import sys
from pathlib import Path

# 兼容直接从测试目录运行
ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

import pytest

from scripts.evaluation.eval_retrieval import average_metrics, run_evaluation


@pytest.fixture(scope="module")
def eval_results():
    """运行完整检索评测，结果在所有测试中复用。"""
    return run_evaluation()


def test_rag_recall_at_10_above_baseline(eval_results):
    """RAG Recall@10 应高于基础搜索。"""
    basic_avg = average_metrics(eval_results, "basic")
    rag_avg = average_metrics(eval_results, "rag")
    assert rag_avg["recall_10"] > basic_avg["recall_10"]


def test_rag_hit_rate_at_10(eval_results):
    """RAG Hit@10 应达到一定水平。"""
    rag_avg = average_metrics(eval_results, "rag")
    assert rag_avg["hit_10"] >= 0.75


def test_rag_mean_reciprocal_rank(eval_results):
    """RAG MRR 不应过低。"""
    rag_avg = average_metrics(eval_results, "rag")
    assert rag_avg["mrr"] >= 0.35


def test_rag_mean_average_precision(eval_results):
    """RAG MAP 应达到一定水平。"""
    rag_avg = average_metrics(eval_results, "rag")
    assert rag_avg["map"] >= 0.30


def test_rag_ndcg_at_10(eval_results):
    """RAG NDCG@10 应达到一定水平。"""
    rag_avg = average_metrics(eval_results, "rag")
    assert rag_avg["ndcg_10"] >= 0.35


def test_no_zero_recall_director_queries(eval_results):
    """导演类查询的 RAG Recall@10 不应为 0。"""
    for r in eval_results:
        if r.case_type == "director":
            assert r.rag.recall_10 > 0, f"导演查询 '{r.query}' 召回为 0"


def test_title_contains_queries_have_high_hit_rate(eval_results):
    """片名子串查询的 RAG Hit@10 应接近 1.0。"""
    for r in eval_results:
        if r.case_type == "title_contains":
            assert r.rag.hit_10 >= 0.8, f"片名查询 '{r.query}' Hit@10 过低: {r.rag.hit_10}"
