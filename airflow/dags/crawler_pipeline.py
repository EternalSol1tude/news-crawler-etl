"""
DAG: crawler_pipeline — ежечасный инкрементальный краул HackerNews + веб-страниц.

  discover  -> тянет новые HN-истории, кладёт сырьё, ставит URL в frontier (Redis)
  crawl     -> веб-краулер обкачивает страницы из frontier (robots/rate-limit)
  load_raw  -> Parquet из MinIO -> ClickHouse (s3(), идемпотентно)
  build_marts -> витрины (top-домены, активность по часам, качество краула)
  dq_checks -> контракты данных; падение -> стоп пайплайна

Инкрементальность держится на Redis: дедуп итемов/URL + watermark.
discover/crawl выполняются как python из /opt/crawler (PYTHONPATH задан в образе).
"""
from __future__ import annotations

import pendulum
from airflow.models.dag import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

from ch_ops import build_marts, dq_checks, load_raw

CRAWLER = "/opt/crawler"

with DAG(
    dag_id="crawler_pipeline",
    description="HackerNews + web crawler -> MinIO -> ClickHouse",
    start_date=pendulum.datetime(2026, 6, 1, tz="UTC"),
    schedule="@hourly",
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": pendulum.duration(minutes=2)},
    tags=["crawler", "etl", "hackernews"],
) as dag:

    discover = BashOperator(
        task_id="discover",
        bash_command=f"python {CRAWLER}/discover.py",
    )
    crawl = BashOperator(
        task_id="crawl",
        bash_command=f"python {CRAWLER}/crawl.py",
    )
    load = PythonOperator(task_id="load_raw", python_callable=load_raw)
    marts = PythonOperator(task_id="build_marts", python_callable=build_marts)
    dq = PythonOperator(task_id="dq_checks", python_callable=dq_checks)

    discover >> crawl >> load >> marts >> dq
