# News Crawler ETL

Инкрементальный **веб-краулер** и ETL-пайплайн: собирает истории HackerNews и
краулит связанные веб-страницы, складывает сырьё в озеро (MinIO/Parquet),
строит витрины в ClickHouse. С оркестрацией в Airflow, мониторингом
Prometheus/Grafana, unit-тестами и CI/CD.

Третий проект в серии — про загрузку данных из внешнего веба, в дополнение к
стриминговой платформе и Spark-батчу.

**Стек:** Python (httpx) · Redis · MinIO · Airflow · ClickHouse · Prometheus +
Grafana · GitHub Actions · Docker Compose.

---

## Источник данных

- **HackerNews API** (публичный, без ключей) — свежие и топовые истории и их
  метаданные (заголовок, ссылка, score, автор, время).
- **Веб-краулинг** связанных страниц: краулер скачивает HTML и извлекает домен,
  заголовок, meta-description, объём текста. Соблюдаются `robots.txt`,
  per-domain rate-limit, таймауты и ретраи.

## Архитектура

![Архитектура](docs/architecture.png)

**Роль Redis** — состояние краулера, а не просто кеш:

| Ключ | Назначение |
|------|-----------|
| `frontier` | очередь URL на обкачку |
| `seen:urls`, `seen:items` | дедупликация |
| `rl:<domain>` | rate-limit по домену |
| `robots:<domain>` | кеш robots.txt |
| `hn:watermark` | отметка инкремента |

**Инкрементальность:** за прогон берём только новые HN-итемы (по watermark и
дедупу в Redis).

**Идемпотентность:** raw-таблицы на `ReplacingMergeTree` — повторная загрузка тех
же `id`/`url` не создаёт дубли.

## Конвейер (Airflow DAG `crawler_pipeline`, ежечасно)

```
discover → crawl → load_raw → build_marts → dq_checks
```
- **discover** — новые истории из HN API → сырьё `hn_items` + URL во frontier;
- **crawl** — веб-краулер обкачивает страницы из frontier (robots/rate-limit);
- **load_raw** — Parquet из MinIO → ClickHouse через `s3()` (идемпотентно);
- **build_marts** — пересборка витрин;
- **dq_checks** — контракты данных; падение останавливает пайплайн.

## Витрины

| Витрина | Содержание |
|---------|-----------|
| `mart_top_domains` | топ источников (доменов) по числу историй и среднему score |
| `mart_hourly_activity` | активность HN по часам публикации |
| `mart_crawl_quality` | качество краулинга по доменам (доля успешных страниц) |

## Результаты

![Топ доменов](docs/top_domains.png)

![Активность по часам](docs/hourly_activity.png)

![Качество краулинга](docs/crawl_quality.png)

Графики воспроизводимы: `python scripts/make_charts.py`.

## Запуск

Нужен Docker Desktop.

```bash
cp .env.example .env
docker compose up -d --build
```

| Сервис | URL | Логин |
|--------|-----|-------|
| Airflow | http://localhost:8082 | admin / admin |
| Grafana | http://localhost:3002 | admin / admin |
| MinIO | http://localhost:9101 | minioadmin / minioadmin |
| ClickHouse | http://localhost:8125 | default / (пусто) |

Включить DAG `crawler_pipeline` в Airflow (или дождаться ежечасного запуска).
Дашборд Grafana «News Crawler — здоровье» подключается автоматически.

## Тесты и CI/CD

- **Unit-тесты** (pytest) на чистые функции парсинга/нормализации URL:
  `pytest crawler/tests`.
- **GitHub Actions** (`.github/workflows/ci.yml`): `ruff` линт → `pytest` →
  сборка и публикация docker-образа краулера в **GHCR**
  (`ghcr.io/<owner>/news-crawler`, теги `sha` и `latest`). На PR — только сборка,
  на `main` — пуш в реестр.

## Структура репозитория

```
crawler/          краулер: hn_client, crawl (robots/rate-limit), parsing,
                  redis_state, storage (MinIO), discover, exporter + tests/
airflow/dags/     crawler_pipeline (DAG) + ch_ops (load/marts/dq)
clickhouse/init/  DDL raw-таблиц и витрин
prometheus/, grafana/   мониторинг (provisioning)
scripts/          make_charts, make_architecture
.github/workflows/ ci.yml
docker-compose.yml
```

## Остановка

```bash
docker compose stop
docker compose down -v   # + удалить данные (Redis/MinIO/ClickHouse)
```
