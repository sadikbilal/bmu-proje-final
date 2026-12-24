import json

import httpx
import pytest

from backend import cascade
from backend.cascade import CascadeConfig, decide
from backend.options import LETTER_NOTE, choose_option, text_options
from backend.providers.models import QuestionInput

TEXT = "Buna göre x kaçtır?\n\nA) 1/2\nB) 2*sqrt(3)\nC) 0,25\nD) x < 3\nE) 12"


def test_options_are_found_in_lines_and_in_one_row():
    assert text_options(TEXT) == {
        "A": "1/2",
        "B": "2*sqrt(3)",
        "C": "0,25",
        "D": "x < 3",
        "E": "12",
    }
    assert text_options("Kaçtır? A) 5 B) 7 C) 9 D) 11 E) 13")["E"] == "13"


@pytest.mark.parametrize(
    "text",
    [
        "2 + 2 kaçtır?",
        "A(2, 3) ve B(4, 5) noktaları veriliyor. |AB| kaçtır?",
        "f(A) ile (A) kümesi ve (B) kümesi veriliyor.",
        "A) 1 C) 2 B) 3",
    ],
)
def test_plain_text_is_not_mistaken_for_options(text):
    assert text_options(text) == {}


@pytest.mark.parametrize(
    ("answer", "letter"),
    [
        ("0.5", "A"),
        ("sqrt(12)", "B"),
        ("0.25", "C"),
        ("x<3", "D"),
        ("E", "E"),
        ("E) 12", "E"),
        ("7", None),
        (None, None),
    ],
)
def test_answer_is_matched_to_an_option(answer, letter):
    assert choose_option(answer, text_options(TEXT)) == letter


def test_letters_can_be_unanimous():
    assert decide(["C", "C", "C"]).unanimous
    split = decide(["B", "C", "B"])
    assert not split.unanimous and (split.answer, split.votes) == ("B", 2)
    assert not decide(["C", None, "C"]).unanimous


def test_value_and_letter_answers_meet_on_the_same_option(monkeypatch):
    sent = []

    def reply(request):
        body = json.loads(request.content)
        sent.append(body["messages"][-1]["content"])
        answer = ["E", "12", "12.0"][body["options"]["seed"]]
        content = json.dumps({"restatement": "r", "steps": ["s"], "final_answer": answer})
        return httpx.Response(200, json={"message": {"content": content}, "done_reason": "stop"})

    real = httpx.Client
    monkeypatch.setattr(cascade.httpx, "Client", lambda: real(transport=httpx.MockTransport(reply)))
    question = QuestionInput(id="CUSTOM-001", text=TEXT, domain="real", assumptions=())
    result = cascade.solve(question, CascadeConfig())
    assert result.final_answer == "E" and not result.escalated
    assert all(LETTER_NOTE in text for text in sent)
