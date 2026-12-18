"""Sürümlenmiş, cevap anahtarlı yerel veri kümesinin şeması."""

from datetime import date
from fractions import Fraction
from pathlib import Path
from typing import Annotated, Literal, Self

import sympy as sp
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    model_validator,
)

from backend.verification.parser import Unsupported, parse

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Version = Annotated[str, Field(pattern=r"^\d+\.\d+\.\d+$")]


def canonical_number(value: str) -> str:
    if str(Fraction(value)) != value:
        raise ValueError("Sayı sadeleştirilmiş tam sayı veya pay/payda biçiminde olmalı")
    return value


Number = Annotated[
    str,
    StringConstraints(pattern=r"^-?(0|[1-9][0-9]{0,11})(/[1-9][0-9]{0,5})?$"),
    AfterValidator(canonical_number),
]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


def algebraic_value(text: str) -> sp.Expr:
    """Doğrulayıcının kısıtlı ayrıştırıcısıyla x içermeyen kesin değer (ör. 2*sqrt(3))."""
    try:
        parsed = parse(text)
    except Unsupported as exc:
        raise ValueError(f"Desteklenmeyen ifade: {exc.reason}") from exc
    if parsed.uses_x or parsed.assignment:
        raise ValueError("İfade x içeremez")
    return parsed.value


class Answer(Record):
    type: Literal["integer", "rational", "algebraic"]
    value: Annotated[str, StringConstraints(min_length=1, max_length=64)]

    @model_validator(mode="after")
    def match_type(self) -> Self:
        if self.type == "algebraic":
            if algebraic_value(self.value).is_rational:
                raise ValueError("Rasyonel cevap integer veya rational türünde yazılmalı")
            return self
        canonical_number(TypeAdapter(Number).validate_python(self.value))
        expected = "integer" if Fraction(self.value).denominator == 1 else "rational"
        if self.type != expected:
            raise ValueError("Cevap türü ile değeri uyuşmuyor")
        return self


class Arithmetic(Record):
    kind: Literal["arithmetic"]
    expression: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class LinearEquation(Record):
    """a*x + b = c*x + d; yalnız tek çözümü olan denklemler."""

    kind: Literal["linear_equation"]
    a: Number
    b: Number
    c: Number
    d: Number

    @model_validator(mode="after")
    def unique_solution(self) -> Self:
        if self.a == self.c:
            raise ValueError("Denklemin tek bir çözümü olmalı (a != c)")
        return self


class Polynomial(Record):
    """Katsayılar en yüksek dereceden sabit terime; eksik dereceler 0 ile yazılır."""

    kind: Literal["polynomial"]
    coefficients: Annotated[list[Number], Field(min_length=2, max_length=5)]
    x: Number

    @model_validator(mode="after")
    def nonzero_leading_coefficient(self) -> Self:
        if self.coefficients[0] == "0":
            raise ValueError("Baş katsayı sıfır olamaz")
        return self


class WordProblem(Record):
    """Dış kaynaklı sözel problem; anahtar kaynağın son cevap satırından okunur."""

    kind: Literal["word_problem"]
    source_final_answer: Annotated[str, StringConstraints(min_length=1, max_length=40)]


class Computed(Record):
    """YKS tarzı sorular: cevap, verilerden bağımsız yazılmış bir ifadeyle yeniden hesaplanır."""

    kind: Literal["computed"]
    expression: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class AnswerKey(Record):
    """Sınav kaynaklı sorular: anahtar, resmî cevap anahtarındaki şıkkın değeridir."""

    kind: Literal["answer_key"]
    option: Literal["A", "B", "C", "D", "E"]


Problem = Annotated[
    Arithmetic | LinearEquation | Polynomial | WordProblem | Computed | AnswerKey,
    Field(discriminator="kind"),
]


class OriginalSource(Record):
    type: Literal["original"]
    author: Text
    note: Text
    rights: Literal["original_project_content"]


class ExternalSource(Record):
    type: Literal["external"]
    dataset: Text
    item: Text
    url: Annotated[str, StringConstraints(pattern=r"^https://", max_length=300)]
    license: Literal["MIT"]
    rights: Literal["third_party_licensed"]


class ExamSource(Record):
    """MEB deneme sınavları; metin görsel okumayla aktarılır, şıklar çıkarılır."""

    type: Literal["exam"]
    publisher: Text
    exam: Text
    item: Text
    url: Annotated[str, StringConstraints(pattern=r"^https://", max_length=300)]
    adaptation: Text | None
    rights: Literal["public_education_material"]


Source = Annotated[OriginalSource | ExternalSource | ExamSource, Field(discriminator="type")]


class Review(Record):
    checked_by: Text
    checked_on: date
    method: Literal["worked_solution_and_exact_calculation", "source_answer_key"]
    human_reviewed_by: Text | None
    human_reviewed_on: date | None

    @model_validator(mode="after")
    def paired_human_review(self) -> Self:
        if (self.human_reviewed_by is None) != (self.human_reviewed_on is None):
            raise ValueError("İnsan incelemesinde ad ve tarih birlikte girilmeli")
        return self


