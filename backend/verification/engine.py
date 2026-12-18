"""SymPy hesaplamaları yalnız süre sınırlı alt süreç içinde çalıştırılır."""

import sympy as sp

from backend.verification.models import VerificationRequest, VerificationResult, result
from backend.verification.parser import Parsed, Unsupported, X, parse


def natural_domain(parsed: Parsed, base: sp.Set) -> sp.Set:
    domain = base
    # Yalnız rasyonel katsayılı tek değişkenli rasyonel fonksiyonlar desteklenir.
    for expression in [parsed.value, *parsed.denominators]:
        numerator, denominator = sp.cancel(expression).as_numer_denom()
        for part in (numerator, denominator):
            try:
                polynomial = sp.Poly(part, X, domain=sp.QQ)
            except sp.PolynomialError as exc:
                raise Unsupported("unsupported_expression") from exc
            except sp.polys.polyerrors.CoercionFailed as exc:
                raise Unsupported("unsupported_expression") from exc
            if polynomial.degree() > 12:
                raise Unsupported("complexity_limit")
    for denominator in parsed.denominators:
        numerator = sp.cancel(denominator).as_numer_denom()[0]
        if numerator == 0:
            raise Unsupported("undefined_answer")
        roots = sp.Poly(numerator, X, domain=sp.QQ).real_roots()
        domain = domain - sp.FiniteSet(*roots)
    if domain is sp.S.EmptySet:
        raise Unsupported("undefined_answer")
    return domain


def evaluate(request: VerificationRequest) -> VerificationResult:
    try:
        expected = parse(request.expected)
    except Unsupported:
        return result(request, "unverifiable", "invalid_reference")
    try:
        candidate = parse(request.candidate)
        normalized = {
            "normalized_candidate": str(candidate.value),
            "normalized_expected": str(expected.value),
            "accepted_assignment": candidate.assignment,
        }
        if request.answer_type == "number":
            if expected.uses_x:
                return result(request, "unverifiable", "invalid_reference")
            if candidate.uses_x:
                raise Unsupported("unexpected_variable")
            difference = sp.simplify(candidate.value - expected.value)
            if difference == 0:
                return result(request, "correct", "exact_match", **normalized)
            if request.numeric_mode == "tolerant":
                absolute = sp.Rational(*request.absolute_tolerance.as_integer_ratio())
                relative = sp.Rational(*request.relative_tolerance.as_integer_ratio())
                limit = sp.Max(absolute, relative * sp.Abs(expected.value))
                within = sp.Abs(difference) <= limit
                if within is sp.S.true:
                    return result(request, "correct", "within_tolerance", **normalized)
                if within is not sp.S.false:
                    raise Unsupported("undecidable")
            if difference.is_zero is None:
                raise Unsupported("undecidable")
            return result(request, "incorrect", "value_mismatch", **normalized)

        base = {
            "real": sp.S.Reals,
            "positive": sp.Interval.open(0, sp.oo),
            "nonnegative": sp.Interval(0, sp.oo),
        }[request.domain]
        try:
            expected_domain = natural_domain(expected, base)
        except Unsupported:
            return result(request, "unverifiable", "invalid_reference")
        candidate_domain = natural_domain(candidate, base)
        normalized.update(
            candidate_domain=str(candidate_domain), expected_domain=str(expected_domain)
        )
        if candidate_domain != expected_domain:
            delta = candidate_domain.symmetric_difference(expected_domain)
            if delta.is_empty is False:
                return result(request, "incorrect", "domain_mismatch", **normalized)
            if delta.is_empty is not True:
                raise Unsupported("undecidable")
        difference = sp.cancel(candidate.value - expected.value)
        if difference == 0:
            return result(request, "correct", "symbolic_match", **normalized)
        return result(request, "incorrect", "expression_mismatch", **normalized)
    except Unsupported as exc:
        # Aday ayrıştırılamasa da anahtar gösterilebilsin.
        return result(request, "unverifiable", exc.reason, normalized_expected=str(expected.value))
