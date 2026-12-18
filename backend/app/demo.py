"""Portfolio demo: a fictional dataset, shared demo accounts and file restore (DEMO_MODE only).

    python -m app.demo ensure          # create what is missing, restore demo files (run at every start)
    python -m app.demo restore-files   # only put back missing demo files

Free hosting (Render Free) erases the local disk whenever the service sleeps, restarts or
redeploys, while the database (Neon) keeps every row. ``ensure`` therefore runs before the API
starts and

1. creates the fictional university, its three demo accounts and two conferences, or repairs them
   (reactivated, role restored, membership re-added) if a visitor changed them;
2. writes back the demo files that went missing: papers, posters, cover and logo. The files are
   generated here, deterministically, so a file is only written for a stored record whose checksum
   or file name matches the demo content;
3. adds demo papers, posters, front matter, cover and logo through the API itself (same validation,
   extraction and storage as a person using the site) when they are not there yet.

Nothing is ever deleted. Visitors' own uploads are left as they are; if their files vanished, book
generation in demo mode leaves those items out with a warning (app/book_generation.py).

All names, institutions and texts are invented. Accounts use the reserved example.com domain, and
their password comes from DEMO_PASSWORD (set in the host's dashboard, never stored in Git).
"""

from __future__ import annotations

import csv
import hashlib
import io
import sys
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.front_matter_storage import FrontMatterAssetStorage
from app.models import Conference, Document, Membership, Role, University, User
from app.paper_storage import PaperStorage
from app.poster_staging import PosterStaging
from app.security import hash_password, verify_password

UNIVERSITY_SLUG = "demo-institute"
UNIVERSITY_NAME = "Demo Institute of Technology"
ACCOUNTS = {
    "owner": "demo.owner@example.com",
    "editor": "demo.editor@example.com",
    "viewer": "demo.viewer@example.com",
}
RESEARCH_CONFERENCE = ("International Conference on Sustainable Computing (Demo)", 2026)
POSTER_CONFERENCE = ("Student Research Poster Day (Demo)", 2026)
AFFILIATION = "Department of Computer Engineering, Demo Institute of Technology (fictional)"
COVER_FILE = "demo-cover.png"
LOGO_FILE = "demo-logo.png"


def is_demo_account(email: str, settings: Settings | None = None) -> bool:
    settings = settings or get_settings()
    return bool(settings.demo_mode) and email.strip().lower() in ACCOUNTS.values()


# --------------------------------------------------------------------------- demo content


@dataclass(frozen=True)
class DemoPaper:
    filename: str
    title: str
    authors: tuple[str, ...]
    abstract: str
    keywords: tuple[str, ...]
    sections: tuple[tuple[str, str], ...]


PAPERS = (
    DemoPaper(
        "demo-paper-1-energy-aware-scheduling.pdf",
        "Energy-Aware Job Scheduling for a Campus Edge Cluster",
        ("Ira Deshmukh", "Kabir Anand"),
        "We describe a scheduler that delays non-urgent batch jobs on a small campus edge cluster "
        "until solar generation peaks. In a simulated semester the approach lowered grid energy use "
        "by an estimated eighteen percent while keeping interactive jobs within their deadlines.",
        ("edge computing", "scheduling", "renewable energy"),
        (
            ("1. Introduction", "Campus clusters run a mix of interactive coursework and long batch jobs. "
             "Many batch jobs can wait a few hours without harming anyone, which makes them a natural "
             "fit for times when on-site solar panels produce more than the campus consumes."),
            ("2. Method", "Each job declares a latest finish time. The scheduler forecasts solar output "
             "from the previous days and places flexible jobs in the sunniest feasible window, falling "
             "back to the earliest slot when no window exists."),
            ("3. Results", "On a replay of synthetic job traces the scheduler met every interactive "
             "deadline and moved most batch work into daylight hours. All data in this paper is invented "
             "for demonstration purposes."),
        ),
    ),
    DemoPaper(
        "demo-paper-2-crop-disease-detection.pdf",
        "Lightweight Crop Disease Detection on Low-Cost Phones",
        ("Meera Kulkarni", "Dev Joshi", "Sana Qureshi"),
        "A compact image classifier recognises five common leaf diseases on phones with two gigabytes "
        "of memory. Quantisation keeps the model under four megabytes, and a confidence threshold sends "
        "unclear photos to a human expert instead of guessing.",
        ("image classification", "agriculture", "mobile"),
        (
            ("1. Introduction", "Farmers often photograph damaged leaves but lack quick access to an "
             "expert. A model that runs on an inexpensive phone, without a data connection, can give a "
             "first answer in the field."),
            ("2. Model", "We fine-tune a small convolutional network and quantise its weights to eight "
             "bits. Photos below a confidence threshold are marked as unclear."),
            ("3. Evaluation", "On a held-out set of invented sample images the model reached high accuracy "
             "for the five classes it knows and correctly deferred most unfamiliar cases."),
        ),
    ),
    DemoPaper(
        "demo-paper-3-accessible-timetables.pdf",
        "Designing Accessible Digital Timetables for Students",
        ("Arjun Patel", "Nisha Rao"),
        "We redesigned a university timetable page with screen-reader users and students with low "
        "vision. Clear headings, a list view alongside the grid and adjustable text size reduced the "
        "time participants needed to find their next class.",
        ("accessibility", "user interface", "education"),
        (
            ("1. Introduction", "Timetables are usually drawn as dense grids. They look compact but are "
             "hard to navigate with a screen reader or at large zoom levels."),
            ("2. Design", "The new page offers the same information as a list grouped by day, keeps the "
             "grid for those who prefer it, and follows WCAG 2.1 contrast and focus guidelines."),
            ("3. Study", "Eight volunteers completed four tasks with both versions. Participants and "
             "results described here are fictional and serve only as demonstration content."),
        ),
    ),
)

