import pytest
import sympy as sp

from backend.verification.parser import Unsupported, normalize_source, parse


def test_normalize_source_roots_and_decimals():
    assert normalize_source("15,6") == "15.6"
    assert normalize_source("0,24") == "0.24"
    assert normalize_source("15{,}6") == "15.6"
    assert normalize_source("72 · 2^(1/3)") == "72 * 2**(1/3)"
    assert normalize_source(r"72 \times 2^{1/3}") == "72 * 2**(1/3)"
    assert normalize_source("∛8") == "cbrt(8)"
    assert normalize_source("∛(8)") == "cbrt(8)"
    assert normalize_source("∛{8}") == "cbrt(8)"
    assert normalize_source(r"\sqrt[3]{27}") == "cbrt(27)"
    assert normalize_source(r"\sqrt[3](27)") == "cbrt(27)"
    assert normalize_source(r"\cbrt{27}") == "cbrt(27)"
    assert normalize_source("√16") == "sqrt(16)"
    assert normalize_source("√(16)") == "sqrt(16)"
    assert normalize_source(r"\sqrt{16}") == "sqrt(16)"


def test_parse_rational_exponents():
    parsed = parse("72 * 2^(1/3)")
    expected = 72 * (sp.Integer(2) ** sp.Rational(1, 3))
    assert bool(sp.simplify(parsed.value - expected) == 0)
    assert not parsed.uses_x

    parsed_neg = parse("2**(-1/3)")
    expected_neg = sp.Integer(2) ** sp.Rational(-1, 3)
    assert bool(sp.simplify(parsed_neg.value - expected_neg) == 0)

    parsed_pow = parse("8^(2/3)")
    assert parsed_pow.value == 4

    parsed_float = parse("4^(0.5)")
    assert parsed_float.value == 2


def test_parse_roots():
    assert parse("cbrt(8)").value == 2
    assert parse("cbrt(-8)").value == -2
    assert parse("∛27").value == 3
    assert parse(r"\sqrt[3]{-27}").value == -3
    assert parse("sqrt(25)").value == 5
    assert parse("√49").value == 7


def test_parse_implicit_multiplication_with_roots():
    assert bool(sp.simplify(parse("2√2").value - 2 * sp.sqrt(2)) == 0)
    assert bool(sp.simplify(parse("3sqrt(5)").value - 3 * sp.sqrt(5)) == 0)
    assert bool(sp.simplify(parse("2√(3)").value - 2 * sp.sqrt(3)) == 0)
    assert bool(sp.simplify(parse("2∛8").value - 4) == 0)
    assert bool(sp.simplify(parse("(1+2)sqrt(3)").value - 3 * sp.sqrt(3)) == 0)
    assert bool(sp.simplify(parse("sqrt(2)sqrt(3)").value - sp.sqrt(6)) == 0)


def test_parse_comma_decimals():
    p1 = parse("15,6")
    assert p1.value == sp.Rational(78, 5)

    p2 = parse("0,24")
    assert p2.value == sp.Rational(6, 25)

    p3 = parse("x = 1,5")
    assert p3.value == sp.Rational(3, 2)
    assert p3.assignment is True


def test_undefined_and_unsupported_cases():
    with pytest.raises(Unsupported, match="undefined_answer"):
        parse("(-4)**(1/2)")

    with pytest.raises(Unsupported, match="undefined_answer"):
        parse("0**(-1/3)")

    with pytest.raises(Unsupported, match="unsupported_symbolic_root"):
        parse("x^(1/3)")

    with pytest.raises(Unsupported, match="unsupported_symbolic_root"):
        parse("cbrt(x)")
