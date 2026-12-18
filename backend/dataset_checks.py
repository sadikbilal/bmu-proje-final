"""Cevap anahtarının kesin aritmetikle denetimi; LLM cevap doğrulayıcısı değildir."""

import ast
from fractions import Fraction

import sympy as sp

from backend.questions import (
    AnswerKey,
    Arithmetic,
    Computed,
    LinearEquation,
    Polynomial,
    Question,
    WordProblem,
    algebraic_value,
)


def arithmetic_value(expression: str) -> Fraction:
    """Sınırlı veri kümesi ifadeleri: küçük tam sayılar, + - * / ve parantezler."""
    if len(expression) > 200:
        raise ValueError("Aritmetik ifade çok uzun")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Geçersiz aritmetik ifade") from exc
    if sum(1 for _ in ast.walk(tree)) > 64:
        raise ValueError("Aritmetik ifade çok karmaşık")

    def evaluate(node: ast.AST) -> Fraction:
        match node:
            case ast.Constant(value=value) if type(value) is int and abs(value) <= 999999:
                return Fraction(value)
            case ast.UnaryOp(op=ast.USub(), operand=operand):
                return -evaluate(operand)
            case ast.UnaryOp(op=ast.UAdd(), operand=operand):
                return evaluate(operand)
            case ast.BinOp(left=left, op=op, right=right) if isinstance(
                op, ast.Add | ast.Sub | ast.Mult | ast.Div
            ):
                a, b = evaluate(left), evaluate(right)
                if isinstance(op, ast.Add):
                    return a + b
                if isinstance(op, ast.Sub):
                    return a - b
                if isinstance(op, ast.Mult):
                    return a * b
                if not b:
                    raise ValueError("Sıfıra bölme")
                return a / b
            case _:
                raise ValueError("Desteklenmeyen aritmetik öğe")

    return evaluate(tree.body)


def compute_answer(question: Question) -> Fraction | sp.Expr:
    problem = question.problem
    if isinstance(problem, Arithmetic):
        return arithmetic_value(problem.expression)
    if isinstance(problem, LinearEquation):
        return (Fraction(problem.d) - Fraction(problem.b)) / (
            Fraction(problem.a) - Fraction(problem.c)
        )
    if isinstance(problem, Polynomial):
        # Horner yöntemi, yazılı çözümdeki kuvvet yerine koymadan ayrı hesaplama yolu.
        value = Fraction(0)
        for coefficient in problem.coefficients:
            value = value * Fraction(problem.x) + Fraction(coefficient)
        return value
    if isinstance(problem, WordProblem):
        # GSM8K son satırı binlik ayırıcı içerebilir: "#### 1,200".
        raw = problem.source_final_answer.removeprefix("####").strip().replace(",", "")
        try:
            return Fraction(raw)
        except ValueError as exc:
            raise ValueError("Kaynak son cevabı sayı değil") from exc
    if isinstance(problem, Computed):
        return algebraic_value(problem.expression)
    if isinstance(problem, AnswerKey):
        # Bağımsız hesap yok; anahtar aktarımda ayrıca çözülerek denetlendi (data/README.md).
        if question.answer.type == "algebraic":
            return algebraic_value(question.answer.value)
        return Fraction(question.answer.value)
    raise ValueError("Desteklenmeyen problem")


def answer_mismatch(question: Question) -> str | None:
    """Anahtar ile bağımsız hesap uyuşmuyorsa açıklama; hesaplanamıyorsa ValueError."""
    computed = compute_answer(question)
    if question.answer.type == "algebraic":
        expected = algebraic_value(question.answer.value)
        if sp.simplify(sp.sympify(computed) - expected) == 0:
            return None
    elif computed == Fraction(question.answer.value):
        return None
    return f"{question.id}: anahtar={question.answer.value}, hesaplanan={computed}"
