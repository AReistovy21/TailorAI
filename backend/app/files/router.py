"""HTTP routes for folders and files of a user."""

import uuid
from pathlib import Path, PurePosixPath
from typing import BinaryIO, cast

from flask import Blueprint, Response, current_app, g, request, send_file
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.guard import current_user, require_login
from app.core.errors import UnprocessableError
from app.core.jobs.models import Job
from app.core.jobs.runner import JobRunner
from app.core.jobs.schemas import JobRead
from app.core.schemas import ApiModel, PageQuery, parse, parse_query, parse_uuid
from app.core.sessions import SessionData
from app.db.core import get_core_session
from app.files import notify, ocr_job, service, sharing, vault
from app.files.models import FileEntry
from app.files.schemas import (
    ContentBody,
    DocumentCreate,
    FileList,
    FileRead,
    FolderCreate,
    ListQuery,
    MoveBody,
    OcrBody,
    RenameBody,
    ShareCreate,
    SharedEntryRead,
    SharedList,
    SharedWriteRead,
    ShareList,
    ShareRead,
    TextBody,
    UserRef,
    VaultResult,
    VisibilityBody,
)
from app.knowledge import scheduler
from app.tags import service as tags

blueprint = Blueprint("files", __name__, url_prefix="/api/lab/files")

# The app-wide body cap is 25 MiB; a PDF may be bigger.
_UPLOAD_BODY_LIMIT = service.MAX_PDF_BYTES + 1024 * 1024


@blueprint.after_request
def _sync_knowledge(response: Response) -> Response:
    """Any successful change of the files may change what the Knowledge Base holds."""
    session = g.get("session")  # unset on OPTIONS, HEAD and failed logins
    if (
        request.method in {"POST", "PUT", "PATCH", "DELETE"}
        and response.status_code < 400
        and isinstance(session, SessionData)
    ):
        scheduler.request_sync(session.user_id)
    return response


def _json(model: ApiModel, status: int = 200) -> tuple[Response, int]:
    return (
        Response(model.model_dump_json(by_alias=True), mimetype="application/json"),
        status,
    )


def _data_dir() -> Path:
    data_dir: Path = current_app.extensions["data_dir"]
    return data_dir


def _ref(
    names: dict[uuid.UUID, sharing.UserName], user_id: uuid.UUID | None
) -> UserRef | None:
    found = names.get(user_id) if user_id else None
    return UserRef(id=found.id, name=found.name) if found else None


async def _read(entry: FileEntry, status: int = 200) -> tuple[Response, int]:
    async with get_core_session() as session:
        hidden = await service.hidden_ids(session, entry.user_id, [entry.id])
        names = await sharing.names_of(
            session, {entry.created_by_id, entry.modified_by_id}
        )
    read = FileRead.model_validate(entry)
    update = {
        "effectively_hidden": entry.id in hidden,
        "created_by": _ref(names, entry.created_by_id),
        "modified_by": _ref(names, entry.modified_by_id),
    }
    return _json(read.model_copy(update=update), status)


@blueprint.get("")
@require_login
async def list_children() -> tuple[Response, int]:
    query = parse_query(ListQuery, request.args)
    raw_parent = request.args.get("parentId")
    parent_id = parse_uuid(raw_parent, "parentId") if raw_parent else None
    async with get_core_session() as session:
        user_id = current_user().user_id
        extra = tags.tag_filter(tags.normalize(query.tag)) if query.tag else None
        if query.visible or query.tag:  # a tag filter never shows hidden files
            visible = service.visible_clause(user_id)
            extra = visible if extra is None else extra & visible
        if not query.images:
            no_images = FileEntry.kind != "image"
            extra = no_images if extra is None else extra & no_images
        rows, total = await service.list_children(
            session,
            current_user().user_id,
            parent_id,
            query.limit,
            query.offset,
            query.kind,
            query.recursive,
            extra,
        )
        by_id = await tags.tags_for(session, user_id, rows)
        hidden = await service.hidden_ids(session, user_id, [r.id for r in rows])
        names = await sharing.names_of(
            session, {i for r in rows for i in (r.created_by_id, r.modified_by_id)}
        )
    items = [
        FileRead.model_validate(r).model_copy(
            update={
                "tags": by_id.get(r.id, []),
                "effectively_hidden": r.id in hidden,
                "created_by": _ref(names, r.created_by_id),
                "modified_by": _ref(names, r.modified_by_id),
            }
        )
        for r in rows
    ]
    return _json(FileList(items=items, total=total))


