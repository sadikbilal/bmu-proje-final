import base64
import io
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend import live, photo
from backend.main import app
from backend.photo import PhotoAttempt, PhotoConfig, PhotoError, matches_key, tally


def picture(size=(40, 20), mode="RGB", fmt="PNG", **save) -> str:
    output = io.BytesIO()
    Image.new(mode, size).save(output, fmt, **save)
    return base64.b64encode(output.getvalue()).decode()


def opened(data: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(data)))


def test_photo_is_shrunk_and_turned_upright_without_metadata():
    exif = Image.Exif()
    exif[0x0112] = 6  # telefon yan tutulmuş
    exif[0x010F] = "Telefon"
    image = opened(photo.normalize_image(picture((4000, 2000), fmt="JPEG", exif=exif)))
    assert image.size == (800, 1600) and image.format == "JPEG"
    assert not image.getexif()


def test_transparent_background_becomes_white():
    data = "data:image/png;base64," + picture(mode="RGBA")
    assert opened(photo.normalize_image(data)).getpixel((5, 5)) == (255, 255, 255)


@pytest.mark.parametrize("data", ["bu bir fotoğraf değil", base64.b64encode(b"x" * 90).decode()])
def test_broken_photo_is_rejected(data):
    with pytest.raises(PhotoError):
        photo.normalize_image(data)


def lines(*parts: dict, reason="stop") -> str:
    done = {"message": {"content": ""}, "done": True, "done_reason": reason, "eval_count": 9}
    return "\n".join(json.dumps(p) for p in [*({"message": m} for m in parts), done])


def solution(choice="", result="12") -> dict:
    return {"content": json.dumps({"steps": ["6·2 = 12"], "result": result, "choice": choice})}


@pytest.fixture
def ollama(monkeypatch):
    """Yanıtlayıcıyı kurar ve gönderilen istekleri toplar."""
    sent: list[dict] = []
    real = httpx.Client

    def install(answer):
        def reply(request):
            body = json.loads(request.content)
            sent.append(body)
            return httpx.Response(200, text=answer(body))

        monkeypatch.setattr(
            photo.httpx, "Client", lambda: real(transport=httpx.MockTransport(reply))
        )
        return sent

    return install


CONFIG = PhotoConfig("gorsel", budget=3)


def test_two_agreeing_solutions_are_enough(ollama):
    sent = ollama(lambda body: lines(solution("C")))
    result = photo.solve_photo("cmVzaW0=", config=CONFIG)
    assert (result.answer, result.votes, result.level) == ("C", 2, "anlaştı")
    assert len(sent) == 2 and sent[0]["messages"][1]["images"] == ["cmVzaW0="]


def test_third_solution_breaks_the_tie(ollama):
    ollama(lambda body: lines(solution("AB"[body["options"]["seed"] % 2])))
    result = photo.solve_photo("eA==", config=CONFIG)
    assert (result.answer, result.votes, result.level) == ("A", 2, "çoğunluk")
    assert [a.seed for a in result.attempts] == [0, 1, 2]


def test_no_majority_prefers_a_solution_that_finished_by_itself(ollama):
    def answer(body):
        seed = body["options"]["seed"]
        if seed == 0 and body["think"]:
            return lines(*[{"thinking": "x"}] * 9)
        return lines(solution("ABC"[seed]))

    ollama(answer)
    result = photo.solve_photo("eA==", config=CONFIG)
    assert result.level == "ayrıştı" and result.answer == "B"
    assert result.attempts[0].out_of_time and result.solution.seed == 1


def test_thinking_budget_ends_in_a_decision_from_the_notes(ollama):
    def answer(body):
        return lines(*[{"thinking": "not "}] * 9) if body["think"] else lines(solution("D"))

    sent = ollama(answer)
    result = photo.solve_photo("eA==", config=CONFIG)
    assert result.answer == "D" and all(a.out_of_time for a in result.attempts)
    decision = next(b for b in sent if not b["think"])
    assert "not not not" in decision["messages"][1]["content"]
    assert "not not not not" not in decision["messages"][1]["content"]
    assert decision["messages"][1]["images"] == ["eA=="]


