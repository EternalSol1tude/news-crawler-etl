"""Клиент HackerNews API (публичный, без ключей) с ретраями."""
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

import config

_client = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(
            timeout=config.CRAWL_TIMEOUT,
            headers={"User-Agent": config.CRAWL_USER_AGENT},
        )
    return _client


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=0.5, max=5))
def _get_json(path: str):
    resp = client().get(f"{config.HN_API}/{path}.json")
    resp.raise_for_status()
    return resp.json()


def story_ids() -> list[int]:
    """Свежие + топовые истории (объединение, с сохранением порядка)."""
    ids: list[int] = []
    seen = set()
    for feed in ("newstories", "topstories"):
        for i in (_get_json(feed) or []):
            if i not in seen:
                seen.add(i)
                ids.append(i)
    return ids


def get_item(item_id: int) -> dict | None:
    try:
        return _get_json(f"item/{item_id}")
    except Exception as exc:  # noqa: BLE001
        print(f"[hn] item {item_id} failed: {exc}")
        return None