# YKS tarzı kümelerin konuları (TYT ve AYT müfredatı); hepsi `computed` problem kullanır.
YKS_TOPICS = {
    "number_problems": "PRB",
    "percent_profit": "YUZ",
    "divisibility": "SAY",
    "exponents_roots": "USK",
    "absolute_inequality": "ESI",
    "counting_probability": "OLS",
    "functions": "FON",
    "polynomials_quadratics": "PKD",
    "logarithms": "LOG",
    "sequences": "DIZ",
    "trigonometry": "TRG",
    "calculus": "ANA",
    "geometry": "GEO",
}
TOPIC_PREFIXES = {
    "arithmetic": "ARI",
    "linear_equation": "LIN",
    "polynomial": "POL",
    "word_problem": "GSM",
    **YKS_TOPICS,
}
QUESTION_ID = (
    r"^(DEV|EVAL)-(ARI|LIN|POL)-[0-9]{3}$|^GSM-[0-9]{4}$"
    rf"|^(YKSD|YKS)-({'|'.join(YKS_TOPICS.values())})-[0-9]{{3}}$"
    r"|^MEB-[0-9]{2}[TAM][0-9]{0,2}-[0-9]{2}$"
)
# Küme kimliği → (ayrım, soru kimliği öneki).
DATASETS = {
    "bmu-development": ("development", "DEV"),
    "bmu-evaluation": ("evaluation", "EVAL"),
    "gsm8k-sample": ("evaluation", "GSM"),
    "bmu-yks-development": ("development", "YKSD"),
    "bmu-yks-evaluation": ("evaluation", "YKS"),
    "meb-yks": ("evaluation", "MEB"),
}


class Question(Record):
    id: Annotated[str, Field(pattern=QUESTION_ID)]
    text: Text
    topic: Literal[
        "arithmetic",
        "linear_equation",
        "polynomial",
        "word_problem",
        "number_problems",
        "percent_profit",
        "divisibility",
        "exponents_roots",
        "absolute_inequality",
        "counting_probability",
        "functions",
        "polynomials_quadratics",
        "logarithms",
        "sequences",
        "trigonometry",
        "calculus",
        "geometry",
    ]
    difficulty: Literal["easy", "medium", "hard"]
    answer: Answer
    domain: Literal["real"]
    assumptions: Annotated[list[Text], Field(min_length=1)]
    problem: Problem
    worked_solution: Annotated[list[Text], Field(min_length=2)]
    source: Source
    review: Review

    @model_validator(mode="after")
    def consistent_topic(self) -> Self:
        exam = self.source.type == "exam"
        if exam != (self.problem.kind == "answer_key") or (
            exam and (self.topic not in YKS_TOPICS or self.review.method != "source_answer_key")
        ):
            raise ValueError("Sınav kaynaklı sorular şık anahtarı ve YKS konusu kullanır")
        if exam:
            return self
        prefix = TOPIC_PREFIXES[self.topic]
        kind = "computed" if self.topic in YKS_TOPICS else self.topic
        if kind != self.problem.kind or prefix not in self.id.split("-")[:2]:
            raise ValueError("Kimlik, konu ve hesaplama problemi uyuşmuyor")
        external = self.source.type == "external"
        if external != (self.topic == "word_problem") or external != (
            self.review.method == "source_answer_key"
        ):
            raise ValueError("Dış kaynak yalnız kaynak cevap anahtarlı sözel problemlerde olur")
        return self


class QuestionDataset(Record):
    # 1.1.0: YKS konuları, `algebraic` cevap ve `computed` problem.
    # 1.2.0: geometri, sınav kaynağı ve `answer_key` problem.
    schema_version: Literal["1.0.0", "1.1.0", "1.2.0"]
    dataset_id: Literal[
        "bmu-development",
        "bmu-evaluation",
        "gsm8k-sample",
        "bmu-yks-development",
        "bmu-yks-evaluation",
        "meb-yks",
    ]
    version: Version
    split: Literal["development", "evaluation"]
    questions: Annotated[list[Question], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_questions(self) -> Self:
        split, prefix = DATASETS[self.dataset_id]
        if self.split != split or any(q.id.split("-")[0] != prefix for q in self.questions):
            raise ValueError("Küme kimliği, ayrım ve soru kimlikleri uyuşmuyor")
        ids = [question.id for question in self.questions]
        texts = [" ".join(question.text.casefold().split()) for question in self.questions]
        if len(ids) != len(set(ids)):
            raise ValueError("Tekrarlanan soru kimliği")
        if len(texts) != len(set(texts)):
            raise ValueError("Tekrarlanan soru metni")
        return self


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DEFAULT_DATASET = DATA_DIR / "development/v1.0.0.json"
EVALUATION_DATASET = DATA_DIR / "evaluation/v1.0.0.json"
GSM8K_DATASET = DATA_DIR / "gsm8k/v1.0.0.json"
YKS_DEVELOPMENT_DATASET = DATA_DIR / "yks-development/v1.0.0.json"
MEB_DATASET = DATA_DIR / "meb-yks/v1.0.0.json"
DATASET_FILES = {
    "bmu-development": DEFAULT_DATASET,
    "bmu-evaluation": EVALUATION_DATASET,
    "gsm8k-sample": GSM8K_DATASET,
    "bmu-yks-development": YKS_DEVELOPMENT_DATASET,
    "meb-yks": MEB_DATASET,
}


def load_dataset(path: Path = DEFAULT_DATASET) -> QuestionDataset:
    return QuestionDataset.model_validate_json(path.read_text(encoding="utf-8"))
