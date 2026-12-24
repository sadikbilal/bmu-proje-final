"""Kısıtlı AST'den SymPy nesneleri kurar; kullanıcı metnini SymPy'ye ayrıştırmaz."""

import ast
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

import sympy as sp

MAX_LENGTH = 256
X = sp.Symbol("x", real=True)


class Unsupported(ValueError):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


@dataclass
class Parsed:
    value: sp.Expr
    # Her alt ifadedeki payda korunur; sadeleşen delikler kaybolmaz.
    denominators: list[sp.Expr] = field(default_factory=list)
    uses_x: bool = False
    # Cevap `x = <değer>` biçiminde yazılmış ve sağ taraf kullanılmıştır.
    assignment: bool = False


def normalize_source(text: str) -> str:
    source = text.strip().replace("−", "-").replace("^", "**")

    # Çarpma sembolleri
    source = source.replace(r"\cdot", "*").replace(r"\times", "*")
    source = source.replace("·", "*").replace("×", "*")

    # LaTeX üs parantezleri: 2^{1/3} -> 2**(1/3)
    source = re.sub(r"\*\*\{([^}]+)\}", r"**(\1)", source)

    # Küp kök: \sqrt[3]{x}, \sqrt[3](x), \cbrt{x}, ∛{x}, ∛(x), ∛x
    source = re.sub(r"\\sqrt\[3\]\s*\{([^}]+)\}", r"cbrt(\1)", source)
    source = re.sub(r"\\sqrt\[3\]\s*\(([^)]+)\)", r"cbrt(\1)", source)
    source = re.sub(r"\\cbrt\s*\{([^}]+)\}", r"cbrt(\1)", source)
    source = re.sub(r"∛\s*\{([^}]+)\}", r"cbrt(\1)", source)
    source = re.sub(r"∛\s*\(([^)]+)\)", r"cbrt(\1)", source)
    source = re.sub(r"∛\s*([0-9a-zA-Z]+)", r"cbrt(\1)", source)

    # Karekök: \sqrt{x}, √{x}, √(x), √x
    source = re.sub(r"\\sqrt\s*\{([^}]+)\}", r"sqrt(\1)", source)
    source = re.sub(r"√\s*\{([^}]+)\}", r"sqrt(\1)", source)
    source = re.sub(r"√\s*\(([^)]+)\)", r"sqrt(\1)", source)
    source = re.sub(r"√\s*([0-9a-zA-Z]+)", r"sqrt(\1)", source)

    # Örtük çarpma (köklerle): 2√2 -> 2*sqrt(2), 2sqrt(3) -> 2*sqrt(3)
    source = re.sub(r"(\d|\))\s*(sqrt|cbrt)\(", r"\1*\2(", source)

    # Virgüllü ondalıklar: 15,6 -> 15.6, 15{,}6 -> 15.6
    source = re.sub(r"(\d+)\{,\}(\d+)", r"\1.\2", source)
    source = re.sub(r"(\d+),(\d+)", r"\1.\2", source)

    return source


