"""
Экспортёр метрик краулера для Prometheus (:9109/metrics):
  * глубина frontier-очереди, размеры дедуп-сетов, watermark (из Redis);
  * объёмы raw-слоёв, доля успешных страниц, свежесть (из ClickHouse).
"""
import time

import clickhouse_connect
import redis
from prometheus_client import Gauge, start_http_server

import config

g_frontier = Gauge("crawler_frontier_depth", "URL в очереди на обкачку")
g_seen_urls = Gauge("crawler_seen_urls", "Уникальных URL встречено")
g_seen_items = Gauge("crawler_seen_items", "Уникальных HN-итемов встречено")
g_watermark = Gauge("crawler_watermark", "Максимальный обработанный HN item id")
g_items = Gauge("crawler_raw_items_rows", "Строк в raw.hn_items")
g_pages = Gauge("crawler_raw_pages_rows", "Строк в raw.pages")
g_ok = Gauge("crawler_pages_ok_ratio", "Доля успешно скачанных страниц")
g_fresh = Gauge("crawler_freshness_seconds", "now - max(_ingested_at) в raw.hn_items")

SCRAPE = 15


def redis_client():
    return redis.Redis(host=config.REDIS_HOST, port=config.REDIS_PORT, decode_responses=True)


def ch_client():
    return clickhouse_connect.get_client(
        host=config.CLICKHOUSE_HOST, port=config.CLICKHOUSE_HTTP_PORT,
        username=config.CLICKHOUSE_USER, password=config.CLICKHOUSE_PASSWORD,
    )


def _scalar(ch, q, default=0):
    try:
        res = ch.query(q).result_rows
        if res and res[0][0] is not None:
            return res[0][0]
    except Exception as exc:  # noqa: BLE001
        print(f"[exporter] {exc}")
    return default


def main():
    start_http_server(9109)
    print("[exporter] метрики на :9109/metrics", flush=True)
    r = redis_client()
    db = config.CLICKHOUSE_DB
    ch = None
    while True:
        try:
            g_frontier.set(r.llen("frontier"))
            g_seen_urls.set(r.scard("seen:urls"))
            g_seen_items.set(r.scard("seen:items"))
            g_watermark.set(int(r.get("hn:watermark") or 0))
        except Exception as exc:  # noqa: BLE001
            print(f"[exporter] redis: {exc}")
        if ch is None:
            try:
                ch = ch_client()
            except Exception:  # noqa: BLE001
                time.sleep(SCRAPE)
                continue
        g_items.set(_scalar(ch, f"SELECT count() FROM {db}.hn_items"))
        g_pages.set(_scalar(ch, f"SELECT count() FROM {db}.pages"))
        g_ok.set(_scalar(ch, f"SELECT avg(ok) FROM {db}.pages"))
        g_fresh.set(_scalar(
            ch,
            f"SELECT dateDiff('second', max(parseDateTimeBestEffortOrNull(_ingested_at)), now()) "
            f"FROM {db}.hn_items",
        ))
        time.sleep(SCRAPE)


if __name__ == "__main__":
    main()
