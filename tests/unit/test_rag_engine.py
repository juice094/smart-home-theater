"""
web/rag_engine.py 单元测试
"""

from web.rag_engine import _tfidf_tokenizer


def test_tfidf_tokenizer_sliding_window_chinese():
    """中文应生成 2-4 字滑动窗口。"""
    tokens = _tfidf_tokenizer("诺兰的电影")
    assert "诺兰" in tokens
    assert "电影" in tokens
    assert "诺兰的电" in tokens
    assert "兰的电影" in tokens


def test_tfidf_tokenizer_four_char_window():
    """4 字短语应包含完整的 4 字窗口。"""
    tokens = _tfidf_tokenizer("诺兰电影")
    assert "诺兰电影" in tokens
    assert "诺兰" in tokens
    assert "电影" in tokens


def test_tfidf_tokenizer_english():
    """英文保留 2 字符以上单词。"""
    tokens = _tfidf_tokenizer("Christopher Nolan")
    assert "Christopher" in tokens
    assert "Nolan" in tokens


def test_tfidf_tokenizer_mixed():
    """中英混合应同时生成中文窗口与英文单词。"""
    tokens = _tfidf_tokenizer("星际穿越 Interstellar")
    assert "星际" in tokens
    assert "穿越" in tokens
    assert "星际穿越" in tokens
    assert "Interstellar" in tokens


def test_tfidf_tokenizer_single_char_ignored():
    """单字与单字母不应被当作 token。"""
    tokens = _tfidf_tokenizer("我 a")
    assert "我" not in tokens
    assert "a" not in tokens