def parse(text: str) -> Parsed:
    if len(text) > MAX_LENGTH:
        raise Unsupported("input_too_long")
    source = normalize_source(text)
    if not source:
        raise Unsupported("empty_answer")
    # Yalnız tek `x =` öneki kabul edilir; `x == 3`, `y = 3` veya açıklamalı metin kabul edilmez.
    assignment = re.fullmatch(r"x\s*=(?!=)\s*(.*)", source, re.DOTALL)
    if assignment:
        source = assignment.group(1).strip()
        if not source:
            raise Unsupported("empty_answer")
    if "#" in source:
        raise Unsupported("unsupported_syntax")
    try:
        tree = ast.parse(source, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise Unsupported("invalid_syntax") from exc
    if sum(1 for _ in ast.walk(tree)) > 64:
        raise Unsupported("complexity_limit")

    def extract_int(node: ast.AST) -> int | None:
        sign = 1
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
            sign = -1 if isinstance(node.op, ast.USub) else 1
            node = node.operand
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return sign * node.value
        return None

    def exponent(node: ast.AST) -> sp.Rational:
        sign = 1
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
            sign = -1 if isinstance(node.op, ast.USub) else 1
            node = node.operand

        int_val = extract_int(node)
        if int_val is not None:
            power = sign * int_val
            if abs(power) > 12:
                raise Unsupported("complexity_limit")
            return sp.Rational(power, 1)

        if isinstance(node, ast.Constant) and type(node.value) is float:
            token = ast.get_source_segment(source, node)
            if token:
                try:
                    dec = Decimal(token)
                    num, den = dec.as_integer_ratio()
                    if abs(num) > 24 or den > 12:
                        raise Unsupported("complexity_limit")
                    return sign * sp.Rational(num, den)
                except InvalidOperation:
                    pass
            val = Decimal(str(node.value))
            num, den = val.as_integer_ratio()
            if abs(num) > 24 or den > 12:
                raise Unsupported("complexity_limit")
            return sign * sp.Rational(num, den)

        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            left_int = extract_int(node.left)
            right_int = extract_int(node.right)
            if left_int is None or right_int is None:
                raise Unsupported("unsupported_exponent")
            if right_int == 0:
                raise Unsupported("undefined_answer")
            p = sign * left_int
            q = right_int
            if abs(p) > 24 or abs(q) > 12:
                raise Unsupported("complexity_limit")
            return sp.Rational(p, q)

        raise Unsupported("unsupported_exponent")

    def check(node: ast.AST, depth: int = 0) -> int:
        if depth > 12:
            raise Unsupported("complexity_limit")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            exp = exponent(node.right)
            weight = check(node.left, depth + 1) * max(1, abs(int(exp.p)))
        else:
            weight = 1 + sum(check(child, depth + 1) for child in ast.iter_child_nodes(node))
        if weight > 128:
            raise Unsupported("complexity_limit")
        return weight

    check(tree.body)

    def build(node: ast.AST) -> Parsed:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            token = ast.get_source_segment(source, node)
            if len(token) > 32:
                raise Unsupported("complexity_limit")
            if not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", token):
                raise Unsupported("unsupported_number")
            try:
                number = Decimal(token)
            except InvalidOperation as exc:
                raise Unsupported("complexity_limit") from exc
            if len(number.as_tuple().digits) > 12 or abs(number.as_tuple().exponent) > 12:
                raise Unsupported("complexity_limit")
            numerator, denominator = number.as_integer_ratio()
            return Parsed(sp.Rational(numerator, denominator))
        if isinstance(node, ast.Name) and node.id == "x":
            return Parsed(X, uses_x=True)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):
            operand = build(node.operand)
            if isinstance(node.op, ast.USub):
                operand.value = -operand.value
            return operand
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in ("sqrt", "cbrt")
        ):
            if len(node.args) != 1 or node.keywords:
                raise Unsupported("unsupported_syntax")
            operand = build(node.args[0])
            if operand.uses_x:
                raise Unsupported("unsupported_symbolic_root")
            if node.func.id == "sqrt":
                if operand.value.is_nonnegative is not True:
                    raise Unsupported("undefined_answer")
                operand.value = sp.sqrt(operand.value)
            else:
                operand.value = sp.real_root(operand.value, 3)
            return operand
        if isinstance(node, ast.BinOp) and isinstance(
            node.op, ast.Add | ast.Sub | ast.Mult | ast.Div | ast.Pow
        ):
            left = build(node.left)
            if isinstance(node.op, ast.Pow):
                power = exponent(node.right)
                if left.uses_x:
                    if power.q != 1:
                        raise Unsupported("unsupported_symbolic_root")
                    int_power = int(power.p)
                    if abs(int_power) > 6:
                        raise Unsupported("complexity_limit")
                    if int_power <= 0:
                        if left.value == 0:
                            raise Unsupported("undefined_answer")
                        left.denominators.append(left.value)
                    left.value = left.value**int_power
                    return left

                if power <= 0:
                    if left.value == 0:
                        raise Unsupported("undefined_answer")
                    left.denominators.append(left.value)

                if power.q == 1:
                    int_power = int(power.p)
                    if abs(int_power) > 12:
                        raise Unsupported("complexity_limit")
                    left.value = left.value**int_power
                    return left

                p, q = int(power.p), int(power.q)
                if left.value < 0:
                    if q % 2 == 0:
                        raise Unsupported("undefined_answer")
                    left.value = sp.real_root(left.value, q) ** p
                else:
                    left.value = left.value**power
                return left
            right = build(node.right)
            denominators = left.denominators + right.denominators
            if isinstance(node.op, ast.Add):
                value = left.value + right.value
            elif isinstance(node.op, ast.Sub):
                value = left.value - right.value
            elif isinstance(node.op, ast.Mult):
                value = left.value * right.value
            else:
                if right.value == 0:
                    raise Unsupported("undefined_answer")
                denominators.append(right.value)
                value = left.value / right.value
            return Parsed(value, denominators, left.uses_x or right.uses_x)
        raise Unsupported("unsupported_syntax")

    parsed = build(tree.body)
    if parsed.value.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
        raise Unsupported("undefined_answer")
    if assignment:
        if parsed.uses_x:
            raise Unsupported("unexpected_variable")
        parsed.assignment = True
    return parsed
