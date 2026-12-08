"""HTTP route for importing notes from uploaded files."""

import uuid
from collections.abc import Callable
from pathlib import PurePosixPath
from typing import Literal

from flask import Blueprint, Response, current_app, request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_settings.service import get_api_key, read_settings
from app.core.auth.guard import current_user, require_login
from app.core.crypto import TokenCipher
from app.core.errors import UnprocessableError
from app.core.schemas import ApiModel
from app.db.core import get_core_session
from app.notes import service
from app.notes.importer.extract import OcrFn, extract_text
from app.notes.importer.ocr import guarded

blueprint = Blueprint("notes_import", __name__, url_prefix="/api/lab/notes")

_MAX_FILES = 20
_MAX_FILE_BYTES = 10 * 1024 * 1024
_ALLOWED_SOURCE_KINDS = frozenset({"samsung", "upload"})


class ImportItem(ApiModel):
    """One successfully imported or updated note."""

    file_name: str
    note_id: uuid.UUID
    status: Literal["created", "updated"]


class ImportFailure(ApiModel):
    """One file that could not be imported."""

    file_name: str
    code: str
    message: str


class ImportResult(ApiModel):
    """Response body of POST /api/lab/notes/import."""

    items: list[ImportItem]
    failed: list[ImportFailure]


def _json(model: ApiModel, status: int = 200) -> tuple[Response, int]:
    return (
        Response(
            model.model_dump_json(by_alias=True),
            mimetype="application/json",
        ),
        status,
    )


def _validate_source_kind(raw: str) -> str:
    if raw not in _ALLOWED_SOURCE_KINDS:
        raise UnprocessableError(
            "invalid_source_kind", "sourceKind must be 'samsung' or 'upload'"
        )
    return raw


def _safe_filename(raw: str | None) -> str:
    name = PurePosixPath((raw or "").replace("\\", "/")).name.strip()
    return name or "untitled"


def _note_title(filename: str) -> str:
    stem = PurePosixPath(filename).stem.strip()
    return (stem or filename)[:200]


def _read_uploaded_files() -> list[tuple[str, bytes]]:
    files = request.files.getlist("files")
    if not files:
        raise UnprocessableError("no_files", "At least one file is required")
    if len(files) > _MAX_FILES:
        raise UnprocessableError(
            "too_many_files", f"At most {_MAX_FILES} files may be imported at once"
        )
    return [(_safe_filename(f.filename), f.read(_MAX_FILE_BYTES + 1)) for f in files]


async def _import_one(
    session: AsyncSession,
    user_id: uuid.UUID,
    source_kind: str,
    filename: str,
    data: bytes,
    ocr: OcrFn | None,
) -> ImportItem:
    if len(data) > _MAX_FILE_BYTES:
        raise UnprocessableError("file_too_large", "File exceeds 10 MiB limit")
    body = await extract_text(filename, data, ocr)
    source_ref = filename[:500]
    existing = await service.find_by_source(session, user_id, source_kind, source_ref)
    if existing is not None:
        note = await service.update_note(session, user_id, existing.id, body=body)
        return ImportItem(file_name=filename, note_id=note.id, status="updated")
    note = await service.create_note(
        session,
        user_id,
        title=_note_title(filename),
        body=body,
        source_kind=source_kind,
        source_ref=source_ref,
    )
    return ImportItem(file_name=filename, note_id=note.id, status="created")


async def _user_ocr(session: AsyncSession, user_id: uuid.UUID) -> OcrFn | None:
    """OCR through the user's configured model; None when none is configured."""
    cipher: TokenCipher | None = current_app.extensions["credentials_cipher"]
    prefs = await read_settings(session, cipher, user_id)
    if not (prefs.provider and prefs.model):
        return None
    key = await get_api_key(session, cipher, user_id, prefs.provider)
    if not key:
        return None
    factory: Callable[[str, str, str], OcrFn] = current_app.extensions[
        "notes_ocr_factory"
    ]
    return guarded(factory(prefs.provider, prefs.model, key))


@blueprint.post("/import")
@require_login
async def import_notes() -> tuple[Response, int]:
    """Import 1 to 20 uploaded files as notes for the current user."""
    source_kind = _validate_source_kind(request.form.get("sourceKind", "upload"))
    uploads = _read_uploaded_files()
    user_id = current_user().user_id
    items: list[ImportItem] = []
    failed: list[ImportFailure] = []
    async with get_core_session() as session:
        ocr = await _user_ocr(session, user_id)
        for filename, data in uploads:
            try:
                items.append(
                    await _import_one(
                        session, user_id, source_kind, filename, data, ocr
                    )
                )
            except UnprocessableError as error:
                failed.append(
                    ImportFailure(
                        file_name=filename, code=error.code, message=error.message
                    )
                )
    return _json(ImportResult(items=items, failed=failed))
