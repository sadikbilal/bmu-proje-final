"""Geliştirme kümesinden ayrı 90 soruluk değerlendirme kümesini sabit seed'le üretir.

Sorular şablonlardan üretilir; cevaplar ve yazılı çözüm adımları Fraction ile kesin hesaplanır.
Kullanım: uv run --locked python -m scripts.build_evaluation_set [--check]
"""

import argparse
import ast
import json
import random
import sys
from collections.abc import Callable
from fractions import Fraction
from math import gcd

from backend.dataset_checks import compute_answer
from backend.questions import DEFAULT_DATASET, EVALUATION_DATASET, QuestionDataset, load_dataset

SEED = 2026
CHECKED_ON = "2026-10-19"
PER_TOPIC = {"easy": 12, "medium": 12, "hard": 6}
LIMIT = 999999
PRECEDENCE = "Standart işlem önceliği kullanılır; sonuç kesin değer olarak verilir."
SOURCE = {
    "type": "original",
    "author": "otomatik üretim",
    "note": (
        "Bu proje için şablonlarla üretilmiştir (scripts.build_evaluation_set, seed 2026); "
        "üçüncü taraf soru bankasından alınmamıştır."
    ),
    "rights": "original_project_content",
}
REVIEW = {
    "checked_by": "otomatik denetim",
    "checked_on": CHECKED_ON,
    "method": "worked_solution_and_exact_calculation",
    "human_reviewed_by": None,
    "human_reviewed_on": None,
}
SYMBOLS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "×", ast.Div: "÷"}


def fits(value: Fraction) -> bool:
    return abs(value.numerator) <= LIMIT and value.denominator <= LIMIT


def wrap(value: Fraction) -> str:
    return f"({value})" if value < 0 or value.denominator > 1 else str(value)


def fraction(rng: random.Random, low: int = 1, high: int = 9, max_den: int = 9) -> str:
    """Sadeleşmiş, paydası 1'den büyük pozitif kesir metni."""
    while True:
        den = rng.randint(2, max_den)
        num = rng.randint(low, high)
        if gcd(num, den) == 1:
            return f"{num}/{den}"


def arithmetic_steps(expression: str) -> list[str]:
    steps: list[str] = []

    def evaluate(node: ast.AST) -> Fraction:
        match node:
            case ast.Constant(value=int() as value):
                return Fraction(value)
            case ast.UnaryOp(op=ast.USub(), operand=operand):
                return -evaluate(operand)
            case ast.BinOp(left=left, op=op, right=right):
                a, b = evaluate(left), evaluate(right)
                ops: dict[type, Callable[[Fraction, Fraction], Fraction]] = {
                    ast.Add: lambda p, q: p + q,
                    ast.Sub: lambda p, q: p - q,
                    ast.Mult: lambda p, q: p * q,
                    ast.Div: lambda p, q: p / q,
                }
                result = ops[type(op)](a, b)
                # Kesir sabitlerinin kendisi (ör. 3/4) adım olarak yazılmaz.
                literal = isinstance(op, ast.Div) and all(
                    isinstance(n, ast.Constant)
                    or (isinstance(n, ast.UnaryOp) and isinstance(n.operand, ast.Constant))
                    for n in (left, right)
                )
                if not literal:
                    if isinstance(op, ast.Add | ast.Sub) and a.denominator != b.denominator:
                        den = a.denominator * b.denominator // gcd(a.denominator, b.denominator)
                        converted = ", ".join(
                            f"{v} = {v.numerator * den // v.denominator}/{den}"
                            for v in (a, b)
                            if v.denominator != den
                        )
                        steps.append(f"Ortak payda {den}: {converted}.")
                    if isinstance(op, ast.Div) and b.denominator > 1:
                        reciprocal = f"{wrap(a)} × {wrap(1 / b)}"
                        steps.append(f"Kesre bölmek, tersiyle çarpmaktır: {reciprocal}.")
                    steps.append(f"{wrap(a)} {SYMBOLS[type(op)]} {wrap(b)} = {result}.")
                return result
        raise ValueError(f"Desteklenmeyen öğe: {ast.dump(node)}")

    evaluate(ast.parse(expression, mode="eval").body)
    return steps


