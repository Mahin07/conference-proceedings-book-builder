"""Renders a Poster Book as a print-ready A4 PDF.

This module is plain Python (reportlab + Pillow). It knows nothing about the database or the web
framework: it receives already-loaded data and returns PDF bytes, so it can be tested on its own.

Page order matches the on-screen Preview and Structure screens exactly:
cover, then front matter (title page, committee, preface, contents), then each poster as a
spread (image on the left page, its details on the right page), then the back cover. A blank page
is added when needed so posters open on a left-hand page and the back cover lands on its own.
"""

from __future__ import annotations

import io
import os
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image
from reportlab import rl_config
from reportlab.lib.colors import Color, HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph

# reportlab wraps every embedded JPEG in ASCII85 by default: ~25% larger output and a CPU-heavy encode
# (pure Python when the C accelerator is absent). The JPEG bytes are embedded unchanged either way, so
# image quality is identical. Set once at import (not per render) so concurrent renders cannot race on it.
rl_config.useA85 = 0

MM = 72 / 25.4
PAGE_W, PAGE_H = A4
PREFACE_CHARS = 2300
CONTENTS_PER_PAGE = 16
# Must equal the frontend cap in lib/poster-book-pages.ts. FRONT_MATTER_TEXT_MAX_CHARS (schemas.py) is chosen so
# valid text can never exceed this: every chunk but the last holds at least ~PREFACE_CHARS/2 characters.
MAX_PREFACE_PAGES = 60
INK = HexColor("#111111")
MUTED = HexColor("#555555")
RULE = HexColor("#d8d8d4")
CHIP_BG = HexColor("#e1ecfb")
CHIP_FG = HexColor("#1d4f9c")

TEMPLATE_DEFAULTS: dict = {
    "page_top": 18, "page_bottom": 28, "page_side": 20, "paper_font_family": "serif",
    "paper_title_size": 14, "paper_body_size": 10, "paper_line_spacing": 1.4,
    "header_on": True, "header_conf": "", "header_org": "", "header_year": "", "header_rule": True,
    "header_logos": True, "header_left_logo": True, "header_center_logo": True, "header_right_logo": True,
    "header_logo_size": 14, "footer_on": True, "footer_text": "", "footer_position": "outer", "footer_rule": True,
    "toc_leaders": True, "toc_numbers": True, "toc_size": 10, "cover_title_size": 28, "cover_text_size": 12,
    "cover_text_align": "center", "cover_overlay": 45,
}


@dataclass
class PosterRow:
    title: str
    authors: str = ""
    department: str = ""
    abstract: str = ""
    number: int | None = None  # the CSV "page" column, shown as the poster number
    image_path: Path | None = None


@dataclass
class BookData:
    conference_title: str
    conference_year: int
    conference_org: str = ""
    meta: dict = field(default_factory=dict)  # book metadata (publisher, venue, date, isbn, ...)
    front: dict | None = None  # front matter content ("fm"); None leaves the front pages out
    template: dict = field(default_factory=dict)  # formatting template settings
    posters: list[PosterRow] = field(default_factory=list)
    cover_image: Path | None = None
    logos: dict[str, Path] = field(default_factory=dict)  # "left" | "center" | "right"


@dataclass
class Options:
    include_front_matter: bool = True
    include_covers: bool = True


@dataclass
class Page:
    kind: str  # cover | title | committee | preface | contents | poster | info | blank | back
    label: str = ""
    poster: PosterRow | None = None
    pos: int = 0
    text: str = ""
    part: int = 1
    parts: int = 1
    items: list[tuple[str, str]] = field(default_factory=list)


# ------------------------------------------------------------------ page sequence


def to_roman(value: int) -> str:
    out = ""
    for size, text in ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while value >= size:
            out += text
            value -= size
    return out


def chunk_text(text: str, limit: int) -> list[str]:
    clean = text.strip()
    if not clean:
        return []
    chunks: list[str] = []
    current = ""
    for paragraph in [p for p in clean.replace("\r", "").split("\n") if p != ""]:
        if current and len(current) + len(paragraph) + 2 > limit:
            chunks.append(current)
            current = ""
        current = f"{current}\n\n{paragraph}" if current else paragraph
    if current:
        chunks.append(current)
    return chunks[:MAX_PREFACE_PAGES]


