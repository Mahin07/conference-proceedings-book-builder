"""The Poster Book PDF renderer, tested on its own (needs only reportlab, Pillow and pypdf)."""

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader

from app.poster_book_pdf import BookData, Options, PosterRow, build_pages, chunk_text, render_poster_book, safe, to_roman

FRONT = {
    "cover": {"title": "Cover Title", "year": "2026", "org": "Org"},
    "title": {"pre": "Proceedings of the", "title": "Title Page Heading", "year": "2026", "by": "Edited by A", "org": "Org\nCity"},
    "org": {"text": "# Chairs\nDr. A | Chair"},
    "tpc": {"text": "Dr. X\nDr. Y"},
    "preface": {"text": "\n".join(f"Paragraph {i}. " + "Words go here. " * 40 for i in range(12))},
    "toc": {"heading": "Contents", "ovr": {"2": "Overridden contents title"}},
}


def _image(path: Path, size: tuple[int, int] = (800, 1100), fmt: str = "PNG") -> Path:
    Image.new("RGB", size, (30, 90, 160)).save(path, fmt)
    return path


def _book(tmp_path: Path, count: int = 4, front: dict | None = FRONT) -> BookData:
    posters = [
        PosterRow(f"Poster {i} title", "A. One; B. Two", "Physics", "An abstract. " * 20, i, _image(tmp_path / f"p{i}.png"))
        for i in range(1, count + 1)
    ]
    return BookData("Conf", 2026, "Org", {"publisher": "Press", "venue": "Dhaka", "date": "March", "isbn": "978-0"}, front, {"footer_text": "Footer"}, posters)


def test_every_poster_is_an_image_page_then_an_information_page(tmp_path: Path) -> None:
    kinds = [page.kind for page in build_pages(_book(tmp_path), Options())]
    first = kinds.index("poster")
    assert first % 2 == 1  # posters open on a left-hand page
    assert kinds[first : first + 8] == ["poster", "info"] * 4
    assert kinds[0] == "cover" and kinds[-1] == "back" and len(kinds) % 2 == 0


def test_the_pdf_has_the_expected_pages_and_text(tmp_path: Path) -> None:
    pdf, count = render_poster_book(_book(tmp_path))
    reader = PdfReader(BytesIO(pdf))
    assert len(reader.pages) == count
    text = [page.extract_text() for page in reader.pages]
    assert "Cover Title" in " ".join(text[0].split())
    assert any("Overridden contents title" in page for page in text)
    info = next(page for page in text if "Poster 3 title" in page and "Conference details" in page)
    assert "A. One" in info and "Physics" in info and "Dhaka" in info


def test_page_size_is_a4(tmp_path: Path) -> None:
    pdf, _ = render_poster_book(_book(tmp_path, 1))
    box = PdfReader(BytesIO(pdf)).pages[0].mediabox
    assert round(float(box.width)) == 595 and round(float(box.height)) == 842


def test_options_remove_front_matter_and_covers(tmp_path: Path) -> None:
    _, count = render_poster_book(_book(tmp_path, 3), Options(include_front_matter=False, include_covers=False))
    assert count == 6


def test_a_book_without_front_matter_data_still_renders(tmp_path: Path) -> None:
    _, count = render_poster_book(_book(tmp_path, 2, front=None))
    assert count == 6  # cover, two poster spreads, back cover


def test_unreadable_image_does_not_fail_the_book(tmp_path: Path) -> None:
    data = _book(tmp_path, 2)
    (tmp_path / "p1.png").write_bytes(b"not an image")
    pdf, count = render_poster_book(data)
    assert len(PdfReader(BytesIO(pdf)).pages) == count


def test_outline_lists_sections_and_posters(tmp_path: Path) -> None:
    reader = PdfReader(BytesIO(render_poster_book(_book(tmp_path))[0]))
    top = [item.title for item in reader.outline if not isinstance(item, list)]
    assert top[0] == "Front cover" and "Posters" in top and top[-1] == "Back cover"


def test_helpers() -> None:
    assert [to_roman(n) for n in (1, 4, 6, 9, 12)] == ["i", "iv", "vi", "ix", "xii"]
    assert chunk_text("", 100) == []
    parts = chunk_text("\n".join("x" * 60 for _ in range(10)), 150)
    assert len(parts) > 1 and all(len(part) <= 150 + 62 for part in parts)
    assert safe("café – 漢", False) == "café – ?" and safe("café – 漢", True) == "café – 漢"


@pytest.mark.parametrize("family", ["serif", "sans"])
def test_both_font_families_render(tmp_path: Path, family: str) -> None:
    data = _book(tmp_path, 1)
    data.template = {"paper_font_family": family}
    pdf, _ = render_poster_book(data)
    assert pdf.startswith(b"%PDF")
