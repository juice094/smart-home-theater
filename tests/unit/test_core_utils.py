"""
core/utils.py 单元测试
"""

from core.utils import escape_html, escape_js, format_number, truncate


def test_truncate_short():
    assert truncate("hello", 10) == "hello"


def test_truncate_long():
    text = "a" * 100
    assert truncate(text, 10) == "a" * 10 + "…"


def test_truncate_none():
    assert truncate(None, 10) == ""


def test_format_number():
    assert format_number(1234567) == "1,234,567"


def test_format_number_invalid():
    assert format_number("abc") == "abc"


def test_escape_html():
    assert (
        escape_html("<script>alert('x')</script>")
        == "&lt;script&gt;alert(&#x27;x&#x27;)&lt;/script&gt;"
    )


def test_escape_js():
    assert escape_js('a"b\\c') == 'a\\"b\\\\c'
