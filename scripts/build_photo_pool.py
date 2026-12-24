"""Sitedeki fotoğraflı soru havuzunu hazırlar: soruları PDF'ten keser, `havuz.json` yazar.

Kitaplar ve kesim bilgisi (`hepsi.json`) yalnız yerelde, `data/local/ogm` altındadır; soruların
hakları ÖSYM ve MEB'e aittir, depoya girmez. PyMuPDF yalnız bu betik için gerekir:

    uv run --with pymupdf python -m scripts.build_photo_pool
"""

import json
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path("data/local/ogm")
FOLDER = ROOT / "soru"
RESULTS = Path("experiments/results")


def question_id(cut: dict) -> str:
    exam = "T" if "tyt" in cut["kitap"] else "A"
    if cut["deneme"]:
        return f"M-{exam}{cut['deneme']:02d}-{cut['no']:02d}"
    return f"C-{exam}{(cut['yil'] or '0000')[:4]}-{cut['no']:03d}"


def clean_text(text: str) -> str:
    """PDF metni yalnız arama ve liste içindir; çözümde görsel kullanılır."""
    text = re.sub(r"[\ue000-\uf8ff]", " ", text)
    text = re.sub(r"20\d\d-(TYT|AYT)\s*$", "", text.strip())
    text = re.sub(r"^\s*\d{1,3}\.\s*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def cut_images(job: tuple[str, list[dict]]) -> int:
    import pymupdf

    book, cuts = job
    pymupdf.TOOLS.mupdf_display_errors(False)
    document = pymupdf.open(ROOT / f"{book}.pdf")
    for cut in cuts:
        page, area = document[cut["sayfa"] - 1], pymupdf.Rect(cut["rect"])
        if not cut["deneme"]:  # altta yazan sınav yılını dışarıda bırak
            label = page.search_for(cut["yil"], clip=area)
            if label:
                area.y1 = label[-1].y0 - 2
        page.get_pixmap(dpi=200, clip=area).save(FOLDER / "img" / f"{question_id(cut)}.png")
    return len(cuts)


def main() -> None:
    keys = json.loads((FOLDER / "sorular.json").read_text(encoding="utf-8"))
    cuts = {
        question_id(c): c
        for c in json.loads((FOLDER / "hepsi.json").read_text(encoding="utf-8"))
        if question_id(c) in keys
    }
    # Ölçülen sorularda şekil bilgisi modelin okumasından, kalanlarda PDF'teki çizimden gelir.
    measured = {}
    for path in RESULTS.glob("photo-20*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            measured[row["id"]] = row["route"] == "fotoğraf"
    pool = [
        {
            "id": key,
            "source": "mebi" if cut["deneme"] else "yks",
            "exam": "TYT" if "tyt" in cut["kitap"] else "AYT",
            "year": None if cut["deneme"] else int(cut["yil"][:4]),
            "trial": cut["deneme"],
            "number": cut["no"],
            "has_figure": measured.get(key, cut["sekil"] > 0),
            "answer": keys[key]["cevap"],
            "text": clean_text(cut["metin"]),
        }
        for key, cut in cuts.items()
    ]
    pool.sort(key=lambda q: (q["source"] != "yks", -(q["year"] or 0), q["exam"] != "TYT", q["id"]))
    (FOLDER / "img").mkdir(exist_ok=True)
    missing: dict[str, list[dict]] = {}
    for key, cut in cuts.items():
        if not (FOLDER / "img" / f"{key}.png").exists():
            missing.setdefault(cut["kitap"], []).append(cut)
    with ProcessPoolExecutor(5) as workers:
        drawn = sum(workers.map(cut_images, missing.items()))
    (FOLDER / "havuz.json").write_text(json.dumps(pool, ensure_ascii=False), encoding="utf-8")
    print(f"{len(pool)} soru, {sum(q['has_figure'] for q in pool)} şekilli, {drawn} görsel kesildi")


if __name__ == "__main__":
    main()
