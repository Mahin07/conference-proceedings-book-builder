"""University front matter endpoints."""

from datetime import datetime, timezone
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.dependencies import CurrentMembership, DbSession, current_membership, require_roles
from app.config import get_settings
from app.front_matter_import import extract_front_matter_docx, map_section
from app.front_matter_storage import FrontMatterAssetStorage
from app.models import AuditEvent, Book, Conference, Document, FrontMatterAsset, FrontMatterRecord, Role
from app.paper_storage import PaperStorage, PaperUploadError
from app.schemas import (
    FrontMatterContent,
    FrontMatterAssetResponse,
    FrontMatterImportResponse,
    FrontMatterCover,
    FrontMatterMetadata,
    FrontMatterPayload,
    FrontMatterResponse,
    FrontMatterText,
    FrontMatterTitle,
    FrontMatterToc,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["front matter"])

OwnerMembership = Annotated[CurrentMembership, Depends(require_roles(Role.OWNER))]
VALID_BOOK_TYPES = {"research-paper", "poster"}
VALID_SECTIONS = {"cover", "title", "committee", "preface"}

DEFAULT_PREF_1 = (
    "Computing now sits underneath almost every discipline represented in this volume, "
    "from grid operation and clinical imaging to the study of regional languages. "
    "The papers collected here were chosen because they do more than apply a method: "
    "each states clearly what was measured, on what data, and what remains unsolved."
)

DEFAULT_PREF_2 = (
    "We are grateful to the authors for working within a strict one-page format, "
    "and to the reviewers who read every submission twice. We thank the Department "
    "of Computer Engineering and the Global Institute of Technology for hosting the conference in Pune."
)

DEFAULT_ORG_TEXT = (
    "# Patron\n"
    "Prof. Leena Deshpande | Director, Global Institute of Technology\n"
    "# Conference Chairs\n"
    "Prof. Anil Joshi | Computer Engineering\n"
    "Dr. Sunita Rao | Information Technology\n"
    "# Programme Chairs\n"
    "Dr. Marcus Feld | Atlantic Technical University\n"
    "Dr. Priya Raman | Western Institute of Science\n"
    "Dr. Kiran Bhosale | Global Institute of Technology\n"
    "Dr. Hana Okafor | Meridian University"
)

DEFAULT_TPC_TEXT = (
    "Dr. Alvaro Mendes\n"
    "Dr. Nandini Hegde\n"
    "Prof. Samuel Ortiz\n"
    "Dr. Ritu Banerjee\n"
    "Dr. Jonas Lindqvist\n"
    "Prof. Ayesha Khan\n"
    "Dr. Vikram Sethi\n"
    "Dr. Elena Petrova\n"
    "Prof. Mohan Pillai\n"
    "Dr. Sara Haddad\n"
    "Dr. Tarun Gupta\n"
    "Prof. Grace Mbeki"
)


def _require_conference(db: Session, conference_id: str, university_id: str) -> Conference:
    conference = db.scalar(
        select(Conference).where(
            Conference.id == conference_id,
            Conference.university_id == university_id,
            Conference.is_active.is_(True),
        )
    )
    if conference is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conference not found")
    return conference


def _source_value(source_payload: dict, *keys: str) -> str | None:
    if not isinstance(source_payload, dict):
        return None
    normalized = {key.casefold(): value for key, value in source_payload.items() if isinstance(key, str)}
    for key in keys:
        value = normalized.get(key.casefold())
        if isinstance(value, (str, int, float)) and not isinstance(value, bool):
            text = str(value).strip()
            if text:
                return text
    return None


