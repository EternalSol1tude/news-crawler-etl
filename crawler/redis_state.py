"""
Состояние краулера в Redis:
  * frontier        — очередь URL на обкачку (list)
  * seen:urls       — дедуп URL (set)
  * seen:items      — дедуп HN-итемов (set)
  * hn:watermark    — максимальный обработанный HN item id (инкрементальность)
  * rl:<domain>     — per-domain rate-limit (ключ с TTL = вежливая пауза)
  * robots:<domain> — кеш robots.txt (с TTL)
"""
import math

import redis

import config

FRONTIER = "frontier"
SEEN_URLS = "seen:urls"
SEEN_ITEMS = "seen:items"
WATERMARK = "hn:watermark"

_client = None


def client() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis(
            host=config.REDIS_HOST, port=config.REDIS_PORT,
            decode_responses=True,
        )
    return _client


# --- frontier + дедуп URL ---------------------------------------------------
def enqueue_url(url: str) -> bool:
    """Кладёт URL в очередь, если он ещё не встречался. True — добавлен."""
    r = client()
    if r.sadd(SEEN_URLS, url) == 0:
        return False
    r.rpush(FRONTIER, url)
    return True


def pop_url() -> str | None:
    return client().lpop(FRONTIER)


def requeue_url(url: str) -> None:
    client().rpush(FRONTIER, url)


def frontier_len() -> int:
    return client().llen(FRONTIER)


def seen_urls_count() -> int:
    return client().scard(SEEN_URLS)


# --- дедуп HN-итемов + watermark -------------------------------------------
def item_is_new(item_id: int) -> bool:
    return client().sadd(SEEN_ITEMS, item_id) == 1


def get_watermark() -> int:
    v = client().get(WATERMARK)
    return int(v) if v else 0


def set_watermark(item_id: int) -> None:
    client().set(WATERMARK, int(item_id))


# --- вежливость: per-domain rate-limit -------------------------------------
def domain_ready(domain: str, delay: float) -> bool:
    """True, если к домену можно обращаться (ставит «замок» на delay секунд)."""
    ttl = max(1, math.ceil(delay))
    return bool(client().set(f"rl:{domain}", "1", nx=True, ex=ttl))


# --- кеш robots.txt ---------------------------------------------------------
def get_robots(domain: str) -> str | None:
    return client().get(f"robots:{domain}")


def set_robots(domain: str, body: str, ttl: int = 3600) -> None:
    client().set(f"robots:{domain}", body, ex=ttl)
