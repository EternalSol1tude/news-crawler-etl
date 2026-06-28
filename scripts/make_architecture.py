"""Схема архитектуры -> docs/architecture.png.  Запуск: python scripts/make_architecture.py"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent.parent / "docs"
OUT.mkdir(exist_ok=True)

C = {"src": "#5b8c5a", "crawl": "#c84630", "redis": "#a83232", "lake": "#5b8c5a",
     "orch": "#e3b23c", "dwh": "#30638e", "mon": "#5c6672"}

fig, ax = plt.subplots(figsize=(13, 6.2))
ax.set_xlim(0, 16); ax.set_ylim(0, 9.5); ax.axis("off")


def box(x, y, w, h, label, color, fs=10.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                linewidth=0, facecolor=color))
    ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", color="white",
            fontsize=fs, fontweight="bold")
    return (x, y, w, h)


def arrow(p1, p2, color="#333", dashed=False):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=16, lw=1.6,
                                 color=color, linestyle="--" if dashed else "-"))


y, h, w, gap = 4.2, 1.5, 3.0, 0.55
xs = [0.3 + i * (w + gap) for i in range(4)]
labels = [
    ("HN API +\nвеб-страницы", C["src"], 10),
    ("Краулер\n(httpx, robots, retry)", C["crawl"], 9.5),
    ("MinIO\nсырьё (Parquet)", C["lake"], 10),
    ("ClickHouse\nraw → витрины", C["dwh"], 10),
]
boxes = [box(x, y, w, h, lab, col, fs) for x, (lab, col, fs) in zip(xs, labels)]
for a, b in zip(boxes, boxes[1:]):
    arrow((a[0] + a[2], y + h / 2), (b[0], y + h / 2))

# Redis под краулером
redis_b = box(xs[1], 1.5, w, 1.1, "Redis\nfrontier · dedup\nrate-limit · cache", C["redis"], 9)
arrow((boxes[1][0] + w / 2, y), (redis_b[0] + w / 2, redis_b[1] + redis_b[3]), color=C["redis"], dashed=True)

# Airflow сверху
orch = box(xs[1], 7.4, xs[3] + w - xs[1], 1.1,
           "Apache Airflow: discover → crawl → load → marts → dq (инкремент, watermark)",
           C["orch"], 9.5)
for bx in boxes[1:]:
    arrow((bx[0] + bx[2] / 2, orch[1]), (bx[0] + bx[2] / 2, y + h), color=C["orch"], dashed=True)

# мониторинг снизу справа
mon = box(xs[3], 1.6, w, 1.0, "Prometheus +\nGrafana", C["mon"], 9.5)
arrow((boxes[3][0] + w / 2, y), (mon[0] + w / 2, mon[1] + mon[3]), color=C["mon"], dashed=True)

ax.text(8, 9.0, "News Crawler ETL  (CI/CD: GitHub Actions)", ha="center",
        fontsize=14, fontweight="bold", color="#222")
fig.tight_layout(); fig.savefig(OUT / "architecture.png", dpi=140, bbox_inches="tight")
print("ok: docs/architecture.png")