def arithmetic(rng: random.Random, difficulty: str, slot: int) -> dict:
    r = rng.randint
    if difficulty == "easy":
        expression = [
            lambda: f"{r(10, 60)} + {r(10, 60)} - {r(2, 30)}",
            lambda: f"{r(3, 12)} * {r(3, 12)} - {r(1, 40)}",
            lambda: (lambda c, s: f"({s - (a := r(5, s - 5))} + {a}) / {c}")(
                c := r(2, 9), c * r(4, 15)
            ),
            lambda: f"-{r(2, 20)} + {r(2, 9)} * {r(2, 9)}",
        ][slot % 4]()
    elif difficulty == "medium":
        expression = [
            lambda: f"{fraction(rng)} + {fraction(rng)}",
            lambda: f"({fraction(rng)}) / ({fraction(rng)})",
            lambda: f"({fraction(rng)} - {fraction(rng)}) * {r(2, 12)}",
            lambda: (
                f"{20 * r(2, 20)} * ({rng.choice([5, 10, 15, 20, 25, 30, 40, 60, 75])}/100)"
                f" + {r(1, 20)}"
            ),
        ][slot % 4]()
    else:
        expression = [
            lambda: f"({fraction(rng)} - {fraction(rng, max_den=12)}) / ({fraction(rng)})",
            lambda: f"(-{fraction(rng)}) * ({fraction(rng)}) + {fraction(rng)}",
        ][slot % 2]()
    return {
        "text": f"{expression} işleminin sonucunu bulunuz.",
        "assumptions": [PRECEDENCE],
        "problem": {"kind": "arithmetic", "expression": expression},
        "worked_solution": arithmetic_steps(expression),
    }


def x_term(a: Fraction) -> str:
    coefficient = {1: "", -1: "-"}.get(a, f"({a})" if a.denominator > 1 else str(a))
    return f"{coefficient}x"


def linear_side(a: Fraction, b: Fraction) -> str:
    if not a:
        return str(b)
    if not b:
        return x_term(a)
    return f"{x_term(a)} {'-' if b < 0 else '+'} {abs(b)}"


def linear(rng: random.Random, difficulty: str, slot: int) -> dict:
    r = rng.randint
    form: str | None = None
    if difficulty == "easy":
        x = Fraction(r(-6, 20))
        if slot % 4 == 0:
            b = r(2, 30)
            a, b, c, d = 1, b, 0, x + b
        elif slot % 4 == 1:
            a = r(2, 9)
            a, b, c, d = a, 0, 0, a * x
        elif slot % 4 == 2:
            a, b = r(2, 9), -r(1, 20)
            c, d = 0, a * x + b
        else:
            a, b = -r(2, 6), r(1, 20)
            c, d = 0, a * x + b
    elif difficulty == "medium":
        x = Fraction(r(-8, 15))
        if slot % 4 == 0:
            a = r(3, 9)
            c = r(1, a - 1)
            b = r(-15, 15)
            d = (a - c) * x + b
        elif slot % 4 == 1:
            k, m = r(2, 5), r(1, 9)
            n = k * (x - m) - x
            form = f"{k}(x - {m}) = {linear_side(Fraction(1), n)}"
            a, b, c, d = k, -k * m, 1, n
        elif slot % 4 == 2:
            k, m = r(2, 6), r(1, 12)
            x = Fraction(k * r(1, 6) - m)
            n = (x + m) / k
            form = f"(x + {m})/{k} = {n}"
            a, b, c, d = Fraction(1, k), Fraction(m, k), 0, n
        else:
            while True:
                p, q, k, j = r(2, 5), r(1, 9), r(2, 5), r(2, 4)
                m = j * (p * x - q) / k - x
                if m.denominator == 1 and 0 < m <= 20 and Fraction(p, k) != Fraction(1, j):
                    break
                x = Fraction(r(1, 15))
            form = f"({p}x - {q})/{k} = (x + {m})/{j}"
            a, b, c, d = Fraction(p, k), Fraction(-q, k), Fraction(1, j), m / j
    else:
        if slot % 2 == 0:
            x = Fraction(r(-9, 9) or 1, r(2, 7))
            while True:
                a, c = Fraction(fraction(rng)), Fraction(fraction(rng))
                if a != c:
                    break
            b = -Fraction(fraction(rng, max_den=12))
            d = (a - c) * x + b
            if d.denominator > 36:
                return linear(rng, difficulty, slot)
            form = f"{linear_side(a, b)} = {linear_side(c, d)}"
        else:
            x = Fraction(r(-10, 10))
            while True:
                p, q, s, t, e, f = r(2, 4), r(2, 3), r(1, 6), r(2, 3), r(1, 6), r(1, 5)
                if p * q - t != f:
                    break
            g = p * (q * x - s) - t * (x + e) - f * x
            form = f"{p}({q}x - {s}) - {t}(x + {e}) = {linear_side(Fraction(f), Fraction(g))}"
            a, b, c, d = p * q - t, -p * s - t * e, f, g
    a, b, c, d = map(Fraction, (a, b, c, d))
    x = (d - b) / (a - c)
    if form is None:
        form = f"{linear_side(a, b)} = {linear_side(c, d)}"
    steps = []
    if form != f"{linear_side(a, b)} = {linear_side(c, d)}":
        steps.append(f"Sadeleştirince: {linear_side(a, b)} = {linear_side(c, d)}.")
    steps += [
        f"x'li terimleri bir tarafa toplayınca: {x_term(a - c)} = {d - b}.",
        f"x = {wrap(d - b)} ÷ {wrap(a - c)} = {x}.",
        f"Kontrol: iki taraf da {a * x + b} olur.",
    ]
    return {
        "text": f"{form} denklemini gerçek sayılarda çözünüz; x değerini bulunuz.",
        "assumptions": [PRECEDENCE, "x gerçek sayıdır; denklem tek çözümlüdür."],
        "problem": {
            "kind": "linear_equation",
            "a": str(a),
            "b": str(b),
            "c": str(c),
            "d": str(d),
        },
        "worked_solution": steps,
    }