def test_model_that_starts_writing_is_not_cut(ollama):
    ollama(lambda body: lines({"thinking": "a"}, {"thinking": "b"}, solution("E"), *[{}] * 9))
    assert not photo.solve_photo("eA==", config=CONFIG).attempts[0].out_of_time


def test_value_without_a_letter_is_matched_to_the_read_options(ollama):
    ollama(lambda body: lines(solution("", "0.5")))
    result = photo.solve_photo("eA==", config=CONFIG, options={"A": "2", "B": "1/2", "C": "3"})
    assert (result.answer, result.level) == ("B", "anlaştı")


def test_failed_attempts_do_not_become_answers(ollama):
    ollama(lambda body: lines({"content": "bozuk"}))
    result = photo.solve_photo("eA==", config=CONFIG)
    assert result.answer is None and result.solution is None and result.level == "ayrıştı"
    assert {a.status for a in result.attempts} == {"malformed_json"}


def test_open_answers_are_grouped_by_mathematical_equality():
    assert tally(["1/2", "3", "0.5"])[1] == 2
    assert tally([None, None]) == (None, 0)


@pytest.mark.parametrize(
    ("expected", "correct"), [("C", True), ("b)", False), ("0.5", True), ("7", False)]
)
def test_key_can_be_a_letter_or_a_value(expected, correct):
    attempt = PhotoAttempt("m", 0, 1.0, "success", choice="C", result="1/2")
    assert matches_key(attempt, expected) is correct


def test_endpoints_read_and_solve(monkeypatch):
    reading = photo.Reading(soru="x kaçtır?", sekil="Bir üçgen", siklar=["A) 1", "B) 2"])
    monkeypatch.setattr(photo, "read_photo", lambda image: reading)
    solved = photo.PhotoResult(
        "B",
        2,
        [PhotoAttempt("gorsel", s, 1.0, "success", "B", "2", ["Kenar 2 olur."]) for s in (0, 1)],
        2.0,
        "anlaştı",
    )
    seen = []
    monkeypatch.setattr(
        photo,
        "solve_photo",
        lambda image, text, options: seen.append((image, text, options)) or solved,
    )
    with TestClient(app) as client:
        body = client.post("/photo/read", json={"image": picture()}).json()
        assert body["text"] == "x kaçtır?\n\nŞekil: Bir üçgen\n\nA) 1\nB) 2"
        assert body["has_figure"] is True
        body = client.post(
            "/photo/solve",
            json={
                "image": picture(),
                "text": "  ",
                "read_text": "Kaçtır? A) 1 B) 2 C) 3",
                "expected": "B",
            },
        ).json()
        assert body["choice"] == "B" and body["correct"] is True and body["steps"]
        assert seen[0][2] == {"A": "1", "B": "2", "C": "3"}
        assert seen[0][1] is None and opened(seen[0][0]).format == "JPEG"
        reply = client.post("/photo/solve", json={"image": "x" * 40})
        assert reply.status_code == 422 and reply.json()["detail"]["code"] == "bad_photo"


def test_reading_uses_the_photo_model(monkeypatch):
    def post(self, url, json, timeout):
        assert json["model"] == photo.reader_model() and json["messages"][1]["images"] == ["eA=="]
        content = '{"soru": "2+2?", "sekil": "", "siklar": []}'
        return httpx.Response(
            200, json={"message": {"content": content}}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(httpx.Client, "post", post)
    assert live.current.get() is None
    assert photo.read_photo("eA==").as_text() == "2+2?"


def test_thinking_budget_can_be_set_from_the_environment(monkeypatch):
    monkeypatch.delenv("BMU_PHOTO_BUDGET", raising=False)
    assert PhotoConfig.from_env().budget == 9000
    monkeypatch.setenv("BMU_PHOTO_BUDGET", "5000")
    assert PhotoConfig.from_env().budget == 5000
