"""Parametrik pertürbasyon (GSM-Symbolic) ile ezber ve kirlenme analizi.

Matematik sorularındaki sayısal katsayıları deterministik kurallarla değiştirerek,
modellerin gerçek sembolik akıl yürütme mi yaptığını yoksa orijinal soru setine
aşinalık/ezber (contamination) mi geliştirdiğini ölçer.
"""

import re

import sympy as sp
from pydantic import BaseModel, Field

from backend.questions import (
    Arithmetic,
    LinearEquation,
    Polynomial,
    Question,
)


class PerturbationPair(BaseModel):
    original_question: Question
    perturbed_question: Question
    delta: int


class QuestionComparison(BaseModel):
    question_id: str
    topic: str
    original_expected: str
    perturbed_expected: str
    original_answer: str | None = None
    perturbed_answer: str | None = None
    original_correct: bool
    perturbed_correct: bool
    memorization_detected: bool  # Orijinali doğru yapıp pertürbe edilmişte hata yapması


class ContaminationReport(BaseModel):
    model_id: str
    dataset_id: str
    total_evaluated: int
    original_correct: int
    perturbed_correct: int
    original_accuracy: float
    perturbed_accuracy: float
    accuracy_drop: float
    # Ezber / Kirlenme Katsayısı [0.0 - 1.0]
    contamination_index: float
    details: list[QuestionComparison] = Field(default_factory=list)


def can_perturb(question: Question) -> bool:
    """Sorunun parametrik olarak pertürbe edilmeye uygunluğunu denetler."""
    return question.problem.kind in ("arithmetic", "linear_equation", "polynomial")


def perturb_arithmetic(question: Question, delta: int = 2) -> Question:
    """Aritmetik ifadedeki tam sayıları deterministik olarak kaydırır ve çözer."""
    assert isinstance(question.problem, Arithmetic)
    orig_expr = question.problem.expression

    # Tüm tam sayıları delta kadar kaydır
    def repl(m: re.Match) -> str:
        n = int(m.group(0))
        return str(n + delta)

    new_expr = re.sub(r"\b\d+\b", repl, orig_expr)

    # SymPy ile yeni kesin değeri hesapla
    val = sp.sympify(new_expr)
    if val.is_integer:
        ans_type = "integer"
        ans_val = str(int(val))
    elif val.is_rational:
        ans_type = "rational"
        ans_val = f"{val.p}/{val.q}"
    else:
        ans_type = "algebraic"
        ans_val = str(val)

    # Soru metnindeki eski ifadeyi yeni ifadeyle değiştir
    new_text = question.text.replace(orig_expr, new_expr)
    if new_text == question.text:
        # Doğrudan eşleşmezse sayılar üzerinde aynı regex değişimi yapılır
        new_text = re.sub(r"\b\d+\b", repl, question.text)

    # Yeni Question nesnesi üret
    data = question.model_dump()
    data["text"] = new_text
    data["answer"] = {"type": ans_type, "value": ans_val}
    data["problem"] = {"kind": "arithmetic", "expression": new_expr}
    data["worked_solution"] = [
        f"Pertürbe edilmiş ifade: {new_expr}.",
        f"Hesaplanan sonuç: {ans_val}.",
    ]
    return Question.model_validate(data)


def _fmt_rational(val: sp.Rational) -> str:
    """SymPy Rational değerini sadeleştirilmiş tam sayı veya pay/payda metnine çevirir."""
    if val.q == 1:
        return str(int(val.p))
    return f"{val.p}/{val.q}"


def _format_linear_side(coeff: sp.Rational, const: sp.Rational) -> str:
    """`a*x + b` doğrusal denklem tarafını okunaklı matematiksel metne dönüştürür."""
    if coeff == 0:
        return _fmt_rational(const)

    if coeff == 1:
        x_term = "x"
    elif coeff == -1:
        x_term = "-x"
    elif coeff.q == 1:
        x_term = f"{int(coeff.p)}x"
    else:
        x_term = f"({coeff.p}/{coeff.q})x"

    if const == 0:
        return x_term
    if const > 0:
        return f"{x_term} + {_fmt_rational(const)}"
    return f"{x_term} - {_fmt_rational(-const)}"


