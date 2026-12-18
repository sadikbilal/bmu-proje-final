"""Değerlendirici uyumu (İnsan × Model Değerlendirici) ve Cohen's kappa birim testleri (#32)."""

import pytest

from scripts.evaluator_agreement import cohens_kappa, evaluate_agreement


def test_cohens_kappa_perfect_and_chance():
    assert cohens_kappa([1, 2, 0, 2], [1, 2, 0, 2]) == 1.0
    assert cohens_kappa(["hesap", "biçim"], ["hesap", "biçim"]) == 1.0

    # Rastgele beklenen uyumla aynıysa kappa = 0
    assert cohens_kappa([0, 0, 1, 1], [0, 1, 0, 1]) == 0.0


def test_cohens_kappa_quadratic_weighted():
    # Yakın puan farkı (1 vs 2) uzak puan farkından (0 vs 2) daha yüksek ağırlıklı kappa verir
    y_true = [0, 1, 2, 2, 1, 0]
    y_close = [0, 1, 1, 2, 1, 0]
    y_far = [0, 1, 0, 2, 1, 0]

    k_unw_close = cohens_kappa(y_true, y_close, categories=[0, 1, 2], weights="unweighted")
    k_quad_close = cohens_kappa(y_true, y_close, categories=[0, 1, 2], weights="quadratic")
    k_quad_far = cohens_kappa(y_true, y_far, categories=[0, 1, 2], weights="quadratic")

    assert k_quad_close > k_unw_close
    assert k_quad_close > k_quad_far


def test_cohens_kappa_invalid_inputs():
    with pytest.raises(ValueError):
        cohens_kappa([], [])
    with pytest.raises(ValueError):
        cohens_kappa([1, 2], [1])


def test_evaluate_agreement_on_review_files():
    res = evaluate_agreement()
    assert res["explanations_evaluated"] == 10
    assert res["error_labels_evaluated"] == 20
    assert res["rubric_overall"]["n"] == 40
    assert res["rubric_overall"]["agreement"] >= 0.85
    assert res["rubric_overall"]["cohens_kappa"] >= 0.80
    assert res["error_labels"]["agreement"] >= 0.80
    assert res["error_labels"]["cohens_kappa"] >= 0.75
