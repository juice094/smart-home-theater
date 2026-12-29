"""
数据补全服务单元测试
覆盖 enrichment_service 的状态查询、analyze 触发、单部补全参数校验。
"""


from web.services import enrichment as enrichment_service
from web.services import movies as movie_service


def test_refresh_status_no_task():
    st = enrichment_service.get_refresh_status()
    assert st["running"] is False
    assert "message" in st


def test_trigger_analyze():
    result = enrichment_service.trigger_analyze()
    assert result["ok"] is True
    # 分析后 web 缓存应被清空
    assert movie_service.loader._movies_cache is None


def test_enrich_single_movie_not_found():
    result = enrichment_service.enrich_single_movie(title="__这部电影肯定不存在__")
    assert result["ok"] is False
    assert "未找到" in result["error"]


def test_enrich_single_movie_no_subject_id(client):
    # 构造一个无详情URL的记录（正常情况下不该出现）
    result = enrichment_service.enrich_single_movie(title="")
    assert result["ok"] is False
