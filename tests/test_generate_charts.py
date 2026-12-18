import csv
from pathlib import Path

import pytest

from scripts import generate_charts

FIELDS = [
    "attempt_id",
    "question_id",
    "model_id",
    "topic",
    "difficulty",
    "outcome",
    "elapsed_ms",
    "final_answer",
]


def write_csv(path: Path) -> Path:
    rows = [
        ("a1", "q1", "m1", "geometry", "medium", "correct", "1200", "4"),
        ("a2", "q2", "m1", "calculus", "hard", "incorrect", "1500", "3"),
        ("a3", "q1", "m2", "geometry", "medium", "unverifiable", "900", "x"),
        ("a4", "q2", "m2", "calculus", "hard", "invalid_response", "2100", ""),
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        writer.writerows(rows)
    return path


def test_main_writes_all_charts_for_experiment_csv(tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path / "run.csv")
    out_dir = tmp_path / "charts"

    generate_charts.main(["--input", str(csv_path), "--output-dir", str(out_dir)])

    names = {p.name for p in out_dir.iterdir()}
    assert names == {
        "model_accuracy_by_topic.png",
        "pareto_speed_vs_accuracy.png",
        "outcome_distribution.png",
        "accuracy_by_difficulty.png",
    }


def test_outcome_and_difficulty_charts_skip_without_columns(tmp_path: Path) -> None:
    data = [{"model_id": "m1", "is_correct": "True", "topic": "geometry"}]

    assert generate_charts.plot_outcome_distribution(data, tmp_path) is None
    assert generate_charts.plot_accuracy_by_difficulty(data, tmp_path) is None


def test_main_rejects_missing_csv(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        generate_charts.main(["--input", str(tmp_path / "yok.csv")])
