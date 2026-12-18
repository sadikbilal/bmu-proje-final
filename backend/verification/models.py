"""Son-cevap doğrulama sözleşmesi; çözüm adımlarını değerlendirmez."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

# 2: `x = <değer>` biçimindeki son cevap, sağ taraf üzerinden doğrulanır.
VERIFIER_VERSION = "3"

Tolerance = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]


class VerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate: str
    expected: str
    answer_type: Literal["number", "expression"] = "number"
    domain: Literal["real", "positive", "nonnegative"] = "real"
    numeric_mode: Literal["exact", "tolerant"] = "exact"
    absolute_tolerance: Tolerance = Decimal("0.000001")
    relative_tolerance: Tolerance = Decimal("0.000001")


class VerificationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["correct", "incorrect", "unverifiable"]
    reason: str
    normalized_candidate: str | None = None
    normalized_expected: str | None = None
    candidate_domain: str | None = None
    expected_domain: str | None = None
    domain: str
    numeric_mode: str
    absolute_tolerance: str
    relative_tolerance: str
    # Sürüm 1 kayıtlarında alanlar yoktur.
    verifier_version: str | None = None
    accepted_assignment: bool = False


def result(request: VerificationRequest, status: str, reason: str, **kwargs) -> VerificationResult:
    return VerificationResult(
        status=status,
        reason=reason,
        domain=request.domain,
        numeric_mode=request.numeric_mode,
        absolute_tolerance=str(request.absolute_tolerance),
        relative_tolerance=str(request.relative_tolerance),
        verifier_version=VERIFIER_VERSION,
        **kwargs,
    )
