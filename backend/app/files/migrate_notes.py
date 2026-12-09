"""One-shot: the old database notes become .md files in the user's Files.

Runs inside Alembic revision 0018 (sync connection) and can be run again:
a note whose id is already a file is skipped. The file takes the note's id,
so ids kept by the graph, exams and tutor citations stay valid.
"""

import hashlib
import re
import uuid
from pathlib import Path

from sqlalchemy import Connection, text

from app.core.errors import UnprocessableError
from app.files.paths import MAX_NAME, safe_path, validate_name

FOLDER = "Vecchie note"
_BAD = re.compile(r'[\x00-\x1f<>:"/\|?*]')


def _file_name(title: str, taken: set[str]) -> str:
    """`title.md` made safe for Files and unique in the folder (no case)."""
    stem = _BAD.sub("-", title).strip(" .")[: MAX_NAME - 8] or "Senza titolo"
    candidate, n = f"{stem}.md", 0
    while True:
        try:
            validate_name(candidate)
            if candidate.lower() not in taken:
                return candidate
        except UnprocessableError:
            stem = f"{stem}_"  # reserved name such as CON
        n += 1
        candidate = f"{stem}-{n}.md"


def _insert(conn: Connection, **row: object) -> None:
    conn.execute(
        text(
            "INSERT INTO file_entries (id, user_id, parent_id, name, rel_path, kind, "
            "size, sha256) VALUES (:id, :user_id, :parent_id, :name, :rel_path, "
            ":kind, :size, :sha256)"
        ),
        row,
    )


def _folder(conn: Connection, user_id: uuid.UUID, root: Path) -> tuple[uuid.UUID, str]:
    for n in range(1000):
        name = FOLDER if n == 0 else f"{FOLDER}-{n}"
        row = conn.execute(
            text(
                "SELECT id, kind, name FROM file_entries "
                "WHERE user_id = :u AND lower(rel_path) = :p"
            ),
            {"u": user_id, "p": name.lower()},
        ).first()
        if row is not None and row.kind == "folder":
            return row.id, row.name
        if row is None:
            folder_id = uuid.uuid4()
            _insert(
                conn, id=folder_id, user_id=user_id, parent_id=None, name=name,
                rel_path=name, kind="folder", size=None, sha256=None,
            )  # fmt: skip
            safe_path(root, name).mkdir(exist_ok=True)
            return folder_id, name
    raise RuntimeError("no free name for the notes folder")


def migrate(conn: Connection, data_dir: Path) -> int:
    """Create the files of every note not yet migrated; return how many."""
    users = conn.execute(
        text(
            "SELECT DISTINCT n.user_id FROM notes n WHERE NOT EXISTS "
            "(SELECT 1 FROM file_entries f WHERE f.id = n.id)"
        )
    ).scalars()
    created = 0
    for user_id in list(users):
        root = data_dir / "files" / str(user_id)
        root.mkdir(parents=True, exist_ok=True)
        folder_id, folder = _folder(conn, user_id, root)
        taken = {
            r.lower()
            for r in conn.execute(
                text("SELECT name FROM file_entries WHERE parent_id = :p"),
                {"p": folder_id},
            ).scalars()
        }
        notes = conn.execute(
            text(
                "SELECT id, title, body FROM notes WHERE user_id = :u AND NOT EXISTS "
                "(SELECT 1 FROM file_entries f WHERE f.id = notes.id) "
                "ORDER BY created_at, id"
            ),
            {"u": user_id},
        )
        for note in notes.fetchall():
            name = _file_name(note.title, taken)
            taken.add(name.lower())
            data = (note.body or "").encode()
            safe_path(root, f"{folder}/{name}").write_bytes(data)
            _insert(
                conn, id=note.id, user_id=user_id, parent_id=folder_id, name=name,
                rel_path=f"{folder}/{name}", kind="md", size=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
            )  # fmt: skip
            created += 1
    return created
