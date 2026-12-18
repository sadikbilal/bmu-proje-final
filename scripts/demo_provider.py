"""Sahte sağlayıcıyı ve son-cevap doğrulamasını ağ bağlantısı olmadan gösterir."""

import argparse
import json

from backend.providers import question_input
from backend.providers.mock import SCENARIOS, MockProvider
from backend.providers.models import ProviderRequest
from backend.questions import load_dataset
from backend.verification import verify_question


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question", default="DEV-ARI-005")
    parser.add_argument("--scenario", choices=SCENARIOS, default="correct")
    args = parser.parse_args()
    question = next((q for q in load_dataset().questions if q.id == args.question), None)
    if question is None:
        parser.error("Soru bulunamadı")
    response = MockProvider(args.scenario).generate(
        ProviderRequest(question=question_input(question))
    )
    # Anahtar yalnız sağlayıcı çağrısından SONRA doğrulayıcıya gider.
    verification = (
        verify_question(question, response.solution.final_answer)
        if response.status == "success"
        else None
    )
    print(
        json.dumps(
            {
                "provider": response.model_dump(mode="json"),
                "verification": verification.model_dump(mode="json") if verification else None,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
