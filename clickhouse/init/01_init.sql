CREATE DATABASE IF NOT EXISTS analytics;

-- RAW: наполняется из озера через s3(). ReplacingMergeTree -> повторная
-- загрузка одних и тех же id/url не плодит дубли (идемпотентность).

CREATE TABLE IF NOT EXISTS analytics.hn_items
(
    id           Int64,
    type         String,
    by           String,
    time         Int64,
    title        String,
    url          String,
    url_norm     String,
    domain       String,
    score        Int32,
    descendants  Int32,
    _ingested_at String,
    _source_file String
) ENGINE = ReplacingMergeTree ORDER BY id;

CREATE TABLE IF NOT EXISTS analytics.pages
(
    url            String,
    domain         String,
    fetched_at     String,
    status         Int32,
    ok             UInt8,
    page_title     String,
    description    String,
    text_length    Int64,
    content_length Int64,
    error          String,
    _source_file   String
) ENGINE = ReplacingMergeTree ORDER BY url;

-- ВИТРИНЫ: наполняет DAG (TRUNCATE + INSERT SELECT).

CREATE TABLE IF NOT EXISTS analytics.mart_top_domains
(
    domain     String,
    n_stories  UInt64,
    avg_score  Float64,
    total_score Int64
) ENGINE = MergeTree ORDER BY domain;

CREATE TABLE IF NOT EXISTS analytics.mart_hourly_activity
(
    hour_of_day UInt8,
    n_stories   UInt64,
    avg_score   Float64
) ENGINE = MergeTree ORDER BY hour_of_day;

CREATE TABLE IF NOT EXISTS analytics.mart_crawl_quality
(
    domain          String,
    n_pages         UInt64,
    ok_ratio        Float64,
    avg_text_length Float64
) ENGINE = MergeTree ORDER BY domain;
