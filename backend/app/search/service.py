"""One search over local files and the user's Google Drive."""

import uuid
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import TokenCipher
from app.core.errors import DomainError
from app.drive import service as drive
from app.drive.client import DriveConfig, DriveHttp
from app.files import service as files
from app.search.schemas import SearchItem, SearchParams, SearchResult


async def _local(
    session: AsyncSession, user_id: uuid.UUID, data_dir: Path, params: SearchParams
) -> list[SearchItem]:
    folders_only = params.type == "folder"
    found: list[SearchItem] = []
    named = await files.search_names(
        session, user_id, params.q, params.limit, folders_only
    )
    for entry, parent in named:
        found.append(
            SearchItem(
                id=str(entry.id),
                name=entry.name,
                type="folder" if entry.kind == "folder" else "file",
                source="local",
                parent_name=parent,
            )
        )
    if folders_only:
        return found
    # After the name matches: md files whose text holds the query.
    inside = await files.search_content(
        session, user_id, data_dir, params.q, params.limit, {e.id for e, _ in named}
    )
    for entry, snippet in inside:
        found.append(
            SearchItem(
                id=str(entry.id),
                name=entry.name,
                type="file",
                source="local",
                snippet=snippet,
            )
        )
    return found


async def search(
    session: AsyncSession,
    cipher: TokenCipher | None,
    config: DriveConfig | None,
    http: DriveHttp,
    user_id: uuid.UUID,
    data_dir: Path,
    params: SearchParams,
) -> SearchResult:
    items: list[SearchItem] = []
    if params.scope in ("all", "local"):
        items += await _local(session, user_id, data_dir, params)
    if params.scope == "local" or config is None:
        return SearchResult(items=items, drive_connected=False)
    try:
        hits = await drive.search(
            session,
            cipher,
            config,
            http,
            user_id,
            params.q,
            params.type == "folder",
            params.limit,
        )
    except DomainError as error:
        # Not connected is normal; another Drive failure must not hide local hits.
        if error.code == "drive_not_connected":
            return SearchResult(items=items, drive_connected=False)
        return SearchResult(
            items=items,
            drive_connected=error.code != "drive_token_revoked",
            drive_error=error.code,
        )
    items += [
        SearchItem(
            id=h.id,
            name=h.name,
            type="folder" if h.is_folder else "file",
            source="drive",
            web_url=h.web_url,
        )
        for h in hits
    ]
    return SearchResult(items=items, drive_connected=True)
