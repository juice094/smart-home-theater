"""
Pytest 共享 fixtures
"""

import sys
from pathlib import Path

# 确保项目根目录在 PYTHONPATH
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import pytest


@pytest.fixture
def client(tmp_path, monkeypatch):
    """返回已配置好的 Flask 测试客户端，使用临时 SQLite 数据库。"""
    from web import app as web_app

    # 将数据库指向临时文件，避免污染生产数据
    db_path = tmp_path / "test_movies.db"
    monkeypatch.setattr("core.config.DB_PATH", db_path)
    monkeypatch.setattr("web.services.db.app_config.DB_PATH", db_path)

    web_app.app.config["TESTING"] = True
    with web_app.app.app_context():
        from web.services import db as db_service

        db_service.init_db()
        with web_app.app.test_client() as c:
            yield c


@pytest.fixture
def sample_tvbox_config():
    """返回一个最小可用的 TVBox JSON 配置文本。"""
    return """{
        "sites": [
            {"key": "test", "name": "测试源", "api": "http://example.com/api.php/provide/vod/", "type": 1, "searchable": 1}
        ],
        "parses": [
            {"name": "test_parse", "type": 1, "url": "http://example.com/parse/?url="}
        ]
    }"""


@pytest.fixture
def temp_tvbox_config(tmp_path):
    """返回一个临时 TVBox 配置文件路径。"""
    cfg = tmp_path / "tvbox_config.json"
    cfg.write_text(
        """{
        "sites": [
            {"key": "demo", "name": "演示源", "api": "http://demo.com/api.php/provide/vod/", "type": 1, "searchable": 1}
        ],
        "parses": []
    }""",
        encoding="utf-8",
    )
    return cfg