POSTERS = (
    ("demo-poster-1.png", "Rainwater Harvesting Monitor with Low-Power Sensors", "Ishaan Mehra; Tara Singh", "Civil Engineering", (36, 94, 122)),
    ("demo-poster-2.png", "Peer Tutoring Matchmaker for First-Year Students", "Riya Bhatt; Omar Shaikh", "Computer Engineering", (122, 64, 36)),
    ("demo-poster-3.png", "Measuring Classroom Air Quality on a Budget", "Kavya Nair", "Environmental Science", (52, 110, 58)),
    ("demo-poster-4.png", "Open Data Dashboard for Campus Bus Routes", "Yash Trivedi; Lina Fernandes", "Information Technology", (88, 54, 120)),
)


def paper_pdf(paper: DemoPaper) -> bytes:
    """A small, deterministic PDF (invariant mode: no timestamps or random ids)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

    styles = getSampleStyleSheet()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, invariant=1, title=paper.title, author=", ".join(paper.authors))
    story = [
        Paragraph(paper.title, styles["Title"]),
        Paragraph(", ".join(paper.authors), styles["Heading3"]),
        Paragraph(AFFILIATION, styles["Normal"]),
        Spacer(1, 18),
        Paragraph("Abstract", styles["Heading2"]),
        Paragraph(paper.abstract, styles["BodyText"]),
        Paragraph("Keywords: " + ", ".join(paper.keywords), styles["Italic"]),
        Spacer(1, 12),
    ]
    for number, (heading, text) in enumerate(paper.sections):
        if number == 2:
            story.append(PageBreak())
        story.append(Paragraph(heading, styles["Heading2"]))
        for _ in range(3):
            story.append(Paragraph(text, styles["BodyText"]))
    story += [Spacer(1, 12), Paragraph("References", styles["Heading2"]),
              Paragraph("[1] Fictional reference used for demonstration only.", styles["BodyText"])]
    doc.build(story)
    return buffer.getvalue()


def _picture(size: tuple[int, int], color: tuple[int, int, int], lines: list[str]) -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", size, (246, 244, 239))
    draw = ImageDraw.Draw(image)
    width, height = size
    draw.rectangle([0, 0, width, height // 5], fill=color)
    for index in range(6):
        top = height // 4 + index * height // 9
        draw.rectangle([width // 10, top, width - width // 10, top + height // 14], outline=color, width=4)
    y = 24
    for line in lines:
        draw.text((32, y), line, fill=(255, 255, 255))
        y += 22
    out = io.BytesIO()
    image.save(out, "PNG", optimize=False)
    return out.getvalue()


def poster_png(filename: str, title: str, color: tuple[int, int, int]) -> bytes:
    return _picture((900, 1270), color, ["DEMO POSTER (fictional)", title])


def cover_png() -> bytes:
    """An abstract background for the demo cover: deep blue with soft concentric rings."""
    from PIL import Image, ImageDraw

    width, height = 1240, 1754
    image = Image.new("RGB", (width, height), (19, 41, 68))
    draw = ImageDraw.Draw(image)
    for ring in range(14, 0, -1):
        radius = ring * 120
        shade = (19 + (15 - ring) * 3, 41 + (15 - ring) * 5, 68 + (15 - ring) * 6)
        draw.ellipse([width - radius, height - radius, width + radius, height + radius], fill=shade)
    out = io.BytesIO()
    image.save(out, "PNG", optimize=False)
    return out.getvalue()


def logo_png() -> bytes:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (400, 400), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    draw.ellipse([40, 40, 360, 360], outline=(30, 58, 95), width=24)
    draw.text((150, 190), "DEMO", fill=(30, 58, 95))
    out = io.BytesIO()
    image.save(out, "PNG", optimize=False)
    return out.getvalue()


def poster_csv() -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["title", "authors", "filename", "page", "abstract", "department"])
    for page, (filename, title, authors, department, _) in enumerate(POSTERS, start=1):
        writer.writerow([title, authors, filename, page, f"A fictional student project: {title.lower()}.", department])
    return out.getvalue().encode()


def demo_files() -> dict[str, bytes]:
    """Every demo file by name. Generated on demand; the same bytes every time."""
    files = {paper.filename: paper_pdf(paper) for paper in PAPERS}
    files.update({name: poster_png(name, title, color) for name, title, _, _, color in POSTERS})
    files[COVER_FILE] = cover_png()
    files[LOGO_FILE] = logo_png()
    return files


FRONT_MATTER = {
    "research-paper": {
        "meta": {
            "name": "Proceedings of the International Conference on Sustainable Computing (Demo)",
            "yearEd": "2026",
            "publisher": "Demo Institute of Technology Press (fictional)",
            "venue": "Demo Institute of Technology",
            "date": "12-13 March 2026",
            "editors": "Ira Deshmukh, Arjun Patel",
        },
        "fm": {
            "cover": {"title": "Sustainable Computing 2026", "year": "2026", "org": UNIVERSITY_NAME},
            "title": {"pre": "Proceedings of the", "title": "International Conference on Sustainable Computing",
                      "year": "2026", "by": "Edited by Ira Deshmukh and Arjun Patel", "org": UNIVERSITY_NAME},
            "org": {"text": "Conference Chair\nProf. Ira Deshmukh\n\nOrganising Secretary\nDr. Kabir Anand"},
            "tpc": {"text": "Programme Committee\nDr. Meera Kulkarni\nDr. Arjun Patel\nProf. Nisha Rao"},
            "preface": {"text": "This volume is a demonstration of ConferenceBookManager. Every paper, name, "
                        "institution and result in it is fictional and was generated for the demo.\n\n"
                        "The book shows how original PDF papers, front matter, a contents page and a cover "
                        "are assembled into one print-ready file."},
        },
    },
    "poster": {
        "meta": {"name": "Student Research Poster Day (Demo)", "yearEd": "2026", "venue": "Demo Institute of Technology",
                 "date": "20 March 2026", "editors": "Poster Day Committee"},
        "fm": {
            "cover": {"title": "Student Research Poster Day", "year": "2026", "org": UNIVERSITY_NAME},
            "title": {"pre": "Book of Posters", "title": "Student Research Poster Day", "year": "2026",
                      "by": "Poster Day Committee", "org": UNIVERSITY_NAME},
            "preface": {"text": "A demonstration poster book. All posters, names and projects are fictional."},
        },
    },
}


# --------------------------------------------------------------------------- ensure


@dataclass
class Report:
    created: list[str] = field(default_factory=list)
    repaired: list[str] = field(default_factory=list)
    restored_files: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        out = [f"created: {item}" for item in self.created]
        out += [f"repaired: {item}" for item in self.repaired]
        out += [f"restored file: {item}" for item in self.restored_files]
        return out or ["demo data already complete"]


class DemoSetupError(RuntimeError):
    pass


def _require(settings: Settings) -> None:
    if not settings.demo_mode:
        raise DemoSetupError("DEMO_MODE is off. The demo dataset is only created on a demo deployment.")
    if len(settings.demo_password) < 12:
        raise DemoSetupError("Set DEMO_PASSWORD (12+ characters) in the host's environment settings.")


def ensure_accounts(db: Session, settings: Settings, report: Report) -> tuple[University, dict[str, Conference]]:
    university = db.scalar(select(University).where(University.slug == UNIVERSITY_SLUG))
    if university is None:
        university = University(name=UNIVERSITY_NAME, slug=UNIVERSITY_SLUG, is_active=True)
        db.add(university)
        db.flush()
        report.created.append(f"university {UNIVERSITY_NAME}")
    elif not university.is_active:
        university.is_active = True
        report.repaired.append("university reactivated")

    users = {role: db.scalar(select(User).where(User.email == email)) for role, email in ACCOUNTS.items()}
    owner = users["owner"]
    # One bcrypt check per start (the free plan's CPU is slow): if the owner's password no longer
    # matches DEMO_PASSWORD, the password was changed in the dashboard, so all three are updated.
    rehash = owner is not None and not verify_password(settings.demo_password, owner.password_hash)
    password_hash = None
    for role, email in ACCOUNTS.items():
        user = users[role]
        new_account = user is None
        if new_account:
            password_hash = password_hash or hash_password(settings.demo_password)
            user = User(email=email, password_hash=password_hash)
            db.add(user)
            db.flush()
            users[role] = user
            report.created.append(f"account {email} ({role})")
        else:
            if rehash:
                password_hash = password_hash or hash_password(settings.demo_password)
                user.password_hash = password_hash
                user.token_version = (user.token_version or 0) + 1
                report.repaired.append(f"password of {email} set from DEMO_PASSWORD")
            if not user.is_active:
                user.is_active = True
                report.repaired.append(f"account {email} reactivated")
        membership = db.scalar(select(Membership).where(Membership.user_id == user.id))
        if membership is None:
            db.add(Membership(university_id=university.id, user_id=user.id, role=getattr(Role, role.upper()).value))
            if not new_account:
                report.repaired.append(f"membership of {email} restored")
        elif membership.university_id != university.id or membership.role != getattr(Role, role.upper()).value:
            membership.university_id = university.id
            membership.role = getattr(Role, role.upper()).value
            report.repaired.append(f"role of {email} restored to {role}")

    conferences: dict[str, Conference] = {}
    for key, (title, year) in (("research", RESEARCH_CONFERENCE), ("poster", POSTER_CONFERENCE)):
        conference = db.scalar(select(Conference).where(Conference.university_id == university.id, Conference.title == title))
        if conference is None:
            conference = Conference(university_id=university.id, title=title, year=year, is_active=True)
            db.add(conference)
            db.flush()
            report.created.append(f"conference {title}")
        elif not conference.is_active:
            conference.is_active = True
            report.repaired.append(f"conference {title} reactivated")
        conferences[key] = conference
    db.commit()
    return university, conferences


def restore_files(db: Session, settings: Settings, report: Report, files: dict[str, bytes] | None = None) -> None:
    """Write back demo files whose records exist but whose files are gone. Never deletes anything."""
    university = db.scalar(select(University).where(University.slug == UNIVERSITY_SLUG))
    if university is None:
        return
    files = files if files is not None else demo_files()
    by_hash = {hashlib.sha256(data).hexdigest(): (name, data) for name, data in files.items()}
    root = settings.paper_storage_dir
    resolvers = {
        "research_paper": PaperStorage(root, settings.paper_max_upload_bytes).path_for,
        "poster": PosterStaging(root).final_path,
        "formatting_template_cover": FrontMatterAssetStorage(root, settings.paper_max_upload_bytes).path_for,
        "formatting_template_header_logo": FrontMatterAssetStorage(root, settings.header_logo_max_upload_bytes).path_for,
    }
    documents = db.scalars(select(Document).where(Document.university_id == university.id, Document.kind.in_(resolvers)))
    changed = False
    for document in documents:
        try:
            path: Path = resolvers[document.kind](document.storage_key)
        except Exception:  # an invalid reference is left alone
            continue
        if path.is_file():
            continue
        match = by_hash.get(document.sha256)
        if match is None and document.original_filename in files:
            # Same demo file, generated by a different library version: store it and its new checksum.
            data = files[document.original_filename]
            match = (document.original_filename, data)
            document.sha256 = hashlib.sha256(data).hexdigest()
            document.file_size = len(data)
            changed = True
        if match is None:
            continue  # a visitor's own upload: it cannot be recreated
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".restoring")
        temporary.write_bytes(match[1])
        temporary.replace(path)
        report.restored_files.append(document.original_filename)
    if changed:
        db.commit()


def ensure_content(db: Session, settings: Settings, client, conferences: dict[str, Conference], report: Report) -> None:  # type: ignore[no-untyped-def]
    """Add the demo papers, posters, front matter, cover and logo through the API when missing."""
    files = demo_files()
    headers = {}
    if settings.proxy_shared_secret.strip():
        headers["X-Origin-Secret"] = settings.proxy_shared_secret.strip()
    login = client.post("/auth/login", json={"email": ACCOUNTS["owner"], "password": settings.demo_password}, headers=headers)
    if login.status_code != 200:
        raise DemoSetupError(f"The demo owner could not sign in ({login.status_code}).")
    auth = {**headers, "Authorization": f"Bearer {login.json()['access_token']}"}

    def ok(response, what: str):  # type: ignore[no-untyped-def]
        if response.status_code >= 400:
            raise DemoSetupError(f"{what} failed ({response.status_code}): {response.text[:300]}")
        return response

    research = conferences["research"].id
    existing = {
        name for name in db.scalars(
            select(Document.original_filename).where(Document.conference_id == research, Document.kind == "research_paper")
        )
    }
    added = []
    for paper in PAPERS:
        if paper.filename in existing:
            continue
        uploaded = ok(client.post(f"/conferences/{research}/papers", headers=auth,
                                  files={"file": (paper.filename, files[paper.filename], "application/pdf")}), f"upload {paper.filename}")
        paper_id = uploaded.json()["id"]
        ok(client.post(f"/conferences/{research}/papers/{paper_id}/process", headers=auth), f"extract {paper.filename}")
        review = {"title": paper.title, "authors": list(paper.authors), "author_emails": [], "author_affiliations": [],
                  "affiliations": [AFFILIATION], "abstract": paper.abstract, "keywords": list(paper.keywords)}
        ok(client.patch(f"/conferences/{research}/papers/{paper_id}", headers=auth, json=review), f"review {paper.filename}")
        ok(client.post(f"/conferences/{research}/papers/{paper_id}/finalize", headers=auth), f"finalize {paper.filename}")
        added.append(paper.filename)
        report.created.append(f"paper {paper.filename}")

    posters = conferences["poster"].id
    has_posters = db.scalar(select(Document.id).where(Document.conference_id == posters, Document.kind == "poster").limit(1))
    if has_posters is None:
        batch = ok(client.post(f"/conferences/{posters}/poster-imports", headers=auth), "start poster import").json()["batch_id"]
        images = [("files", (name, files[name], "image/png")) for name, *_ in POSTERS]
        ok(client.post(f"/conferences/{posters}/poster-imports/{batch}/images", headers=auth, files=images), "stage posters")
        ok(client.post(f"/conferences/{posters}/poster-imports/{batch}/csv", headers=auth,
                       files={"file": ("demo-posters.csv", poster_csv(), "text/csv")}), "poster details")
        ok(client.post(f"/conferences/{posters}/poster-imports/{batch}/commit", headers=auth), "commit posters")
        report.created.append(f"{len(POSTERS)} posters")

    for book_type, conference_id in (("research-paper", research), ("poster", posters)):
        current = ok(client.get(f"/conferences/{conference_id}/front-matter?book_type={book_type}", headers=auth), "read front matter").json()
        # Reading the front matter creates a record prefilled from the conference; the demo text
        # goes in while the preface is still empty.
        if not current["fm"].get("preface", {}).get("text"):
            ok(client.put(f"/conferences/{conference_id}/front-matter?book_type={book_type}", headers=auth,
                          json=FRONT_MATTER[book_type]), f"front matter ({book_type})")
            report.created.append(f"front matter ({book_type})")
        template = ok(client.get(f"/conferences/{conference_id}/formatting-template?book_type={book_type}", headers=auth),
                      "read template").json()["settings"]
        if not template.get("cover_image_id"):
            ok(client.post(f"/conferences/{conference_id}/formatting-template/cover-image?book_type={book_type}", headers=auth,
                           files={"file": (COVER_FILE, files[COVER_FILE], "image/png")}), f"cover ({book_type})")
            report.created.append(f"cover picture ({book_type})")
        if not template.get("header_left_logo_asset_id"):
            ok(client.post(f"/conferences/{conference_id}/formatting-template/header-logo/left?book_type={book_type}", headers=auth,
                           files={"file": (LOGO_FILE, files[LOGO_FILE], "image/png")}), f"logo ({book_type})")
            report.created.append(f"header logo ({book_type})")


def ensure(db: Session, client, settings: Settings | None = None) -> Report:  # type: ignore[no-untyped-def]
    settings = settings or get_settings()
    _require(settings)
    report = Report()
    _, conferences = ensure_accounts(db, settings, report)
    restore_files(db, settings, report)
    ensure_content(db, settings, client, conferences, report)
    return report


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else ""
    if command not in ("ensure", "restore-files"):
        print(__doc__)
        return 2
    from fastapi.testclient import TestClient

    from app.database import SessionLocal
    from app.main import app

    settings = get_settings()
    try:
        with SessionLocal() as db:
            if command == "restore-files":
                _require(settings)
                report = Report()
                restore_files(db, settings, report)
            else:
                # In-process requests: no network, no lifespan (the job worker is not started here).
                report = ensure(db, TestClient(app), settings)
    except DemoSetupError as exc:
        print(f"demo setup failed: {exc}", file=sys.stderr)
        return 1
    for line in report.lines():
        print(f"demo: {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
