"""Rapor ve sunum şekilleri: kayıtlı sonuç dosyalarından üretilir.

uv run --locked python teslim/kaynak/sekiller.py
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "teslim" / "sekil"
BLUE, GRAY, TEXT, TEXT2 = "#257de0", "#9c9c9c", "#191919", "#666666"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#cccccc"})


def accuracy_chart() -> None:
    data = json.loads((ROOT / "experiments/results/v3-test.json").read_text(encoding="utf-8"))
    rows = []
    for key, value in data["accuracy"].items():
        rows.append((key, value["estimate"], value["low"], value["high"]))
    names = {
        "v3 kademe": "v3 Akıllı Çözücü (kademeli)",
        "v3 aşama 1 oylama (3)": "v3 aşama 1: 3 çözüm oylaması",
        "v3 aşama 1 tek": "v3 aşama 1: tek çözüm (gpt-oss:20b)",
    }
    rows.sort(key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(7.5, 3.8), dpi=200)
    for i, (key, acc, lo, hi) in enumerate(rows):
        color = BLUE if key.startswith("v3") else GRAY
        label = names.get(key, key.replace("v2 ", "v2 tek model: "))
        ax.barh(i, acc * 100, height=0.6, color=color)
        ax.errorbar(
            acc * 100,
            i,
            xerr=[[acc * 100 - lo * 100], [hi * 100 - acc * 100]],
            fmt="none",
            ecolor=TEXT2,
            elinewidth=1,
            capsize=3,
        )
        ax.text(hi * 100 + 1.2, i, f"%{acc * 100:.1f}", va="center", color=TEXT, fontsize=9)
        ax.text(-1, i, label, va="center", ha="right", color=TEXT, fontsize=9)
    ax.set_yticks([])
    ax.set_xlim(0, 108)
    ax.set_xlabel(
        "Doğruluk (%), 294 test sorusu; çizgiler %95 bootstrap güven aralığı", color=TEXT2
    )
    ax.grid(axis="x", color="#eeeeee")
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "v3_v2_dogruluk.png", bbox_inches="tight")
    plt.close(fig)


def box(ax, x, y, w, h, text, fc="#f3f7fd", ec=BLUE, size=9, bold=False):
    ax.add_patch(
        FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.2
        )
    )
    ax.text(
        x + w / 2,
        y + h / 2,
        text,
        ha="center",
        va="center",
        fontsize=size,
        color=TEXT,
        fontweight="bold" if bold else "normal",
        linespacing=1.4,
    )


def arrow(ax, a, b, text=None, off=(0, 0.12)):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=12, color=TEXT2, lw=1.1))
    if text:
        ax.text(
            (a[0] + b[0]) / 2 + off[0],
            (a[1] + b[1]) / 2 + off[1],
            text,
            ha="center",
            fontsize=7.5,
            color=TEXT2,
        )


def architecture() -> None:
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.2)
    ax.axis("off")
    box(ax, 0.1, 3.6, 2.2, 1.1, "Web arayüzü\n(/app, HTML + JS)")
    box(ax, 0.1, 2.1, 2.2, 1.1, "Streamlit paneli\n(analiz, isteğe bağlı)")
    box(ax, 0.1, 0.6, 2.2, 1.1, "Deney betikleri\n(scripts/*)")
    box(
        ax,
        3.3,
        1.6,
        2.6,
        2.4,
        "FastAPI arka uç\n\n/solve_v3, /photo/solve\n/solve, /group\n/experiments, /questions",
        fc="#e8f1fc",
        bold=False,
    )
    box(
        ax,
        7.0,
        3.9,
        2.8,
        1.0,
        "Ollama (yerel LLM)\ngpt-oss:20b, qwen3.6:35b-a3b,\nqwen3.6-gorsel, qwen3:8b …",
        size=8,
    )
    box(
        ax,
        7.0,
        2.35,
        2.8,
        1.1,
        "Doğrulayıcı (ayrı süreç)\nAST + SymPy, 3 sn sınırı\nson cevap + ara adım",
        size=8,
    )
    box(
        ax, 7.0, 0.8, 2.8, 1.1, "PostgreSQL 17\nsorular, deneyler,\ndenemeler, doğrulamalar", size=8
    )
    for y in (4.15, 2.65, 1.15):
        arrow(ax, (2.35, y), (3.25, 2.8 + (y - 2.65) * 0.35))
    arrow(ax, (5.95, 3.4), (6.95, 4.3), "istem + soru", off=(-0.45, 0.15))
    arrow(ax, (5.95, 2.8), (6.95, 2.9), "cevap")
    arrow(ax, (5.95, 2.1), (6.95, 1.4), "kayıt")
    ax.text(
        4.6,
        0.95,
        "Cevap anahtarı modele\nhiçbir zaman gönderilmez",
        ha="center",
        fontsize=7.5,
        color=TEXT2,
        style="italic",
    )
    fig.savefig(OUT / "mimari.png", bbox_inches="tight")
    plt.close(fig)


def cascade() -> None:
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=200)
    ax.set_xlim(-0.15, 10.05)
    ax.set_ylim(0, 4.4)
    ax.axis("off")
    box(ax, 0.0, 1.7, 1.5, 1.0, "Soru\n(Türkçe metin)")
    box(ax, 2.0, 1.5, 2.2, 1.4, "Aşama 1\ngpt-oss:20b\n3 bağımsız çözüm\n(seed 0, 1, 2)", size=8)
    box(
        ax,
        4.8,
        1.6,
        1.8,
        1.2,
        "Üç cevap SymPy'ye\ngöre eşdeğer mi?",
        fc="#fff8e6",
        ec="#d28e05",
        size=8,
    )
    box(ax, 7.3, 3.0, 2.6, 1.1, "Kabul\nGüven: yüksek", fc="#eaf7ec", ec="#0aac23", size=9)
    box(
        ax,
        7.3,
        0.3,
        2.6,
        1.5,
        "Aşama 2\nqwen3.6:35b-a3b (1 çözüm)\nAşama 1 ile uyuşursa: orta\nUyuşmazsa: düşük",
        size=8,
    )
    arrow(ax, (1.55, 2.2), (1.95, 2.2))
    arrow(ax, (4.25, 2.2), (4.75, 2.2))
    arrow(ax, (6.65, 2.5), (7.25, 3.4), "evet (%74)", off=(-0.55, 0.1))
    arrow(ax, (6.65, 1.9), (7.25, 1.2), "hayır (%26)", off=(-0.6, -0.3))
    fig.savefig(OUT / "akilli_cozucu.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    accuracy_chart()
    architecture()
    cascade()
    print("Şekiller:", ", ".join(p.name for p in sorted(OUT.glob("*.png"))))
