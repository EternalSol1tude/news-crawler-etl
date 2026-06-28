"""
Этап discover: забрать новые HN-истории, записать сырьё (hn_items) в озеро и
поставить внешние ссылки в frontier-очередь Redis на обкачку.

Инкрементальность: дедуп по Redis-сету seen:items + watermark (max item id).
Запуск:  python discover.py
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import config
import hn_client
import redis_state as rs
import storage
from parsing import extract_domain, normalize_url


def _to_record(item: dict) -> dict:
    url = item.get("url") or ""
    return {
        "id": int(item["id"]),
        "type": item.get("type") or "",
        "by": item.get("by") or "",
        "time": int(item.get("time") or 0),
        "title": (item.get("title") or "")[:1000],
        "url": url,
        "url_norm": normalize_url(url),
        "domain": extract_domain(url) if url else "",
        "score": int(item.get("score") or 0),
        "descendants": int(item.get("descendants") or 0),
        "_ingested_at": datetime.now(timezone.utc).isoformat(),
    }


def main():
    ids = hn_client.story_ids()
    # берём только не виденные ранее, не больше лимита
    fresh = [i for i in ids if rs.item_is_new(i)][: config.HN_DISCOVER_LIMIT]
    print(f"[discover] кандидатов: {len(ids)}, новых к загрузке: {len(fresh)}")
    if not fresh:
        return

    with ThreadPoolExecutor(max_workers=16) as pool:
        items = [it for it in pool.map(hn_client.get_item, fresh) if it]

    records, enqueued = [], 0
    for it in items:
        rec = _to_record(it)
        records.append(rec)
        if rec["url_norm"] and rs.enqueue_url(rec["url_norm"]):
            enqueued += 1

    storage.write_records("hn_items", records)
    if records:
        rs.set_watermark(max(r["id"] for r in records))
    print(f"[discover] записано items: {len(records)}, в очередь URL: {enqueued}, "
          f"frontier теперь: {rs.frontier_len()}")


if __name__ == "__main__":
    main()
