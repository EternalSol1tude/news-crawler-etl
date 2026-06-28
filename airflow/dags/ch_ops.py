"""
Операции ClickHouse для DAG (не DAG-файл):
  * load_raw   — читает Parquet из MinIO через s3() в raw-таблицы (идемпотентно
                 за счёт ReplacingMergeTree);
  * build_marts — пересобирает витрины (TRUNCATE + INSERT SELECT);
  * dq_checks  — контракты данных; при нарушении бросает исключение.
"""
import os

import clickhouse_connect

DB = os.getenv("CLICKHOUSE_DB", "analytics")
ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
BUCKET = os.getenv("MINIO_BUCKET", "lake")
MK = os.getenv("MINIO_ROOT_USER", "minioadmin")
MS = os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")


def ch():
    return clickhouse_connect.get_client(
        host=os.getenv("CLICKHOUSE_HOST", "clickhouse"),
        port=int(os.getenv("CLICKHOUSE_HTTP_PORT", "8123")),
        username=os.getenv("CLICKHOUSE_USER", "default"),
        password=os.getenv("CLICKHOUSE_PASSWORD", ""),
    )


def _s3(dataset: str) -> str:
    return f"{ENDPOINT}/{BUCKET}/raw/{dataset}/dt=*/*.parquet"


def load_raw():
    c = ch()
    c.command(f"""
        INSERT INTO {DB}.hn_items
        SELECT id, type, by, time, title, url, url_norm, domain, score, descendants,
               _ingested_at, _path AS _source_file
        FROM s3('{_s3('hn_items')}', '{MK}', '{MS}', 'Parquet')
    """)
    c.command(f"""
        INSERT INTO {DB}.pages
        SELECT url, domain, fetched_at, status, ok, page_title, description,
               text_length, content_length, error, _path AS _source_file
        FROM s3('{_s3('pages')}', '{MK}', '{MS}', 'Parquet')
    """)
    items = c.query(f"SELECT count() FROM {DB}.hn_items FINAL").result_rows[0][0]
    pages = c.query(f"SELECT count() FROM {DB}.pages FINAL").result_rows[0][0]
    print(f"[load_raw] hn_items={items}, pages={pages}")


def build_marts():
    c = ch()
    c.command(f"TRUNCATE TABLE {DB}.mart_top_domains")
    c.command(f"""
        INSERT INTO {DB}.mart_top_domains
        SELECT domain, count() AS n_stories, round(avg(score), 2) AS avg_score,
               sum(score) AS total_score
        FROM {DB}.hn_items FINAL
        WHERE domain != '' GROUP BY domain
    """)
    c.command(f"TRUNCATE TABLE {DB}.mart_hourly_activity")
    c.command(f"""
        INSERT INTO {DB}.mart_hourly_activity
        SELECT toHour(toDateTime(time)) AS hour_of_day, count() AS n_stories,
               round(avg(score), 2) AS avg_score
        FROM {DB}.hn_items FINAL
        WHERE type = 'story' GROUP BY hour_of_day
    """)
    c.command(f"TRUNCATE TABLE {DB}.mart_crawl_quality")
    c.command(f"""
        INSERT INTO {DB}.mart_crawl_quality
        SELECT domain, count() AS n_pages, round(avg(ok), 3) AS ok_ratio,
               round(avg(text_length), 0) AS avg_text_length
        FROM {DB}.pages FINAL
        WHERE domain != '' GROUP BY domain
    """)
    print("[build_marts] витрины пересобраны")


def dq_checks():
    c = ch()
    failures = []

    def check(name, ok, detail=""):
        print(f"[dq] {'OK' if ok else 'FAIL'}: {name} {detail}")
        if not ok:
            failures.append(name)

    items = c.query(f"SELECT count() FROM {DB}.hn_items FINAL").result_rows[0][0]
    check("hn_items.not_empty", items > 0, f"({items})")
    bad_id = c.query(f"SELECT count() FROM {DB}.hn_items FINAL WHERE id <= 0").result_rows[0][0]
    check("hn_items.id_positive", bad_id == 0, f"(нарушений: {bad_id})")
    bad_ok = c.query(f"SELECT count() FROM {DB}.pages FINAL WHERE ok NOT IN (0,1)").result_rows[0][0]
    check("pages.ok_boolean", bad_ok == 0, f"(нарушений: {bad_ok})")
    dom = c.query(f"SELECT count() FROM {DB}.mart_top_domains").result_rows[0][0]
    check("mart_top_domains.not_empty", dom > 0, f"({dom})")

    if failures:
        raise ValueError(f"DQ провалено: {failures}")
    print("[dq] все проверки пройдены")
