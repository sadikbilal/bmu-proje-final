"""Şıklı sorular: metindeki şıkları bulur ve hesaplanan sonucu şıkla eşler."""

import re

from backend.verification.grouping import GroupRequest, group_answers

LETTERS = ("A", "B", "C", "D", "E")
LETTER_NOTE = "Soru şıklı: final_answer alanına yalnız doğru şıkkın harfini yaz."


def text_options(text: str) -> dict[str, str]:
    """Metindeki şıklar (`A) 55  B) 45`); A'dan başlayan en az üç sıralı şık yoksa boş döner."""
    parts = re.split(r"(?:^|(?<=\s))\(?([A-E])\)\s*", text)
    found = [(parts[i], parts[i + 1].strip()) for i in range(1, len(parts) - 1, 2)]
    start = max((i for i, (letter, _) in enumerate(found) if letter == "A"), default=None)
    if start is None:
        return {}
    options = found[start:]
    in_order = [letter for letter, _ in options] == list(LETTERS[: len(options)])
    if len(options) < 3 or not in_order or not all(value for _, value in options):
        return {}
    return dict(options)


def choose_option(answer: str | None, values: dict[str, str]) -> str | None:
    """Metinden bulunan sonucun şıkkı: önce harf veya aynı yazım, sonra matematiksel eşitlik."""
    if answer is None:
        return None
    stated = re.match(r"\s*\(?([A-E])\s*(?:[).:]|$)", answer)
    if stated and stated[1] in values:
        return stated[1]

    def plain(text: str) -> str:
        return re.sub(r"[\s$*·{}\\]|frac|left|right", "", text).replace(",", ".").lower()

    same = [letter for letter, value in values.items() if plain(value) == plain(answer)]
    if not same:
        labels = group_answers([GroupRequest(answers=[answer, *values.values()])])[0].labels
        pairs = zip(values, labels[1:], strict=True)
        same = [letter for letter, label in pairs if label is not None and label == labels[0]]
    return same[0] if len(same) == 1 else None
