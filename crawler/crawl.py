"""
Этап crawl: реальный веб-краулер. Берёт URL из frontier-очереди Redis и
скачивает HTML страниц, соблюдая вежливость:
  * robots.txt (кешируется в Redis, проверяется RobotFileParser);
  * per-domain rate-limit (Redis-замок на CRAWL_PER_DOMAIN_DELAY);
  * таймауты и ретраи на временные ошибки.
Распарсенные страницы пишутся в озеро (raw/pages). Запуск:  python crawl.py
"""
from datetime import datetime, timezone
from urllib.robotparser import RobotFileParser

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

import config
import redis_state as rs
import storage
from parsing import extract_domain, parse_html

_client = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(
            timeout=config.CRAWL_TIMEOUT,
            headers={"User-Agent": config.CRAWL_USER_AGENT},
            follow_redirects=True,
        )
    return _client


def robots_allowed(url: str, domain: str) -> bool:
    body = rs.get_robots(domain)
    if body is None:
        body = ""
        for scheme in ("https", "http"):
            try:
                r = client().get(f"{scheme}://{domain}/robots.txt")
                if r.status_code == 200:
                    body = r.text
                    break
            except Exception:  # noqa: BLE001
                continue
        rs.set_robots(domain, body)
    rp = RobotFileParser()
    rp.parse(body.splitlines())
    return rp.can_fetch(config.CRAWL_USER_AGENT, url)


@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=0.5, max=4))
def _fetch(url: str) -> httpx.Response:
    return client().get(url)


def _crawl_one(url: str) -> dict:
    domain = extract_domain(url)
    now = datetime.now(timezone.utc).isoformat()
    base = {"url": url, "domain": domain, "fetched_at": now,
            "status": 0, "ok": 0, "page_title": "", "description": "",
            "text_length": 0, "content_length": 0, "error": ""}
    if not robots_allowed(url, domain):
        base["error"] = "disallowed_by_robots"
        return base
    try:
        resp = _fetch(url)
        base["status"] = resp.status_code
        base["content_length"] = len(resp.content)
        if resp.status_code == 200 and "html" in resp.headers.get("content-type", ""):
            base.update(parse_html(resp.text))
            base["ok"] = 1
        else:
            base["error"] = f"http_{resp.status_code}"
    except Exception as exc:  # noqa: BLE001
        base["error"] = type(exc).__name__
    return base


def main():
    limit = config.CRAWL_BATCH_LIMIT
    records, processed, skipped = [], 0, 0
    while processed < limit:
        url = rs.pop_url()
        if url is None:
            break
        processed += 1
        domain = extract_domain(url)
        # вежливость: если к домену рано — вернём URL в очередь на следующий раз
        if not rs.domain_ready(domain, config.CRAWL_PER_DOMAIN_DELAY):
            rs.requeue_url(url)
            skipped += 1
            continue
        records.append(_crawl_one(url))

    storage.write_records("pages", records)
    ok = sum(r["ok"] for r in records)
    print(f"[crawl] обработано {processed}, скачано {len(records)} "
          f"(ok={ok}), отложено по rate-limit {skipped}, "
          f"frontier осталось {rs.frontier_len()}")


if __name__ == "__main__":
    main()