@blueprint.post("/folders")
@require_login
async def create_folder() -> tuple[Response, int]:
    data = parse(FolderCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        entry = await service.create_folder(
            session, current_user().user_id, _data_dir(), data.parent_id, data.name
        )
    return await _read(entry, 201)


@blueprint.post("/documents")
@require_login
async def create_document() -> tuple[Response, int]:
    data = parse(DocumentCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        entry = await service.create_document(
            session,
            current_user().user_id,
            _data_dir(),
            data.parent_id,
            data.name,
            data.content,
        )
    return await _read(entry, 201)


@blueprint.post("/upload")
@require_login
async def upload_pdf() -> tuple[Response, int]:
    request.max_content_length = _UPLOAD_BODY_LIMIT
    upload = request.files.get("file")
    if upload is None:
        raise UnprocessableError("missing_file", "Send the file in the 'file' field")
    raw_parent = request.form.get("parentId")
    parent_id = parse_uuid(raw_parent, "parentId") if raw_parent else None
    name = PurePosixPath((upload.filename or "").replace("\\", "/")).name
    async with get_core_session() as session:
        entry = await service.save_pdf(
            session,
            current_user().user_id,
            _data_dir(),
            parent_id,
            name,
            cast(BinaryIO, upload.stream),
        )
    return await _read(entry, 201)


@blueprint.post("/images")
@require_login
async def upload_image() -> tuple[Response, int]:
    upload = request.files.get("file")
    if upload is None:
        raise UnprocessableError("missing_file", "Send the file in the 'file' field")
    raw_parent = request.form.get("parentId")
    parent_id = parse_uuid(raw_parent, "parentId") if raw_parent else None
    name = PurePosixPath((upload.filename or "").replace("\\", "/")).name
    async with get_core_session() as session:
        entry = await service.save_image(
            session,
            current_user().user_id,
            _data_dir(),
            parent_id,
            name,
            cast(BinaryIO, upload.stream),
        )
    return await _read(entry, 201)


def _read_vault_files() -> list[tuple[PurePosixPath, bytes]]:
    uploads = request.files.getlist("files")
    paths = vault.check_paths(request.form.getlist("paths"))
    if len(uploads) != len(paths):
        raise UnprocessableError("paths_mismatch", "Send one path for each file")
    files, total = [], 0
    for upload, path in zip(uploads, paths, strict=True):
        data = upload.stream.read(vault.MAX_FILE_BYTES + 1)
        total += len(data)
        if len(data) > vault.MAX_FILE_BYTES or total > vault.MAX_TOTAL_BYTES:
            raise UnprocessableError("file_too_large", "A file or the vault is too big")
        files.append((path, data))
    return files


@blueprint.post("/vault-import")
@require_login
async def import_vault() -> tuple[Response, int]:
    request.max_content_length = vault.MAX_TOTAL_BYTES + 1024 * 1024
    files = _read_vault_files()
    raw_parent = request.form.get("parentId")
    parent_id = parse_uuid(raw_parent, "parentId") if raw_parent else None
    async with get_core_session() as session:
        ocr = await vault.user_ocr(session, current_app.extensions["notes_ocr_factory"])
        result: VaultResult = await vault.import_vault(
            session, current_user().user_id, _data_dir(), parent_id, files, ocr
        )
    return _json(result, 201)


@blueprint.post("/ocr")
@require_login
async def read_pdfs() -> tuple[Response, int]:
    data = parse(OcrBody, request.get_json(silent=True), "body")
    user_id = current_user().user_id
    async with get_core_session() as session:
        ocr = await vault.user_ocr(session, current_app.extensions["notes_ocr_factory"])
        if ocr is None:
            raise UnprocessableError("ocr_not_configured", "No OCR model is set up")
        todo = await ocr_job.pdfs_to_read(session, user_id, data.ids)
        job = Job(
            owner_id=user_id,
            kind=ocr_job.JOB_KIND,
            params={"ids": [str(i) for i in todo]},
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
    handler = ocr_job.make_handler(
        current_app.extensions["core_sessionmaker"], ocr, user_id, _data_dir(), todo
    )
    runner: JobRunner = current_app.extensions["jobs_runner"]
    runner.submit(handler, job.id, job.machine_id)
    return Response(
        JobRead.model_validate(job).model_dump_json(by_alias=True),
        mimetype="application/json",
    ), 202


@blueprint.get("/<entry_id>")
@require_login
async def get_entry(entry_id: str) -> tuple[Response, int]:
    async with get_core_session() as session:
        entry = await service.get_entry(
            session, current_user().user_id, parse_uuid(entry_id, "id")
        )
    return await _read(entry)


@blueprint.patch("/<entry_id>/visibility")
@require_login
async def set_visibility(entry_id: str) -> tuple[Response, int]:
    data = parse(VisibilityBody, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        entry = await service.set_hidden(
            session, current_user().user_id, parse_uuid(entry_id, "id"), data.hidden
        )
    return await _read(entry)


@blueprint.post("/<entry_id>/rename")
@require_login
async def rename(entry_id: str) -> tuple[Response, int]:
    data = parse(RenameBody, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        entry = await service.rename(
            session,
            current_user().user_id,
            _data_dir(),
            parse_uuid(entry_id, "id"),
            data.name,
        )
    return await _read(entry)


@blueprint.post("/<entry_id>/move")
@require_login
async def move(entry_id: str) -> tuple[Response, int]:
    data = parse(MoveBody, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        entry = await service.move(
            session,
            current_user().user_id,
            _data_dir(),
            parse_uuid(entry_id, "id"),
            data.parent_id,
        )
    return await _read(entry)


@blueprint.delete("/<entry_id>")
@require_login
async def delete(entry_id: str) -> tuple[str, int]:
    async with get_core_session() as session:
        await service.delete(
            session, current_user().user_id, _data_dir(), parse_uuid(entry_id, "id")
        )
    return "", 204


@blueprint.get("/<entry_id>/content")
@require_login
async def read_content(entry_id: str) -> tuple[Response, int]:
    async with get_core_session() as session:
        content = await service.read_md(
            session, current_user().user_id, _data_dir(), parse_uuid(entry_id, "id")
        )
    return _json(ContentBody(content=content))


async def _notify_change(
    session: AsyncSession, entry: FileEntry, editor_id: uuid.UUID, old: str, new: str
) -> None:
    await notify.notify_change(
        session,
        current_app.extensions["mailer"],
        current_app.extensions["frontend_origin"],
        entry,
        editor_id,
        old,
        new,
    )


@blueprint.put("/<entry_id>/content")
@require_login
async def write_content(entry_id: str) -> tuple[Response, int]:
    data = parse(ContentBody, request.get_json(silent=True), "body")
    user_id = current_user().user_id
    file_id = parse_uuid(entry_id, "id")
    async with get_core_session() as session:
        old = await service.read_md(session, user_id, _data_dir(), file_id)
        entry = await service.write_md(
            session, user_id, _data_dir(), file_id, data.content
        )
        await _notify_change(session, entry, user_id, old, data.content)
    return await _read(entry)


@blueprint.get("/<entry_id>/text")
@require_login
async def read_text(entry_id: str) -> tuple[Response, int]:
    async with get_core_session() as session:
        text = await service.read_text(
            session, current_user().user_id, parse_uuid(entry_id, "id")
        )
    return _json(TextBody(text=text))


@blueprint.get("/<entry_id>/download")
@require_login
async def download(entry_id: str) -> Response:
    async with get_core_session() as session:
        entry, path = await service.file_path(
            session, current_user().user_id, _data_dir(), parse_uuid(entry_id, "id")
        )
    if entry.kind == "image":
        mimetype = service.IMAGE_MIMES[Path(entry.name).suffix.lower()]
        inline = request.args.get("inline") == "1"
        response = send_file(
            path,
            as_attachment=not inline,
            download_name=entry.name,
            mimetype=mimetype,
        )
        if inline:  # the browser must never run it as a page
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return response
    return send_file(
        path,
        as_attachment=True,
        download_name=entry.name,
        mimetype="application/pdf"
        if entry.kind == "pdf"
        else "application/octet-stream",
    )


@blueprint.post("/<entry_id>/shares")
@require_login
async def create_share(entry_id: str) -> tuple[str, int]:
    data = parse(ShareCreate, request.get_json(silent=True), "body")
    async with get_core_session() as session:
        await sharing.share(
            session,
            current_app.extensions["mailer"],
            current_app.extensions["frontend_origin"],
            current_user().user_id,
            parse_uuid(entry_id, "id"),
            data.email,
            data.perm,
        )
    return "", 204


@blueprint.get("/<entry_id>/shares")
@require_login
async def list_shares(entry_id: str) -> tuple[Response, int]:
    async with get_core_session() as session:
        items = await sharing.list_shares(
            session, current_user().user_id, parse_uuid(entry_id, "id")
        )
    reads = [ShareRead(**vars(i)) for i in items]
    return _json(ShareList(items=reads, total=len(reads)))


@blueprint.delete("/<entry_id>/shares/<share_id>")
@require_login
async def delete_share(entry_id: str, share_id: str) -> tuple[str, int]:
    async with get_core_session() as session:
        await sharing.unshare(
            session,
            current_user().user_id,
            parse_uuid(entry_id, "id"),
            parse_uuid(share_id, "shareId"),
        )
    return "", 204


@blueprint.get("/shared-with-me")
@require_login
async def shared_with_me() -> tuple[Response, int]:
    query = parse_query(PageQuery, request.args)
    async with get_core_session() as session:
        rows, total = await sharing.list_shared_with_me(
            session, current_user().user_id, query.limit, query.offset
        )
        names = await sharing.names_of(
            session,
            {i for r in rows for i in (r.entry.created_by_id, r.entry.modified_by_id)},
        )
    items = [
        SharedEntryRead(
            id=r.entry.id,
            name=r.entry.name,
            kind=r.entry.kind,
            owner_name=r.owner,
            perm=r.perm,
            created_by=_ref(names, r.entry.created_by_id),
            modified_by=_ref(names, r.entry.modified_by_id),
            updated_at=r.entry.updated_at,
        )
        for r in rows
    ]
    return _json(SharedList(items=items, total=total))


@blueprint.get("/shared/<entry_id>/content")
@require_login
async def read_shared_content(entry_id: str) -> tuple[Response, int]:
    async with get_core_session() as session:
        content = await sharing.read_shared(
            session, current_user().user_id, _data_dir(), parse_uuid(entry_id, "id")
        )
    return _json(ContentBody(content=content))


@blueprint.put("/shared/<entry_id>/content")
@require_login
async def write_shared_content(entry_id: str) -> tuple[Response, int]:
    data = parse(ContentBody, request.get_json(silent=True), "body")
    user_id = current_user().user_id
    file_id = parse_uuid(entry_id, "id")
    async with get_core_session() as session:
        old = await sharing.read_shared(session, user_id, _data_dir(), file_id)
        entry = await sharing.write_shared(
            session, user_id, _data_dir(), file_id, data.content
        )
        await _notify_change(session, entry, user_id, old, data.content)
        names = await sharing.names_of(session, {entry.modified_by_id})
    return _json(
        SharedWriteRead(
            id=entry.id,
            size=entry.size,
            sha256=entry.sha256,
            updated_at=entry.updated_at,
            modified_by=_ref(names, entry.modified_by_id),
        )
    )
