"""Тесты чистых функций парсинга/нормализации (без сети)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from parsing import extract_domain, normalize_url, parse_html  # noqa: E402


def test_normalize_strips_www_and_scheme_case():
    assert normalize_url("HTTPS://WWW.Example.com/Path/") == "https://example.com/Path"


def test_normalize_drops_tracking_params():
    url = "https://example.com/a?utm_source=x&id=5&fbclid=abc"
    assert normalize_url(url) == "https://example.com/a?id=5"


def test_normalize_empty():
    assert normalize_url("") == ""


def test_extract_domain():
    assert extract_domain("https://www.nytimes.com/2024/article") == "nytimes.com"
    assert extract_domain("http://sub.example.org:8080/x") == "sub.example.org"


def test_parse_html_extracts_title_and_text():
    html = """
    <html><head><title>  Hello World  </title>
    <meta name="description" content="A test page"></head>
    <body><script>var x=1;</script><p>Some visible text here</p></body></html>
    """
    out = parse_html(html)
    assert out["page_title"] == "Hello World"
    assert out["description"] == "A test page"
    assert out["text_length"] > 0
    assert "var x" not in str(out)  # script вырезан


def test_parse_html_empty_safe():
    out = parse_html("")
    assert out["page_title"] == ""
    assert out["text_length"] == 0