def _default_front_matter(conference: Conference) -> FrontMatterResponse:
    source_payload = conference.source_payload if isinstance(conference.source_payload, dict) else {}
    org = _source_value(source_payload, "organization", "organization_name", "institution", "institution_name", "org") or "Global Institute of Technology"
    venue = _source_value(source_payload, "location", "venue") or "Pune, India"
    date_val = _source_value(source_payload, "dates", "date_range", "conference_dates") or f"November {conference.year}"

    meta = FrontMatterMetadata(
        name=conference.title,
        yearEd=f"{conference.year}, first edition",
        isbn="",
        publisher=f"Department of Computer Engineering, {org}",
        venue=venue,
        date=date_val,
        editors="",
    )

    preface_text = (
        f"{DEFAULT_PREF_1}\n\n"
        f"This volume gathers papers presented at the {conference.title}. "
        "Every contribution appears as a single standardized page so that readers can compare "
        "work across areas at a glance, and so that the proceedings stay a book that can be "
        f"read from front to back.\n\n{DEFAULT_PREF_2}\n\nThe Editors\nPune, November {conference.year}"
    )

    fm = FrontMatterContent(
        cover=FrontMatterCover(
            title=conference.title,
            year=str(conference.year),
            org=org,
        ),
        title=FrontMatterTitle(
            pre="Proceedings of the",
            title=conference.title,
            year=str(conference.year),
            by="Edited by the Programme Committee",
            org=f"Department of Computer Engineering\n{org}, Pune, India",
        ),
        org=FrontMatterText(text=DEFAULT_ORG_TEXT),
        tpc=FrontMatterText(text=DEFAULT_TPC_TEXT),
        preface=FrontMatterText(text=preface_text),
        toc=FrontMatterToc(heading="Contents", ovr={}),
    )

    return FrontMatterResponse(meta=meta, fm=fm, updated_at=None)


def _storage() -> PaperStorage:
    settings = get_settings()
    return PaperStorage(settings.paper_storage_dir, settings.paper_max_upload_bytes)


def _asset_storage() -> FrontMatterAssetStorage:
    settings = get_settings()
    return FrontMatterAssetStorage(settings.paper_storage_dir, settings.paper_max_upload_bytes)


def _book(db: Session, conference: Conference, book_type: str, user_id: str) -> Book:
    if book_type not in VALID_BOOK_TYPES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found")
    book = db.scalar(select(Book).where(Book.conference_id == conference.id, Book.kind == book_type, Book.version == 1))
    if book is None:
        book = Book(conference_id=conference.id, kind=book_type, version=1, status="draft", created_by_user_id=user_id)
        db.add(book)
        db.flush()
    return book


def _asset_response(asset: FrontMatterAsset) -> FrontMatterAssetResponse:
    return FrontMatterAssetResponse(id=asset.id, section=asset.section, position=asset.position, kind=asset.kind, original_filename=asset.original_filename, content_type=asset.content_type)


def _record_response(record: FrontMatterRecord) -> FrontMatterResponse:
    return FrontMatterResponse(
        meta=FrontMatterMetadata.model_validate(record.metadata_json),
        fm=FrontMatterContent.model_validate(record.content_json),
        updated_at=record.updated_at,
        assets=[_asset_response(asset) for asset in sorted(record.assets, key=lambda value: (value.section, value.position))],
    )


def _record(db: Session, conference: Conference, book_type: str, user_id: str) -> FrontMatterRecord:
    book = _book(db, conference, book_type, user_id)
    record = db.scalar(select(FrontMatterRecord).where(FrontMatterRecord.book_id == book.id))
    if record is not None:
        return record
    # Legacy payload is copied exactly once. It is deliberately never changed or removed.
    source = conference.source_payload if isinstance(conference.source_payload, dict) else {}
    legacy = source.get("front_matter")
    if isinstance(legacy, dict):
        try:
            initial = FrontMatterResponse.model_validate(legacy)
        except Exception:
            initial = _default_front_matter(conference)
    else:
        initial = _default_front_matter(conference)
    record = FrontMatterRecord(
        conference_id=conference.id, book_id=book.id,
        metadata_json=initial.meta.model_dump(mode="json"), content_json=initial.fm.model_dump(mode="json"),
        created_by_user_id=user_id, updated_by_user_id=user_id,
    )
    db.add(record)
    db.flush()
    return record


