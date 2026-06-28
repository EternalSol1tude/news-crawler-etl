"""
Чистые функции парсинга/нормализации — без сетевых вызовов, легко тестируются.
"""
from urllib.parse import urlsplit, urlunsplit

from selectolax.parser import HTMLParser

# хвостовые трекинговые параметры, которые не влияют на контент
_TRACKING_PREFIXES = ("utm_", "fbclid", "gclid", "yclid", "ref", "ref_src")


def normalize_url(url: str) -> str:
    """Канонизирует URL для дедупа: схема/хост в нижнем регистре, без якоря,
    без трекинговых query-параметров, без хвостового слэша."""
    if not url:
        return ""
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower() or "https"
    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    query = "&".join(
        q for q in parts.query.split("&")
        if q and not any(q.lower().startswith(p) for p in _TRACKING_PREFIXES)
    )
    path = parts.path.rstrip("/")
    return urlunsplit((scheme, netloc, path, query, ""))


def extract_domain(url: str) -> str:
    """Возвращает домен без www (для группировок по источникам)."""
    netloc = urlsplit(url).netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc.split(":")[0]


def parse_html(html: str) -> dict:
    """Извлекает из HTML заголовок, meta-description и длину видимого текста."""
    tree = HTMLParser(html or "")
    title = ""
    if tree.css_first("title"):
        title = (tree.css_first("title").text() or "").strip()

    description = ""
    meta = tree.css_first('meta[name="description"]') or tree.css_first('meta[property="og:description"]')
    if meta:
        description = (meta.attributes.get("content") or "").strip()

    for tag in tree.css("script, style, noscript"):
        tag.decompose()
    body = tree.body
    text = body.text(separator=" ", strip=True) if body else ""

    return {
        "page_title": title[:1000],
        "description": description[:2000],
        "text_length": len(text),
    }
