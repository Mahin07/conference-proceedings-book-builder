"""Every endpoint that serves a stored file, checked across universities (IDOR).

One university uploads a paper, a cover picture, a header logo and a committee photo, and builds
a book. The owner of a second university then asks for each of those files with the first
university's ids: every request must answer 404 (not 403, so ids cannot be probed), and the first
university's own owner must still get each file.
"""

from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy.orm import Session

from factories import auth_headers, create_conference, register_university, university_id_for

PNG = "image/png"


def _png() -> bytes:
    out = BytesIO()
    Image.new("RGB", (40, 30), (20, 90, 160)).save(out, format="PNG")
    return out.getvalue()


def _pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def test_stored_files_are_invisible_to_another_university(client: TestClient, db: Session) -> None:
    owner = register_university(client, "alpha")
    intruder = register_university(client, "beta")
    conference = create_conference(db, university_id=university_id_for(client, owner), external_id="alpha-files").id
    base = f"/conferences/{conference}"
    h = auth_headers(owner)

    paper = client.post(f"{base}/papers", headers=h, files={"file": ("paper.pdf", _pdf(), "application/pdf")})
    assert paper.status_code == 201, paper.text
    paper_id = paper.json()["id"]
    assert client.post(f"{base}/formatting-template/cover-image", params={"book_type": "research-paper"}, headers=h, files={"file": ("cover.png", _png(), PNG)}).status_code == 200
    assert client.post(f"{base}/formatting-template/header-logo/left", params={"book_type": "research-paper"}, headers=h, files={"file": ("logo.png", _png(), PNG)}).status_code == 200
    photo = client.post(f"{base}/front-matter/committee-image", params={"book_type": "research-paper"}, headers=h, files={"file": ("committee.png", _png(), PNG)})
    assert photo.status_code == 200, photo.text
    asset_id = photo.json()["id"]
    review = {"title": "Alpha paper", "authors": ["A. One"], "author_emails": [], "author_affiliations": [], "affiliations": [], "abstract": "", "keywords": []}
    assert client.patch(f"{base}/papers/{paper_id}", headers=h, json=review).status_code == 200
    assert client.post(f"{base}/papers/{paper_id}/finalize", headers=h).status_code == 200
    built = client.post(f"{base}/books/research-paper/generate", headers=h, json={})
    assert built.status_code in (200, 201), built.text
    download_id = built.json()["id"]

    file_urls = [
        f"{base}/papers/{paper_id}/file",
        f"{base}/papers/{paper_id}",
        f"{base}/formatting-template/cover-image?book_type=research-paper",
        f"{base}/formatting-template/header-logo/left?book_type=research-paper",
        f"{base}/front-matter/assets/{asset_id}",
        f"{base}/downloads/{download_id}",
        f"{base}/downloads",
        f"{base}/books/research-paper/preview",
        f"{base}/history",
    ]
    for url in file_urls:
        assert client.get(url, headers=h).status_code == 200, f"owner cannot read {url}"
        answer = client.get(url, headers=auth_headers(intruder))
        assert answer.status_code == 404, f"{url} answered {answer.status_code} to another university"

    # Writes and deletes with the first university's ids are refused the same way.
    other = auth_headers(intruder)
    assert client.delete(f"{base}/downloads/{download_id}", headers=other).status_code == 404
    assert client.delete(f"{base}/papers/{paper_id}", headers=other).status_code == 404
    assert client.delete(f"{base}/formatting-template/cover-image?book_type=research-paper", headers=other).status_code == 404
    assert client.patch(f"{base}/papers/{paper_id}", headers=other, json=review).status_code == 404
    # ...and nothing was removed.
    assert client.get(f"{base}/downloads/{download_id}", headers=h).status_code == 200
    assert client.get(f"{base}/papers/{paper_id}/file", headers=h).status_code == 200


def test_file_endpoints_need_a_session(client: TestClient, db: Session) -> None:
    owner = register_university(client, "alpha")
    conference = create_conference(db, university_id=university_id_for(client, owner), external_id="alpha-anon").id
    for url in (
        f"/conferences/{conference}/downloads",
        f"/conferences/{conference}/papers",
        f"/conferences/{conference}/formatting-template/cover-image?book_type=research-paper",
        f"/conferences/{conference}/front-matter",
    ):
        assert client.get(url).status_code == 401, url