@router.get(
    "/conferences/{conference_id}/front-matter",
    response_model=FrontMatterResponse,
)
def get_front_matter(
    conference_id: str,
    db: DbSession,
    current: CurrentMembership = Depends(current_membership),
    book_type: str = "research-paper",
) -> FrontMatterResponse:
    conference = _require_conference(db, conference_id, current.membership.university_id)
    record = _record(db, conference, book_type, current.user.id)
    db.commit()
    db.refresh(record)
    return _record_response(record)


@router.put(
    "/conferences/{conference_id}/front-matter",
    response_model=FrontMatterResponse,
)
def save_front_matter(
    conference_id: str,
    payload: FrontMatterPayload,
    db: DbSession,
    current: OwnerMembership,
    book_type: str = "research-paper",
) -> FrontMatterResponse:
    conference = _require_conference(db, conference_id, current.membership.university_id)
    now = datetime.now(timezone.utc)
    record = _record(db, conference, book_type, current.user.id)
    record.metadata_json = payload.meta.model_dump(mode="json")
    record.content_json = payload.fm.model_dump(mode="json")
    record.updated_by_user_id = current.user.id

    audit = AuditEvent(
        university_id=current.membership.university_id,
        actor_user_id=current.user.id,
        action="update_front_matter",
        entity_type="conference",
        entity_id=conference.id,
        details={
            "conference_id": conference.id,
            "title": payload.meta.name or conference.title,
            "updated_at": now.isoformat(),
        },
    )
    db.add(audit)

    try:
        db.commit()
        db.refresh(record)
    except Exception as exc:
        db.rollback()
        logger.exception("Could not persist front matter update")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The front matter could not be saved. Try again.",
        ) from exc

    return _record_response(record)


@router.post("/conferences/{conference_id}/front-matter/import/{section}", response_model=FrontMatterImportResponse)
def import_front_matter_section(
    conference_id: str, section: str, db: DbSession, current: OwnerMembership,
    file: Annotated[UploadFile, File()], book_type: str = "research-paper",
) -> FrontMatterImportResponse:
    if section not in VALID_SECTIONS:
        raise HTTPException(status_code=404, detail="Front-matter section not found")
    conference = _require_conference(db, conference_id, current.membership.university_id)
    record = _record(db, conference, book_type, current.user.id)
    book = _book(db, conference, book_type, current.user.id)
    storage = _storage()
    try:
        stored = storage.store(file.file, file.filename)
        if not stored.storage_key.endswith(".docx"):
            raise PaperUploadError("Choose a DOCX file for front matter import.")
        extraction = extract_front_matter_docx(storage.path_for(stored.storage_key))
    except PaperUploadError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Could not extract front-matter DOCX")
        raise HTTPException(status_code=422, detail="The DOCX could not be read.") from exc
    db.add(Document(university_id=current.membership.university_id, conference_id=conference.id, book_id=book.id,
                    kind=f"front_matter_{section}_source", original_filename=stored.original_filename,
                    storage_key=stored.storage_key, content_type=stored.content_type, sha256=stored.sha256,
                    file_size=stored.file_size, processing_status="imported", created_by_user_id=current.user.id))
    metadata, mapped = map_section(section, extraction)
    content = FrontMatterContent.model_validate(record.content_json)
    content.imported_sections[section] = extraction.blocks
    if section == "cover": content.cover = FrontMatterCover.model_validate(mapped)
    elif section == "title": content.title = FrontMatterTitle.model_validate(mapped)
    elif section == "committee":
        content.org = FrontMatterText(text=mapped.get("org", ""))
        content.tpc = FrontMatterText(text=mapped.get("tpc", ""))
    else: content.preface = FrontMatterText(text=mapped.get("text", ""))
    for asset in list(record.assets):
        if asset.section == section and asset.kind == "extracted":
            db.delete(asset)
    assets: list[FrontMatterAsset] = []
    for position, image in enumerate(extraction.images):
        saved = _asset_storage().store_image_bytes(image.data, image.filename)
        asset = FrontMatterAsset(record_id=record.id, section=section, position=position, kind="extracted", original_filename=saved.original_filename, storage_key=saved.storage_key, content_type=saved.content_type, sha256=saved.sha256, file_size=saved.file_size)
        db.add(asset); assets.append(asset)
    image_positions = {asset.original_filename: asset.position for asset in assets}
    for block in content.imported_sections[section]:
        if block.get("type") == "image" and isinstance(block.get("filename"), str):
            block["asset_position"] = image_positions.get(block["filename"])
    record.content_json = content.model_dump(mode="json")
    record.updated_by_user_id = current.user.id
    db.commit()
    for asset in assets: db.refresh(asset)
    return FrontMatterImportResponse(section=section, metadata=metadata, content=mapped, warnings=extraction.warnings, assets=[_asset_response(a) for a in assets])


