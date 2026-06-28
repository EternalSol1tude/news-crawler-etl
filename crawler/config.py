"""Конфигурация из окружения (общая для всех модулей краулера)."""
import os

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "http://minio:9000")
MINIO_USER = os.getenv("MINIO_ROOT_USER", "minioadmin")
MINIO_PASSWORD = os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "lake")

CLICKHOUSE_HOST = os.getenv("CLICKHOUSE_HOST", "clickhouse")
CLICKHOUSE_HTTP_PORT = int(os.getenv("CLICKHOUSE_HTTP_PORT", "8123"))
CLICKHOUSE_USER = os.getenv("CLICKHOUSE_USER", "default")
CLICKHOUSE_PASSWORD = os.getenv("CLICKHOUSE_PASSWORD", "")
CLICKHOUSE_DB = os.getenv("CLICKHOUSE_DB", "analytics")

HN_DISCOVER_LIMIT = int(os.getenv("HN_DISCOVER_LIMIT", "300"))
CRAWL_BATCH_LIMIT = int(os.getenv("CRAWL_BATCH_LIMIT", "200"))
CRAWL_PER_DOMAIN_DELAY = float(os.getenv("CRAWL_PER_DOMAIN_DELAY", "1.0"))
CRAWL_TIMEOUT = float(os.getenv("CRAWL_TIMEOUT", "10"))
CRAWL_USER_AGENT = os.getenv("CRAWL_USER_AGENT", "news-crawler-portfolio/1.0")

HN_API = "https://hacker-news.firebaseio.com/v0"