def build_pages(data: BookData, options: Options) -> list[Page]:
    fm = data.front if options.include_front_matter else None
    pages = [Page("cover")]
    roman = 0
    if fm:
        roman += 1
        pages.append(Page("title", to_roman(roman)))
        if (fm.get("org", {}).get("text", "").strip()) or (fm.get("tpc", {}).get("text", "").strip()):
            roman += 1
            pages.append(Page("committee", to_roman(roman)))
        parts = chunk_text(fm.get("preface", {}).get("text", ""), PREFACE_CHARS)
        for index, text in enumerate(parts):
            roman += 1
            pages.append(Page("preface", to_roman(roman), text=text, part=index + 1, parts=len(parts)))
        overrides = fm.get("toc", {}).get("ovr", {}) or {}
        entries = []
        for index, poster in enumerate(data.posters):
            override = (overrides.get(str(index + 1)) or "").strip()
            entries.append((override or poster.title, str(2 * index + 1)))
        total = max(1, -(-len(entries) // CONTENTS_PER_PAGE))
        for part in range(total):
            roman += 1
            pages.append(
                Page("contents", to_roman(roman), items=entries[part * CONTENTS_PER_PAGE : (part + 1) * CONTENTS_PER_PAGE], part=part + 1, parts=total)
            )
    if len(pages) % 2 == 0:
        pages.append(Page("blank"))  # posters open on a left-hand page
    for index, poster in enumerate(data.posters):
        pages.append(Page("poster", str(2 * index + 1), poster=poster, pos=index + 1))
        pages.append(Page("info", str(2 * index + 2), poster=poster, pos=index + 1))
    pages.append(Page("back"))
    if not options.include_covers:
        pages = [page for page in pages if page.kind not in ("cover", "back", "blank")]
    return pages


# ------------------------------------------------------------------ fonts

_FONT_CACHE: dict[str, tuple[str, str, str, bool]] = {}
# Search order: an explicit PDF_FONT_DIR, the DejaVu fonts bundled with the app (so every server
# and developer machine, including Windows, prints non-Latin text), then common system folders.
_BUNDLED_FONTS = str(Path(__file__).resolve().parent / "fonts")
_DEJAVU_DIRS = tuple(
    folder
    for folder in (
        os.environ.get("PDF_FONT_DIR", ""),
        _BUNDLED_FONTS,
        "/usr/share/fonts/truetype/dejavu",
        "/usr/share/fonts/dejavu",
        "/usr/share/fonts/TTF",
        "/Library/Fonts",
    )
    if folder
)


def _find(names: tuple[str, ...]) -> Path | None:
    for folder in _DEJAVU_DIRS:
        for name in names:
            candidate = Path(folder) / name
            if candidate.is_file():
                return candidate
    return None


def fonts(family: str) -> tuple[str, str, str, bool]:
    """(regular, bold, italic, unicode). DejaVu is used when installed (wide Unicode coverage); otherwise the
    built-in Times/Helvetica, which only cover Western European text."""
    if family in _FONT_CACHE:
        return _FONT_CACHE[family]
    serif = family != "sans"
    names = (
        ("DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf", "DejaVuSerif-Italic.ttf")
        if serif
        else ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf")
    )
    paths = [_find((name,)) for name in names]
    if all(paths):
        tag = "CBMSerif" if serif else "CBMSans"
        for suffix, path in zip(("", "-Bold", "-Italic"), paths):
            if f"{tag}{suffix}" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(f"{tag}{suffix}", str(path)))
        result = (tag, f"{tag}-Bold", f"{tag}-Italic", True)
    elif serif:
        result = ("Times-Roman", "Times-Bold", "Times-Italic", False)
    else:
        result = ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", False)
    _FONT_CACHE[family] = result
    return result


_GLYPH_CACHE: dict[tuple[str, str], bool] = {}


def _has_glyph(font_name: str, char: str) -> bool:
    """Whether the registered TrueType font *font_name* can draw *char*."""
    key = (font_name, char)
    if key not in _GLYPH_CACHE:
        try:
            face = pdfmetrics.getFont(font_name).face
            _GLYPH_CACHE[key] = ord(char) in getattr(face, "charToGlyph", {})
        except Exception:  # core fonts have no face mapping; safe() already handles them
            _GLYPH_CACHE[key] = True
    return _GLYPH_CACHE[key]


def safe(text: str, unicode_ok: bool) -> str:
    """Core PDF fonts cannot draw characters outside Windows-1252, so they become '?' instead of broken boxes."""
    text = (text or "").replace("\r", "")
    return text if unicode_ok else text.encode("cp1252", "replace").decode("cp1252")


# ------------------------------------------------------------------ drawing helpers


def mm(value: float) -> float:
    return value * MM


def _reader(path: Path) -> ImageReader | None:
    try:
        with Image.open(path) as image:
            image.load()
        return ImageReader(str(path))
    except Exception:  # unreadable image: the page is drawn without it rather than failing the whole book
        return None


def _checked_size(path: Path) -> tuple[int, int] | None:
    """(width, height) if the whole image decodes, else None.

    JPEGs are decoded at 1/8 scale: the full stream is still read (so damage is still caught)
    at a fraction of the time and memory of a full decode.
    """
    try:
        with Image.open(path) as image:
            size = image.size
            if image.format == "JPEG":
                image.draft("RGB", (max(1, size[0] // 8), max(1, size[1] // 8)))
            image.load()
        return size if size[0] > 0 and size[1] > 0 else None
    except Exception:  # unreadable image: the page is drawn without it rather than failing the whole book
        return None


def draw_image_fit(c, path: Path | None, x: float, y: float, w: float, h: float) -> bool:
    """Draw an image as large as possible inside the box without cropping, centred.

    The file path (not an ImageReader) is handed to reportlab: with a reader, reportlab decodes
    the whole image to raw RGB just to compute a cache key, even though JPEGs are then embedded
    unchanged. That doubled the time per poster and held ~26 MB of pixels per A4 poster.
    """
    size = _checked_size(path) if path else None
    if size is None:
        return False
    iw, ih = size
    scale = min(w / iw, h / ih)
    dw, dh = iw * scale, ih * scale
    c.drawImage(str(path), x + (w - dw) / 2, y + (h - dh) / 2, dw, dh, mask="auto")
    return True


def draw_image_cover(c, path: Path | None, w: float, h: float) -> bool:
    size = _checked_size(path) if path else None
    if size is None:
        return False
    iw, ih = size
    reader = str(path)
    scale = max(w / iw, h / ih)
    dw, dh = iw * scale, ih * scale
    c.saveState()
    clip = c.beginPath()
    clip.rect(0, 0, w, h)
    c.clipPath(clip, stroke=0, fill=0)
    c.drawImage(reader, (w - dw) / 2, (h - dh) / 2, dw, dh, mask="auto")
    c.restoreState()
    return True


def draw_wrapped(c, text: str, font: str, size: float, x: float, y_top: float, width: float, leading: float, align: str = "left") -> float:
    """Draw word-wrapped lines starting at y_top. Returns the y below the last line."""
    y = y_top
    for paragraph in text.split("\n"):
        lines = simpleSplit(paragraph, font, size, width) if paragraph.strip() else [""]
        for line in lines:
            y -= leading
            c.setFont(font, size)
            if align == "center":
                c.drawCentredString(x + width / 2, y, line)
            elif align == "right":
                c.drawRightString(x + width, y, line)
            else:
                c.drawString(x, y, line)
    return y


def draw_paragraph(c, text: str, style: ParagraphStyle, x: float, y_top: float, width: float) -> float:
    html = escape(text).replace("\n", "<br/>")
    para = Paragraph(html, style)
    _, height = para.wrap(width, 100000)
    para.drawOn(c, x, y_top - height)
    return y_top - height


def _style(font: str, size: float, leading: float, align: int = 0, color=INK) -> ParagraphStyle:
    return ParagraphStyle("p", fontName=font, fontSize=size, leading=leading, alignment=align, textColor=color, splitLongWords=True)


# ------------------------------------------------------------------ vector icons (no font needed)


def icon(c, name: str, x: float, y: float, s: float) -> None:
    """A small line icon whose top-left corner is at (x, y)."""
    c.saveState()
    c.setStrokeColor(INK)
    c.setFillColor(INK)
    c.setLineWidth(max(0.6, s * 0.09))
    c.setLineCap(1)
    bottom = y - s
    if name == "person":
        c.circle(x + s / 2, y - s * 0.3, s * 0.2, stroke=1, fill=0)
        c.arc(x + s * 0.15, bottom - s * 0.35, x + s * 0.85, bottom + s * 0.5, 0, 180)
    elif name == "building":
        c.rect(x + s * 0.18, bottom, s * 0.64, s * 0.62, stroke=1, fill=0)
        p = c.beginPath()
        p.moveTo(x + s * 0.08, bottom + s * 0.62)
        p.lineTo(x + s * 0.5, y)
        p.lineTo(x + s * 0.92, bottom + s * 0.62)
        c.drawPath(p, stroke=1, fill=0)
        c.rect(x + s * 0.42, bottom, s * 0.16, s * 0.28, stroke=1, fill=0)
    elif name == "calendar":
        c.rect(x + s * 0.1, bottom + s * 0.05, s * 0.8, s * 0.75, stroke=1, fill=0)
        c.line(x + s * 0.1, bottom + s * 0.55, x + s * 0.9, bottom + s * 0.55)
        c.line(x + s * 0.33, y - s * 0.05, x + s * 0.33, y - s * 0.28)
        c.line(x + s * 0.67, y - s * 0.05, x + s * 0.67, y - s * 0.28)
    elif name == "pin":
        c.circle(x + s / 2, y - s * 0.38, s * 0.28, stroke=1, fill=0)
        p = c.beginPath()
        p.moveTo(x + s * 0.28, y - s * 0.58)
        p.lineTo(x + s / 2, bottom + s * 0.02)
        p.lineTo(x + s * 0.72, y - s * 0.58)
        c.drawPath(p, stroke=1, fill=0)
    else:  # book
        c.rect(x + s * 0.08, bottom + s * 0.1, s * 0.4, s * 0.75, stroke=1, fill=0)
        c.rect(x + s * 0.52, bottom + s * 0.1, s * 0.4, s * 0.75, stroke=1, fill=0)
    c.restoreState()


# ------------------------------------------------------------------ renderer


class _Renderer:
    def __init__(self, data: BookData, options: Options) -> None:
        self.data = data
        self.options = options
        self.t = {**TEMPLATE_DEFAULTS, **(data.template or {})}
        self.fm = data.front if options.include_front_matter else None
        self.regular, self.bold, self.italic, self.uni = fonts(str(self.t["paper_font_family"]))
        self.sans_regular, self.sans_bold, _, self.sans_uni = fonts("sans")
        self.pages = build_pages(data, options)
        self.buffer = io.BytesIO()
        self._logo_readers: dict[Path, ImageReader | None] = {}  # header logos repeat on every page: decode once per book
        self.c = None  # set in render()
        # Problems that did not stop the book but that the user must know about before printing.
        self.warnings: list[str] = []
        self._font_warning_given = False
        # Optional callback(done, total) called as pages are produced; it may raise to cancel.
        self.on_progress = None

    def report(self, done: int, total: int) -> None:
        if self.on_progress is not None:
            self.on_progress(done, total)

    # -- small utilities
    def s(self, text: str) -> str:
        result = safe(text, self.uni)
        if not self._font_warning_given:
            if result != (text or "").replace("\r", ""):
                self._warn_font("appear as '?' because no Unicode font is available on the server", text)
            elif self.uni:
                missing = sorted({ch for ch in (text or "") if ord(ch) > 0x7F and not ch.isspace() and not _has_glyph(self.regular, ch)})
                if missing:
                    self._warn_font("are not covered by the book font and print as empty boxes", "".join(missing[:8]))
        return result

    def _warn_font(self, problem: str, sample: str) -> None:
        self._font_warning_given = True
        shown = "".join(ch for ch in sample if ord(ch) > 0x7F)[:8]
        self.warnings.append(
            f"Some characters ({shown}) {problem}. The bundled DejaVu fonts cover Latin, Greek and Cyrillic "
            "text but not scripts such as Devanagari or Chinese. Check those titles and names before printing."
        )

    def ss(self, text: str) -> str:
        return safe(text, self.sans_uni)

    @property
    def side(self) -> float:
        return mm(self.t["page_side"])

    @property
    def inner_w(self) -> float:
        return PAGE_W - 2 * self.side

    def content_top(self) -> float:
        return PAGE_H - mm(self.t["page_top"])

    def content_bottom(self) -> float:
        return mm(self.t["page_bottom"])

    # -- header and footer shared by poster pages
    def header(self) -> float:
        """Draws the header and returns the y where content may start."""
        c, t = self.c, self.t
        top = self.content_top()
        if not t["header_on"]:
            return top
        slots = ("left", "center", "right")
        texts = {"left": t["header_conf"], "center": t["header_org"], "right": t["header_year"]}
        logo_h = mm(t["header_logo_size"])
        shown = {
            slot: self.data.logos.get(slot)
            for slot in slots
            if t["header_logos"] and t.get(f"header_{slot}_logo") and self.data.logos.get(slot)
        }
        height = logo_h if shown else mm(5)
        col_w = self.inner_w / 3
        for index, slot in enumerate(slots):
            x = self.side + index * col_w
            logo = shown.get(slot)
            drawn = False
            if logo:
                if logo not in self._logo_readers:
                    self._logo_readers[logo] = _reader(logo)
                reader = self._logo_readers[logo]
                if reader:
                    iw, ih = reader.getSize()
                    scale = min(logo_h / ih, (col_w - mm(3)) / iw)
                    dw, dh = iw * scale, ih * scale
                    lx = x if slot == "left" else x + (col_w - dw) / 2 if slot == "center" else x + col_w - dw
                    c.drawImage(reader, lx, top - (height + dh) / 2, dw, dh, mask="auto")
                    drawn = True
            if not drawn and texts[slot]:
                c.setFont(self.sans_regular, 8)
                c.setFillColor(INK)
                label = self.ss(str(texts[slot]))
                y = top - height / 2 - 3
                if slot == "left":
                    c.drawString(x, y, label)
                elif slot == "center":
                    c.drawCentredString(x + col_w / 2, y, label)
                else:
                    c.drawRightString(x + col_w, y, label)
        y_after = top - height - mm(2)
        if t["header_rule"]:
            c.setStrokeColor(INK)
            c.setLineWidth(0.6)
            c.line(self.side, y_after, PAGE_W - self.side, y_after)
            y_after -= mm(4)
        return y_after

    def footer(self, label: str, side: str) -> float:
        """Draws the footer and returns the y of its top edge (content must stay above it)."""
        c, t = self.c, self.t
        y = mm(t["page_bottom"])
        if not t["footer_on"]:
            return y
        base = y - mm(4)
        if t["footer_rule"]:
            c.setStrokeColor(INK)
            c.setLineWidth(0.6)
            c.line(self.side, y, PAGE_W - self.side, y)
        c.setFont(self.sans_regular, 8)
        c.setFillColor(INK)
        text = self.ss(str(t["footer_text"]))
        if side == "left":
            c.drawString(self.side, base, label)
            c.drawRightString(PAGE_W - self.side, base, text)
        elif side == "center":
            c.drawString(self.side, base, text)
            c.drawCentredString(PAGE_W / 2, base, label)
        else:
            c.drawString(self.side, base, text)
            c.drawRightString(PAGE_W - self.side, base, label)
        return y + mm(2)

    def folio(self, label: str) -> None:
        c = self.c
        c.setFont(self.sans_regular, 9)
        c.setFillColor(MUTED)
        c.drawCentredString(PAGE_W / 2, mm(12), label)
        c.setFillColor(INK)

    # -- individual pages
    def cover(self, back: bool) -> None:
        c, t, d = self.c, self.t, self.data
        c.setFillColor(INK)
        c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
        image = None if back else d.cover_image
        if image and draw_image_cover(c, image, PAGE_W, PAGE_H):
            c.saveState()
            c.setFillColor(Color(0, 0, 0, alpha=t["cover_overlay"] / 100))
            c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
            c.restoreState()
        fm = self.fm or {}
        title = self.s((fm.get("cover", {}).get("title") or d.conference_title))
        year = self.s(str(fm.get("cover", {}).get("year") or d.conference_year))
        org = self.s((fm.get("cover", {}).get("org") or d.conference_org))
        align = t["cover_text_align"] if t["cover_text_align"] in ("left", "center") else "center"
        margin = mm(30)
        width = PAGE_W - 2 * margin
        c.setFillColor(white)
        blocks: list[tuple[str, str, float, float]] = []  # (text, font, size, gap before)
        if back:
            blocks.append((title, self.regular, t["cover_title_size"] * 0.7, 0))
            meta = d.meta or {}
            lines = [meta.get("publisher"), meta.get("venue"), meta.get("date"), f"ISBN {meta['isbn']}" if meta.get("isbn") else ""]
            for line in [self.s(str(x)) for x in lines if x] or [year]:
                blocks.append((line, self.regular, t["cover_text_size"], mm(6)))
        else:
            pre = self.s(fm.get("title", {}).get("pre", ""))
            if pre:
                blocks.append((pre.upper(), self.sans_regular, 9, 0))
            blocks.append((title, self.regular, t["cover_title_size"], mm(8)))
            blocks.append((year, self.regular, t["cover_text_size"], mm(8)))
            if org:
                blocks.append((org, self.regular, t["cover_text_size"], mm(4)))
        total = 0.0
        measured = []
        for text, font, size, gap in blocks:
            lines = []
            for part in text.split("\n"):
                lines += simpleSplit(part, font, size, width) or [""]
            height = len(lines) * size * 1.25
            measured.append((lines, font, size, gap, height))
            total += gap + height
        y = PAGE_H / 2 + total / 2
        for lines, font, size, gap, height in measured:
            y -= gap
            for line in lines:
                y -= size * 1.25
                c.setFont(font, size)
                if align == "center":
                    c.drawCentredString(PAGE_W / 2, y + size * 0.2, line)
                else:
                    c.drawString(margin, y + size * 0.2, line)
        c.setFillColor(INK)

    def title_page(self, page: Page) -> None:
        c, fm, d = self.c, self.fm or {}, self.data
        blocks = []
        pre = self.s(fm.get("title", {}).get("pre", ""))
        if pre:
            blocks.append((pre.upper(), self.sans_regular, 9, 0))
        blocks.append((self.s(fm.get("title", {}).get("title") or d.conference_title), self.regular, 26, mm(6)))
        for key in ("by", "org"):
            value = self.s(fm.get("title", {}).get(key, ""))
            if value:
                blocks.append((value, self.regular, 12, mm(6)))
        year = self.s(fm.get("title", {}).get("year", ""))
        if year:
            blocks.append((year, self.sans_regular, 9, mm(6)))
        width = self.inner_w
        measured, total = [], 0.0
        for text, font, size, gap in blocks:
            lines = []
            for part in text.split("\n"):
                lines += simpleSplit(part, font, size, width) or [""]
            height = len(lines) * size * 1.25
            measured.append((lines, font, size, gap))
            total += gap + height
        y = PAGE_H / 2 + total / 2
        c.setFillColor(INK)
        for lines, font, size, gap in measured:
            y -= gap
            for line in lines:
                y -= size * 1.25
                c.setFont(font, size)
                c.drawCentredString(PAGE_W / 2, y + size * 0.2, line)
        self.folio(page.label)

    def committee(self, page: Page) -> None:
        c, fm = self.c, self.fm or {}
        y = self.content_top()
        x, w = self.side, self.inner_w
        for raw in self.s(fm.get("org", {}).get("text", "")).split("\n"):
            line = raw.strip()
            if not line:
                continue
            if line.startswith("#"):
                y -= mm(4)
                c.setFont(self.sans_bold, 9)
                c.setFillColor(INK)
                y -= 12
                c.drawString(x, y, line.lstrip("#").strip().upper())
                y -= 3
            else:
                name, _, role = line.partition("|")
                y -= 13
                c.setFont(self.bold, 10.5)
                c.drawString(x, y, name.strip())
                if role.strip():
                    nw = pdfmetrics.stringWidth(name.strip(), self.bold, 10.5)
                    c.setFont(self.regular, 10)
                    c.setFillColor(MUTED)
                    c.drawString(x + nw + 6, y, role.strip())
                    c.setFillColor(INK)
            if y < self.content_bottom() + mm(30):
                break
        tpc = [name.strip() for name in self.s(fm.get("tpc", {}).get("text", "")).split("\n") if name.strip()]
        if tpc and y > self.content_bottom() + mm(30):
            y -= mm(6)
            c.setFont(self.sans_bold, 9)
            y -= 12
            c.drawString(x, y, "TECHNICAL PROGRAMME COMMITTEE")
            style = _style(self.regular, 10, 14, color=HexColor("#333333"))
            draw_paragraph(c, " · ".join(tpc), style, x, y - 4, w)
        self.folio(page.label)

    def preface(self, page: Page) -> None:
        c = self.c
        y = self.content_top()
        title = "Preface" + (f" ({page.part} of {page.parts})" if page.parts > 1 else "")
        c.setFont(self.regular, 20)
        c.setFillColor(INK)
        y -= 22
        c.drawString(self.side, y, self.s(title))
        y -= mm(5)
        style = _style(self.regular, 10.5, 10.5 * 1.5, align=4)
        for paragraph in page.text.split("\n\n"):
            if y < self.content_bottom() + mm(10):
                break
            y = draw_paragraph(c, self.s(paragraph), style, self.side, y, self.inner_w) - 6
        self.folio(page.label)

    def contents(self, page: Page) -> None:
        c, t, fm = self.c, self.t, self.fm or {}
        y = self.content_top()
        c.setFont(self.regular, 22)
        c.setFillColor(INK)
        y -= 24
        c.drawString(self.side, y, self.s(fm.get("toc", {}).get("heading") or "Contents"))
        y -= mm(6)
        size = float(t["toc_size"])
        right = PAGE_W - self.side
        numbers = bool(t["toc_numbers"])
        for title, label in page.items:
            lines = simpleSplit(self.s(title), self.regular, size, self.inner_w - (mm(14) if numbers else 0)) or [""]
            if y - len(lines) * size * 1.3 < self.content_bottom():
                break
            for index, line in enumerate(lines):
                y -= size * 1.3
                c.setFont(self.regular, size)
                c.drawString(self.side, y, line)
                if index == len(lines) - 1 and numbers:
                    c.setFont(self.regular, size)
                    c.drawRightString(right, y, label)
                    if t["toc_leaders"]:
                        start = self.side + pdfmetrics.stringWidth(line, self.regular, size) + 4
                        end = right - pdfmetrics.stringWidth(label, self.regular, size) - 4
                        if end > start:
                            c.saveState()
                            c.setDash(0.5, 2.5)
                            c.setStrokeColor(MUTED)
                            c.line(start, y + 1.5, end, y + 1.5)
                            c.restoreState()
            y -= size * 0.5
        self.folio(page.label)

    def poster_image_page(self, page: Page) -> None:
        c = self.c
        y_top = self.header()
        y_bottom = self.footer(page.label, "left" if self.t["footer_position"] == "outer" else self.t["footer_position"])
        if not draw_image_fit(c, page.poster.image_path if page.poster else None, self.side, y_bottom + mm(2), self.inner_w, y_top - y_bottom - mm(2)):
            c.setFont(self.sans_regular, 10)
            c.setFillColor(MUTED)
            c.drawCentredString(PAGE_W / 2, (y_top + y_bottom) / 2, "Poster image unavailable")
            name = (page.poster.title or "Untitled poster") if page.poster else "A poster"
            self.warnings.append(
                f"“{name}”: the poster image could not be read, so its page says “Poster image unavailable”. "
                "Replace the image and generate the book again."
            )
            c.setFillColor(INK)

    def info_page(self, page: Page) -> None:
        c, t, poster, d = self.c, self.t, page.poster, self.data
        assert poster is not None
        y = self.header()
        self.footer(page.label, "right" if t["footer_position"] == "outer" else t["footer_position"])
        base = float(t["paper_body_size"]) * 1.4
        leading = base * float(t["paper_line_spacing"])
        x, w = self.side, self.inner_w
        c.setFillColor(INK)

        label = self.ss(f"Poster {poster.number if poster.number is not None else page.pos}")
        chip_w = pdfmetrics.stringWidth(label, self.sans_regular, base * 0.8) + base * 1.2
        chip_h = base * 1.2
        c.setFillColor(CHIP_BG)
        c.roundRect(x, y - chip_h, chip_w, chip_h, chip_h / 2, stroke=0, fill=1)
        c.setFillColor(CHIP_FG)
        c.setFont(self.sans_regular, base * 0.8)
        c.drawString(x + base * 0.6, y - chip_h + base * 0.35, label)
        y -= chip_h + base * 0.7
        c.setFillColor(INK)

        title_size = base * 1.7
        y = draw_paragraph(c, self.s(poster.title), _style(self.bold, title_size, title_size * 1.18), x, y, w) - base * 0.7

        icon_w = base * 1.7

        def row(name: str, text: str, y_top: float) -> float:
            style = _style(self.regular, base, leading)
            icon(c, name, x, y_top - leading * 0.15, base)
            return draw_paragraph(c, text, style, x + icon_w, y_top, w - icon_w) - base * 0.3

        authors = [a.strip() for a in poster.authors.split(";") if a.strip()]
        if authors:
            y = row("person", self.s("\n".join(authors)), y)
        if poster.department.strip():
            y = row("building", self.s(poster.department.strip()), y)

        def section(title: str, y_top: float) -> float:
            y_top -= base * 0.8
            c.setStrokeColor(RULE)
            c.setLineWidth(0.8)
            c.line(x, y_top, x + w, y_top)
            y_top -= base * 1.3
            c.setFillColor(INK)
            c.setFont(self.sans_bold, base)
            c.drawString(x, y_top, title)
            return y_top - base * 0.5

        if poster.abstract.strip():
            y = section("Abstract", y)
            y = draw_paragraph(c, self.s(poster.abstract.strip()), _style(self.regular, base, leading), x, y, w) - base * 0.2
        y = section("Conference details", y)
        name = d.conference_title if str(d.conference_year) in d.conference_title else f"{d.conference_title} {d.conference_year}"
        y = row("book", self.s(name), y)
        meta = d.meta or {}
        if str(meta.get("venue", "")).strip():
            y = row("pin", self.s(str(meta["venue"]).strip()), y)
        if str(meta.get("date", "")).strip():
            y = row("calendar", self.s(str(meta["date"]).strip()), y)

    # -- driver
    def render(self) -> tuple[bytes, int]:
        from reportlab.pdfgen import canvas

        d = self.data
        self.c = c = canvas.Canvas(self.buffer, pagesize=A4, pageCompression=1)
        c.setTitle(self.s(d.conference_title))
        c.setAuthor(self.s(d.conference_org or d.conference_title))
        c.setSubject(f"Poster Book, {d.conference_year}")
        c.setCreator("ConferenceBookManager")
        outline = {"cover": "Front cover", "title": "Title page", "committee": "Committee", "preface": "Preface", "contents": "Contents", "back": "Back cover"}
        seen: set[str] = set()
        for index, page in enumerate(self.pages):
            key = f"p{index}"
            c.bookmarkPage(key)
            if page.kind == "poster" and page.poster:
                if "posters" not in seen:  # parent entry so the poster titles nest under it
                    seen.add("posters")
                    c.bookmarkPage("posters-start")
                    c.addOutlineEntry("Posters", "posters-start", level=0)
                c.addOutlineEntry(self.s(page.poster.title)[:120], key, level=1)
            elif page.kind in outline and page.kind not in seen:
                seen.add(page.kind)
                c.addOutlineEntry(outline[page.kind], key, level=0)
            c.setFillColor(INK)
            c.setStrokeColor(INK)
            if page.kind == "cover":
                self.cover(False)
            elif page.kind == "back":
                self.cover(True)
            elif page.kind == "title":
                self.title_page(page)
            elif page.kind == "committee":
                self.committee(page)
            elif page.kind == "preface":
                self.preface(page)
            elif page.kind == "contents":
                self.contents(page)
            elif page.kind == "poster":
                self.poster_image_page(page)
            elif page.kind == "info":
                self.info_page(page)
            c.showPage()
            self.report(index + 1, len(self.pages))
        c.save()
        return self.buffer.getvalue(), len(self.pages)


def render_poster_book(data: BookData, options: Options | None = None) -> tuple[bytes, int]:
    """Return (pdf_bytes, page_count)."""
    return _Renderer(data, options or Options()).render()


def render_poster_book_with_warnings(data: BookData, options: Options | None = None, progress=None) -> tuple[bytes, int, list[str]]:
    """Return (pdf_bytes, page_count, warnings): same PDF as render_poster_book, plus problems to show the user.

    *progress*, if given, is called as progress(done_pages, total_pages); raising from it stops rendering.
    """
    renderer = _Renderer(data, options or Options())
    renderer.on_progress = progress
    pdf, count = renderer.render()
    return pdf, count, renderer.warnings