@router.post("/conferences/{conference_id}/front-matter/committee-image", response_model=FrontMatterAssetResponse)
def upload_committee_image(conference_id: str, db: DbSession, current: OwnerMembership, file: Annotated[UploadFile, File()], book_type: str = "research-paper") -> FrontMatterAssetResponse:
    conference = _require_conference(db, conference_id, current.membership.university_id)
    record = _record(db, conference, book_type, current.user.id)
    try: saved = _asset_storage().store_image(file.file, file.filename, file.content_type)
    except PaperUploadError as exc: raise HTTPException(status_code=422, detail=str(exc)) from exc
    for asset in list(record.assets):
        if asset.section == "committee" and asset.kind == "optional_image": db.delete(asset)
    asset = FrontMatterAsset(record_id=record.id, section="committee", position=10_000, kind="optional_image", original_filename=saved.original_filename, storage_key=saved.storage_key, content_type=saved.content_type, sha256=saved.sha256, file_size=saved.file_size)
    content = FrontMatterContent.model_validate(record.content_json); content.committee_image_enabled = True; record.content_json = content.model_dump(mode="json")
    db.add(asset); db.commit(); db.refresh(asset)
    return _asset_response(asset)


@router.delete(
    "/conferences/{conference_id}/front-matter/committee-image",
    status_code=204,
    response_model=None,
)
def remove_committee_image(conference_id: str, db: DbSession, current: OwnerMembership, book_type: str = "research-paper") -> None:
    conference = _require_conference(db, conference_id, current.membership.university_id); record = _record(db, conference, book_type, current.user.id)
    for asset in list(record.assets):
        if asset.section == "committee" and asset.kind == "optional_image": db.delete(asset)
    content = FrontMatterContent.model_validate(record.content_json); content.committee_image_enabled = False; record.content_json = content.model_dump(mode="json"); db.commit()


@router.get("/conferences/{conference_id}/front-matter/assets/{asset_id}", response_class=FileResponse)
def get_front_matter_asset(conference_id: str, asset_id: str, db: DbSession, current: CurrentMembership = Depends(current_membership), book_type: str = "research-paper") -> FileResponse:
    conference = _require_conference(db, conference_id, current.membership.university_id); record = _record(db, conference, book_type, current.user.id)
    asset = next((value for value in record.assets if value.id == asset_id), None)
    if asset is None: raise HTTPException(status_code=404, detail="Asset not found")
    path = _asset_storage().path_for(asset.storage_key)
    if not path.is_file(): raise HTTPException(status_code=404, detail="Asset file is unavailable")
    return FileResponse(path, media_type=asset.content_type, filename=asset.original_filename, headers={"X-Content-Type-Options": "nosniff"})