def perturb_linear_equation(question: Question, delta: int = 2) -> Question:
    """Lineer denklemdeki sabit terimleri kaydırır ve tek çözümü yeniden hesaplar."""
    assert isinstance(question.problem, LinearEquation)
    a = sp.Rational(question.problem.a)
    b = sp.Rational(question.problem.b)
    c = sp.Rational(question.problem.c)

    # a != c koşulunu koru
    # (a - c)*x = d - b => x = (d - b) / (a - c)
    new_b = b + delta
    diff = a - c
    old_ans = sp.Rational(question.answer.value)
    new_ans = old_ans + delta
    new_d = new_b + diff * new_ans

    val = (new_d - new_b) / (a - c)
    ans_type = "integer" if val.q == 1 else "rational"
    ans_val = _fmt_rational(val)
    new_b_str = _fmt_rational(new_b)
    new_d_str = _fmt_rational(new_d)

    lhs_str = _format_linear_side(a, new_b)
    rhs_str = _format_linear_side(c, new_d)
    new_eq = f"{lhs_str} = {rhs_str}"

    if " denklemini" in question.text:
        _, suffix = question.text.split(" denklemini", 1)
        new_text = f"{new_eq} denklemini{suffix}"
    else:
        new_text = f"{new_eq} — {question.text}"

    data = question.model_dump()
    data["text"] = new_text
    data["answer"] = {"type": ans_type, "value": ans_val}
    data["problem"] = {
        "kind": "linear_equation",
        "a": _fmt_rational(a),
        "b": new_b_str,
        "c": _fmt_rational(c),
        "d": new_d_str,
    }
    data["worked_solution"] = [
        f"Pertürbe edilmiş denklem: {new_eq}.",
        f"Çözüm: x = {ans_val}.",
    ]
    return Question.model_validate(data)


def perturb_polynomial(question: Question, delta: int = 1) -> Question:
    """Polinomun değerlendirildiği x noktasını kaydırıp P(x) değerini kesin hesaplar."""
    assert isinstance(question.problem, Polynomial)
    coeffs = [sp.Rational(c) for c in question.problem.coefficients]
    x_str = question.problem.x
    x_val = sp.Rational(x_str)

    new_x = x_val + delta
    new_x_str = _fmt_rational(new_x)

    # Polinomu SymPy ile kesin rasyonel olarak hesapla
    X = sp.Symbol("x")
    poly_expr = sum(c * (X ** (len(coeffs) - 1 - i)) for i, c in enumerate(coeffs))
    res_val = sp.Rational(poly_expr.subs(X, new_x))
    ans_type = "integer" if res_val.q == 1 else "rational"
    ans_val = _fmt_rational(res_val)

    target_call = f"P({x_str})"
    replacement_call = f"P({new_x_str})"
    if target_call in question.text:
        new_text = question.text.replace(target_call, replacement_call)
    else:
        new_text = re.sub(r"P\([^)]+\)", replacement_call, question.text)

    data = question.model_dump()
    data["text"] = new_text
    data["answer"] = {"type": ans_type, "value": ans_val}
    data["problem"] = {
        "kind": "polynomial",
        "coefficients": [_fmt_rational(c) for c in coeffs],
        "x": new_x_str,
    }
    data["worked_solution"] = [
        f"Pertürbe edilmiş nokta: x = {new_x_str}.",
        f"P({new_x_str}) = {ans_val}.",
    ]
    return Question.model_validate(data)


def perturb_question(question: Question, delta: int = 2) -> Question:
    """Soru türüne göre parametrik pertürbasyon uygular."""
    if question.problem.kind == "arithmetic":
        return perturb_arithmetic(question, delta)
    if question.problem.kind == "linear_equation":
        return perturb_linear_equation(question, delta)
    if question.problem.kind == "polynomial":
        return perturb_polynomial(question, delta)
    raise ValueError(f"Pertürbasyon desteklenmeyen problem türü: {question.problem.kind}")


def compute_contamination_report(
    model_id: str,
    dataset_id: str,
    comparisons: list[QuestionComparison],
) -> ContaminationReport:
    """Orijinal ve pertürbe edilmiş çözüm sonuçlarını kıyaslayarak rapor üretir."""
    total = len(comparisons)
    orig_c = sum(1 for c in comparisons if c.original_correct)
    pert_c = sum(1 for c in comparisons if c.perturbed_correct)

    orig_acc = round(orig_c / total, 4) if total > 0 else 0.0
    pert_acc = round(pert_c / total, 4) if total > 0 else 0.0
    acc_drop = max(0.0, round(orig_acc - pert_acc, 4))

    # Kirlenme / Ezber Katsayısı (Contamination Index):
    # Orijinal doğruluğun ne kadarının pertürbasyonla kaybolduğu
    contamination_index = round(acc_drop / orig_acc, 4) if orig_acc > 0 else 0.0

    return ContaminationReport(
        model_id=model_id,
        dataset_id=dataset_id,
        total_evaluated=total,
        original_correct=orig_c,
        perturbed_correct=pert_c,
        original_accuracy=orig_acc,
        perturbed_accuracy=pert_acc,
        accuracy_drop=acc_drop,
        contamination_index=contamination_index,
        details=comparisons,
    )