def polynomial_text(coefficients: list[Fraction]) -> str:
    degree = len(coefficients) - 1
    terms = []
    for i, k in enumerate(coefficients):
        power = degree - i
        if k == 0:
            continue
        magnitude = abs(k)
        if power == 0:
            body = str(magnitude)
        else:
            shown = f"({magnitude})" if k.denominator > 1 else str(magnitude)
            shown = "" if magnitude == 1 else shown
            body = shown + ("x" if power == 1 else f"x^{power}")
        sign = ("-" if k < 0 else "") if not terms else ("- " if k < 0 else "+ ")
        terms.append(sign + body)
    return " ".join(terms)


def polynomial(rng: random.Random, difficulty: str, slot: int) -> dict:
    r = rng.randint

    def ints(degree: int, low: int = -6, high: int = 6) -> list[Fraction]:
        values = [Fraction(r(low, high)) for _ in range(degree + 1)]
        values[0] = Fraction(rng.choice([v for v in range(low, high + 1) if v]))
        return values

    def fracs(degree: int) -> list[Fraction]:
        values = [Fraction(r(-5, 5), rng.choice([1, 2, 4])) for _ in range(degree + 1)]
        values[0] = Fraction(rng.choice([1, 3, 5]), rng.choice([2, 4])) * rng.choice([1, -1])
        return values

    if difficulty == "easy":
        coefficients = ints(1 + slot % 2, -5, 5)
        x = Fraction(rng.choice([-3, -2, -1, 1, 2, 3, 4]))
    elif difficulty == "medium":
        if slot % 4 < 2:
            coefficients, x = ints(3, -4, 4), Fraction(rng.choice([-2, -1, 2, 3]))
        elif slot % 4 == 2:
            coefficients, x = ints(2), Fraction(rng.choice([1, -1, 3, -3]), rng.choice([2, 3]))
        else:
            coefficients, x = fracs(2), Fraction(rng.choice([-3, -2, 2, 3, 4]))
    else:
        if slot % 2 == 0:
            coefficients, x = ints(4, -3, 3), Fraction(rng.choice([-2, -1, 2, 3]))
        else:
            coefficients, x = fracs(3), Fraction(rng.choice([1, -1, 2, 3]), rng.choice([2, 3]))
    degree = len(coefficients) - 1
    used = [(k, degree - i) for i, k in enumerate(coefficients) if k]
    values = [k * x**p for k, p in used]
    substituted = " + ".join(
        f"{wrap(k)} × {wrap(x)}^{p}" if p > 1 else f"{wrap(k)} × {wrap(x)}" if p else wrap(k)
        for k, p in used
    )
    return {
        "text": f"P(x) = {polynomial_text(coefficients)} polinomu için P({x}) değerini bulunuz.",
        "assumptions": [PRECEDENCE],
        "problem": {
            "kind": "polynomial",
            "coefficients": [str(k) for k in coefficients],
            "x": str(x),
        },
        "worked_solution": [
            f"P({x}) = {substituted}.",
            f"Terimler: {', '.join(str(v) for v in values)}; toplam {sum(values)}.",
        ],
    }


