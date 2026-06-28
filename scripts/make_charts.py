"""
Графики результатов для README (docs/): из витрин ClickHouse.
Запуск:  python scripts/make_charts.py   (нужны matplotlib + pandas)
"""
import io
import os
import urllib.request
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

CH = os.getenv("CLICKHOUSE_HTTP_URL", "http://localhost:8125")
OUT = Path(__file__).resolve().parent.parent / "docs"
OUT.mkdir(exist_ok=True)

plt.rcParams.update({"figure.dpi": 130, "font.size": 10, "axes.grid": True,
                     "grid.alpha": 0.3, "axes.spines.top": False, "axes.spines.right": False})


def q(sql: str) -> pd.DataFrame:
    req = urllib.request.Request(CH, data=(sql + " FORMAT CSVWithNames").encode(), method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return pd.read_csv(io.BytesIO(r.read()))


def chart_top_domains():
    df = q("SELECT domain, n_stories FROM analytics.mart_top_domains "
           "ORDER BY n_stories DESC LIMIT 15")
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(df["domain"], df["n_stories"], color="#c84630")
    ax.invert_yaxis()
    ax.set_xlabel("число историй на HN")
    ax.set_title("Топ источников (доменов) на HackerNews")
    fig.tight_layout(); fig.savefig(OUT / "top_domains.png"); plt.close(fig)
    print("ok: docs/top_domains.png")


def chart_hourly_activity():
    df = q("SELECT hour_of_day, n_stories, avg_score FROM analytics.mart_hourly_activity "
           "ORDER BY hour_of_day")
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(df["hour_of_day"], df["n_stories"], color="#30638e")
    ax.set_xlabel("час публикации (UTC)"); ax.set_ylabel("число историй")
    ax.set_title("Активность HackerNews по часам")
    fig.tight_layout(); fig.savefig(OUT / "hourly_activity.png"); plt.close(fig)
    print("ok: docs/hourly_activity.png")


def chart_crawl_quality():
    df = q("SELECT domain, n_pages, ok_ratio FROM analytics.mart_crawl_quality "
           "ORDER BY n_pages DESC LIMIT 12")
    fig, ax = plt.subplots(figsize=(8, 5))
    colors = ["#27ae60" if r >= 0.8 else "#e67e22" if r >= 0.5 else "#c0392b"
              for r in df["ok_ratio"]]
    ax.barh(df["domain"], df["ok_ratio"], color=colors)
    ax.invert_yaxis(); ax.set_xlim(0, 1)
    ax.set_xlabel("доля успешно скачанных страниц (ok_ratio)")
    ax.set_title("Качество краулинга по доменам (топ по объёму)")
    for y, v in enumerate(df["ok_ratio"]):
        ax.text(v, y, f" {v:.2f}", va="center", fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / "crawl_quality.png"); plt.close(fig)
    print("ok: docs/crawl_quality.png")


if __name__ == "__main__":
    chart_top_domains()
    chart_hourly_activity()
    chart_crawl_quality()
