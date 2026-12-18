"""Örnek: uv run python -m scripts.verify_answer '2/4' '1/2'."""

import argparse

from backend.verification import VerificationRequest, verify_answer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", help="Modelin son cevabı")
    parser.add_argument("expected", help="Doğrulanmış cevap anahtarı")
    parser.add_argument("--expression", action="store_true")
    parser.add_argument("--domain", choices=["real", "positive", "nonnegative"], default="real")
    parser.add_argument(
        "--approximate", action="store_true", help="Ondalık toleransını etkinleştir"
    )
    args = parser.parse_args()
    request = VerificationRequest(
        candidate=args.candidate,
        expected=args.expected,
        answer_type="expression" if args.expression else "number",
        domain=args.domain,
        numeric_mode="tolerant" if args.approximate else "exact",
    )
    print(verify_answer(request).model_dump_json(indent=2))


if __name__ == "__main__":
    main()