TOPICS: dict[str, tuple[str, Callable[[random.Random, str, int], dict]]] = {
    "arithmetic": ("ARI", arithmetic),
    "linear_equation": ("LIN", linear),
    "polynomial": ("POL", polynomial),
}


def build() -> dict:
    rng = random.Random(SEED)
    development = load_dataset(DEFAULT_DATASET).questions
    seen_problems = {json.dumps(q.problem.model_dump(), sort_keys=True) for q in development}
    seen_texts = {" ".join(q.text.casefold().split()) for q in development}
    questions = []
    for topic, (prefix, make) in TOPICS.items():
        number = 0
        for difficulty, count in PER_TOPIC.items():
            for slot in range(count):
                while True:
                    item = make(rng, difficulty, slot)
                    key = json.dumps(item["problem"], sort_keys=True)
                    text = " ".join(item["text"].casefold().split())
                    if key in seen_problems or text in seen_texts:
                        continue
                    answer = _answer(item)
                    # Sıfır, sınır dışı veya çok büyük değerli cevaplar yeniden üretilir.
                    if answer is None or answer == 0 or not fits(answer) or abs(answer) > 5000:
                        continue
                    break
                seen_problems.add(key)
                seen_texts.add(text)
                number += 1
                questions.append(
                    {
                        "id": f"EVAL-{prefix}-{number:03d}",
                        "text": item["text"],
                        "topic": topic,
                        "difficulty": difficulty,
                        "answer": {
                            "type": "integer" if answer.denominator == 1 else "rational",
                            "value": str(answer),
                        },
                        "domain": "real",
                        "assumptions": item["assumptions"],
                        "problem": item["problem"],
                        "worked_solution": item["worked_solution"],
                        "source": SOURCE,
                        "review": REVIEW,
                    }
                )
    dataset = {
        "schema_version": "1.0.0",
        "dataset_id": "bmu-evaluation",
        "version": "1.0.0",
        "split": "evaluation",
        "questions": questions,
    }
    parsed = QuestionDataset.model_validate(dataset)
    for question in parsed.questions:
        if compute_answer(question) != Fraction(question.answer.value):
            raise ValueError(f"Anahtar uyuşmuyor: {question.id}")
    return dataset


def _answer(item: dict) -> Fraction | None:
    problem = item["problem"]
    try:
        if problem["kind"] == "arithmetic":
            from backend.dataset_checks import arithmetic_value

            return arithmetic_value(problem["expression"])
        if problem["kind"] == "linear_equation":
            a, b, c, d = (Fraction(problem[k]) for k in "abcd")
            return (d - b) / (a - c)
        value = Fraction(0)
        for k in problem["coefficients"]:
            value = value * Fraction(problem["x"]) + Fraction(k)
        return value
    except (ValueError, ZeroDivisionError):
        return None


def render(dataset: dict) -> str:
    return json.dumps(dataset, ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check", action="store_true", help="Dosyayı yazmadan üretilenle aynı olduğunu denetle"
    )
    args = parser.parse_args()
    content = render(build())
    if args.check:
        if EVALUATION_DATASET.read_text(encoding="utf-8") != content:
            print("Değerlendirme kümesi üreteçle uyuşmuyor.", file=sys.stderr)
            return 1
        print("Değerlendirme kümesi üreteçle aynı.")
        return 0
    EVALUATION_DATASET.parent.mkdir(parents=True, exist_ok=True)
    EVALUATION_DATASET.write_text(content, encoding="utf-8")
    print(f"{EVALUATION_DATASET} yazıldı.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
