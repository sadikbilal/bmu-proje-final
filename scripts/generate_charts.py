"""Akademik tez ve sunumlar için benchmark sonuçlarından yüksek çözünürlüklü grafikler üretir.

Grafikler:
1. Model × konu doğruluk ısı haritası
2. Akıl yürütme geçerliliği ve şans faktörü (yalnız insan adım etiketi olan denemeler)
3. Hız - doğruluk dağılımı
4. Model başına sonuç dağılımı
5. Zorluk düzeyine göre doğruluk

Kullanım:
  uv run --locked python -m scripts.generate_charts --input experiments/results/v2-final.csv \\
      --output-dir reports/charts/v2
"""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

# Akademik grafik stil ayarları
plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
plt.rcParams["axes.edgecolor"] = "#CBD5E1"
plt.rcParams["axes.linewidth"] = 0.8
plt.rcParams["grid.color"] = "#F1F5F9"
plt.rcParams["grid.linestyle"] = "--"


def load_data_from_csv(csv_path: Path) -> list[dict]:
    with open(csv_path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return []
    # Eğer final-evaluation.csv gibi 'outcome' sütunlu deney CSV'si ise normalize et
    if "is_correct" not in rows[0] and "outcome" in rows[0]:
        error_ids: set[str] = set()
        labels_file = Path("experiments/review/hata_etiketleri.csv")
        if labels_file.exists():
            with open(labels_file, encoding="utf-8") as lf:
                for lrow in csv.DictReader(lf):
                    if lrow.get("etiket") in ("hesap", "kavram", "eksik_adım"):
                        error_ids.add(lrow["attempt_id"])
        for r in rows:
            is_corr = r.get("outcome") == "correct"
            r["is_correct"] = "True" if is_corr else "False"
            if "has_step_error" not in r:
                aid = r.get("attempt_id", "")
                r["has_step_error"] = "True" if aid in error_ids else "False"
    return rows


TOPIC_NAMES = {
    "arithmetic": "Aritmetik",
    "linear_equation": "Doğrusal denklem",
    "polynomial": "Polinom",
    "word_problem": "Sözel problem",
    "number_problems": "Sayı problemleri",
    "percent_profit": "Yüzde-kâr",
    "divisibility": "Bölünebilme",
    "exponents_roots": "Üslü-köklü",
    "absolute_inequality": "Mutlak değer-eşitsizlik",
    "counting_probability": "Sayma-olasılık",
    "functions": "Fonksiyonlar",
    "polynomials_quadratics": "Polinom-2. derece",
    "logarithms": "Logaritma",
    "sequences": "Diziler",
    "trigonometry": "Trigonometri",
    "calculus": "Analiz",
    "geometry": "Geometri",
}


def plot_accuracy_by_topic(data: list[dict], out_dir: Path) -> Path:
    """1. Model × konu doğruluk ısı haritası; hücrede yüzde ve deneme sayısı."""
    topics = sorted({r["topic"] for r in data}, key=lambda t: TOPIC_NAMES.get(t, t))
    models = sorted({r["model_id"] for r in data})
    scores = {(m, t): [0, 0] for m in models for t in topics}
    for r in data:
        cell = scores[(r["model_id"], r["topic"])]
        cell[1] += 1
        cell[0] += r["is_correct"] in ("True", "true", "1")
    grid = np.full((len(models), len(topics)), np.nan)
    for i, m in enumerate(models):
        for j, t in enumerate(topics):
            correct, total = scores[(m, t)]
            if total:
                grid[i, j] = 100 * correct / total

    fig, ax = plt.subplots(
        figsize=(max(7, 0.9 * len(topics) + 3), max(3, 0.55 * len(models) + 2)), dpi=300
    )
    image = ax.imshow(grid, cmap="viridis", vmin=0, vmax=100, aspect="auto")
    for i, m in enumerate(models):
        for j, t in enumerate(topics):
            correct, total = scores[(m, t)]
            if not total:
                continue
            value = grid[i, j]
            ax.text(
                j,
                i,
                f"%{value:.0f}\n{correct}/{total}",
                ha="center",
                va="center",
                fontsize=6.5,
                color="white" if value < 60 else "#0F172A",
            )
    ax.set_xticks(range(len(topics)))
    ax.set_xticklabels([TOPIC_NAMES.get(t, t) for t in topics], rotation=35, ha="right", fontsize=8)
    ax.set_yticks(range(len(models)))
    ax.set_yticklabels(models, fontsize=9)
    ax.set_title("Konulara göre doğruluk (doğru / deneme)", fontsize=12, fontweight="bold", pad=10)
    fig.colorbar(image, ax=ax, label="Doğruluk (%)", fraction=0.03, pad=0.02)
    plt.tight_layout()
    out_path = out_dir / "model_accuracy_by_topic.png"
    plt.savefig(out_path, dpi=300)
    plt.close()
    return out_path


def plot_soundness_and_luck(data: list[dict], out_dir: Path) -> Path:
    """2. Akıl Yürütme Geçerliliği ve Şans Faktörü (Lucky Guesses / Hallucinations)"""
    models = sorted(list({r["model_id"] for r in data}))

    # Kategoriler:
    # 1: Doğru Cevap + Hatasız Adım (Genuinely Sound)
    # 2: Doğru Cevap + Hatalı Adım (Lucky Guess / Flawed CoT)
    # 3: Yanlış Cevap (Incorrect)
    counts = {m: {"sound": 0, "lucky": 0, "incorrect": 0, "total": 0} for m in models}
    for r in data:
        m = r["model_id"]
        is_correct = r["is_correct"] in ("True", "true", "1")
        has_error = r["has_step_error"] in ("True", "true", "1")
        counts[m]["total"] += 1
        if is_correct and not has_error:
            counts[m]["sound"] += 1
        elif is_correct and has_error:
            counts[m]["lucky"] += 1
        else:
            counts[m]["incorrect"] += 1

    fig, ax = plt.subplots(figsize=(9, 5), dpi=300)
    y_pos = np.arange(len(models))

    sound_pcts = [counts[m]["sound"] / counts[m]["total"] * 100 for m in models]
    lucky_pcts = [counts[m]["lucky"] / counts[m]["total"] * 100 for m in models]
    incorrect_pcts = [counts[m]["incorrect"] / counts[m]["total"] * 100 for m in models]

    ax.barh(y_pos, sound_pcts, color="#10B981", label="Doğru Cevap & Hatasız Adımlar (Geçerli)")
    ax.barh(
        y_pos,
        lucky_pcts,
        left=sound_pcts,
        color="#F59E0B",
        label="Doğru Cevap ama Adımda İşlem Hatası Var (Şans Faktörü)",
    )
    left_third = [s + lk for s, lk in zip(sound_pcts, lucky_pcts, strict=True)]
    ax.barh(y_pos, incorrect_pcts, left=left_third, color="#EF4444", label="Yanlış Cevap")

    ax.set_yticks(y_pos)
    ax.set_yticklabels(models, fontsize=10, fontweight="semibold")
    ax.set_xlabel("Oran (%)", fontsize=11, fontweight="semibold")
    ax.set_title(
        "Son Cevap Doğruluğu vs. Akıl Yürütme Güvenilirliği (Adım Analizi)",
        fontsize=12,
        fontweight="bold",
        pad=15,
    )
    ax.set_xlim(0, 100)
    ax.legend(
        bbox_to_anchor=(0.5, -0.15),
        loc="upper center",
        ncol=1,
        frameon=True,
        facecolor="white",
        edgecolor="#E2E8F0",
    )

    plt.tight_layout()
    out_path = out_dir / "reasoning_soundness_luck_factor.png"
    plt.savefig(out_path, dpi=300)
    plt.close()
    return out_path


def plot_pareto_speed_vs_accuracy(data: list[dict], out_dir: Path) -> Path:
    """3. Hız - Doğruluk Pareto Eğrisi (Speed vs Accuracy)"""
    models = sorted(list({r["model_id"] for r in data}))

    stats = defaultdict(lambda: {"correct": 0, "total": 0, "time_ms": 0.0})
    for r in data:
        m = r["model_id"]
        stats[m]["total"] += 1
        if r["is_correct"] in ("True", "true", "1"):
            stats[m]["correct"] += 1
        stats[m]["time_ms"] += float(r.get("elapsed_ms", 1000))

    times_sec = [stats[m]["time_ms"] / stats[m]["total"] / 1000 for m in models]
    accuracies = [stats[m]["correct"] / stats[m]["total"] * 100 for m in models]

    fig, ax = plt.subplots(figsize=(8, 5.5), dpi=300)
    colors = ["#4F46E5", "#06B6D4", "#10B981", "#F59E0B", "#8B5CF6", "#EC4899"]

    for i, m in enumerate(models):
        ax.scatter(
            times_sec[i],
            accuracies[i],
            s=220,
            color=colors[i % len(colors)],
            alpha=0.9,
            edgecolors="#1E293B",
            linewidth=1.2,
            zorder=3,
        )
        ax.annotate(
            m,
            xy=(times_sec[i], accuracies[i]),
            xytext=(0, 10),
            textcoords="offset points",
            ha="center",
            fontsize=9,
            fontweight="bold",
            color="#1E293B",
        )

    ax.set_xlabel("Soru Başına Ortalama Süre (saniye)", fontsize=11, fontweight="semibold")
    ax.set_ylabel("Doğruluk Oranı (%)", fontsize=11, fontweight="semibold")
    ax.set_title(
        "Modellerin Hız ve Doğruluk Dağılımı (Verimlilik Eğrisi)",
        fontsize=12,
        fontweight="bold",
        pad=15,
    )
    ax.grid(True, alpha=0.5)

    # İdeal bölge oku
    ax.annotate(
        "İdeal Bölge\n(Hızlı & Doğru)",
        xy=(min(times_sec) * 0.9, max(accuracies) * 0.98),
        xytext=(min(times_sec) * 1.1, max(accuracies) * 0.9),
        arrowprops=dict(facecolor="#10B981", shrink=0.08, width=1.5, headwidth=6),
        fontsize=9,
        fontweight="bold",
        color="#065F46",
    )

    plt.tight_layout()
    out_path = out_dir / "pareto_speed_vs_accuracy.png"
    plt.savefig(out_path, dpi=300)
    plt.close()
    return out_path


OUTCOMES = [
    ("correct", "Doğru", "#10B981"),
    ("incorrect", "Yanlış", "#EF4444"),
    ("unverifiable", "Doğrulanamadı", "#F59E0B"),
    ("invalid_response", "Geçersiz yanıt", "#64748B"),
    ("timeout", "Zaman aşımı", "#A855F7"),
    ("provider_error", "Sağlayıcı hatası", "#0F172A"),
]

DIFFICULTY_NAMES = {"easy": "Kolay", "medium": "Orta (TYT)", "hard": "Zor (AYT)"}


def plot_outcome_distribution(data: list[dict], out_dir: Path) -> Path | None:
    """4. Model başına sonuç dağılımı (doğru, yanlış, doğrulanamadı, geçersiz)."""
    if "outcome" not in data[0]:
        return None
    models = sorted({r["model_id"] for r in data})
    counts = {m: defaultdict(int) for m in models}
    for r in data:
        counts[r["model_id"]][r["outcome"]] += 1
    present = [o for o in OUTCOMES if any(counts[m][o[0]] for m in models)]

    fig, ax = plt.subplots(figsize=(9, max(3, 0.6 * len(models) + 1.8)), dpi=300)
    y_pos = np.arange(len(models))
    left = np.zeros(len(models))
    for key, label, color in present:
        pcts = np.array(
            [100 * counts[m][key] / sum(counts[m].values()) for m in models], dtype=float
        )
        ax.barh(y_pos, pcts, left=left, color=color, label=label)
        for i, value in enumerate(pcts):
            if value >= 4:
                ax.text(
                    left[i] + value / 2,
                    i,
                    f"%{value:.0f}",
                    ha="center",
                    va="center",
                    fontsize=7.5,
                    color="white",
                )
        left += pcts
    ax.set_yticks(y_pos)
    ax.set_yticklabels(models, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Denemelerin oranı (%)", fontsize=10)
    ax.set_title("Model başına sonuç dağılımı", fontsize=12, fontweight="bold", pad=10)
    ax.legend(
        bbox_to_anchor=(0.5, -0.18),
        loc="upper center",
        ncol=len(present),
        fontsize=8,
        frameon=False,
    )
    plt.tight_layout()
    out_path = out_dir / "outcome_distribution.png"
    plt.savefig(out_path, dpi=300)
    plt.close()
    return out_path


def plot_accuracy_by_difficulty(data: list[dict], out_dir: Path) -> Path | None:
    """5. Zorluk düzeyine göre model doğruluğu (gruplanmış çubuk)."""
    if "difficulty" not in data[0]:
        return None
    order = list(DIFFICULTY_NAMES)
    levels = sorted({r["difficulty"] for r in data}, key=lambda d: (order + [d]).index(d))
    models = sorted({r["model_id"] for r in data})
    scores = {(m, d): [0, 0] for m in models for d in levels}
    for r in data:
        cell = scores[(r["model_id"], r["difficulty"])]
        cell[1] += 1
        cell[0] += r["is_correct"] in ("True", "true", "1")

    fig, ax = plt.subplots(figsize=(max(7, 1.4 * len(models) + 2), 4.8), dpi=300)
    width = 0.8 / len(levels)
    x = np.arange(len(models))
    colors = ["#06B6D4", "#4F46E5", "#F59E0B"]
    for k, level in enumerate(levels):
        values = [
            100 * scores[(m, level)][0] / scores[(m, level)][1] if scores[(m, level)][1] else 0
            for m in models
        ]
        bars = ax.bar(
            x + (k - (len(levels) - 1) / 2) * width,
            values,
            width,
            color=colors[k % len(colors)],
            label=DIFFICULTY_NAMES.get(level, level),
        )
        ax.bar_label(bars, labels=[f"%{v:.1f}" for v in values], fontsize=7, padding=2)
    ax.set_xticks(x)
    ax.set_xticklabels(models, fontsize=9)
    ax.set_ylabel("Doğruluk (%)", fontsize=10)
    ax.set_title("Zorluk düzeyine göre doğruluk", fontsize=12, fontweight="bold", pad=10)
    ax.legend(fontsize=8, frameon=False)
    ax.grid(True, axis="y", alpha=0.5)
    ax.set_axisbelow(True)
    plt.tight_layout()
    out_path = out_dir / "accuracy_by_difficulty.png"
    plt.savefig(out_path, dpi=300)
    plt.close()
    return out_path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Deney CSV'sinden rapor grafikleri")
    parser.add_argument("--input", type=Path, required=True, help="run_experiment --csv çıktısı")
    parser.add_argument(
        "--output-dir", type=Path, default=Path("reports/charts"), help="Grafik çıktı dizini"
    )
    args = parser.parse_args(argv)
    if not args.input.is_file():
        parser.error(f"CSV bulunamadı: {args.input}")
    data = load_data_from_csv(args.input)
    if not data:
        parser.error(f"CSV boş: {args.input}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    print(f"Grafikler üretiliyor ({len(data)} deneme, {args.input})")
    print(f"  Konu ısı haritası : {plot_accuracy_by_topic(data, args.output_dir)}")
    # Adım hatası yalnız insan etiketli denemelerde bilinir; etiket yoksa grafik yanıltıcı olur.
    if any(r["has_step_error"] == "True" for r in data):
        print(f"  Şans & adım       : {plot_soundness_and_luck(data, args.output_dir)}")
    else:
        print("  Şans & adım       : atlandı (bu denemeler için adım etiketi yok)")
    print(f"  Hız vs. doğruluk  : {plot_pareto_speed_vs_accuracy(data, args.output_dir)}")
    outcome_path = plot_outcome_distribution(data, args.output_dir)
    print(f"  Sonuç dağılımı    : {outcome_path or 'atlandı (outcome sütunu yok)'}")
    difficulty_path = plot_accuracy_by_difficulty(data, args.output_dir)
    print(f"  Zorluk            : {difficulty_path or 'atlandı (difficulty sütunu yok)'}")


if __name__ == "__main__":
    main()
