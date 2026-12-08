"""The managed `.md` files of a `control/` folder (D13): scan, compose, hash.

Only known places are read (`AGENTS.md`, `skills/<name>/SKILL.md`, `prompts/*.md`,
`nodes/<node id>.md`); symlinks, oversized files and suspected secrets are
reported as validation errors and left out of what the agent sees.
"""

import hashlib
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

MAX_FILE_BYTES: int = 65_536
MAX_DESCRIPTION_CHARS: int = 1024
_NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
_STEM_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,99}$")
_SECTION_RE = re.compile(r"^## (role|node):(.*)$")
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS access key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("GitHub token", re.compile(r"ghp_[A-Za-z0-9]{36}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("API key", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
)

type FileKind = Literal["agents", "skill", "prompt", "node"]


@dataclass(frozen=True)
class ControlFile:
    """A valid control file; `path` is POSIX and relative to the control folder."""

    path: str
    kind: FileKind
    name: str
    description: str | None
    body: str
    sha256: str
    body_start_line: int = 1


@dataclass(frozen=True)
class ValidationIssue:
    """A refused file or folder; the message never echoes file content."""

    path: str
    message: str


@dataclass(frozen=True)
class Scope:
    """What the agent text is composed for: a node and a role, both optional."""

    node_id: str | None
    role: str | None


@dataclass(frozen=True)
class Composed:
    """The text the agent will see and the control files it came from."""

    text: str
    files: list[str]


class _Invalid(ValueError):
    """A file failed validation (internal, becomes a `ValidationIssue`)."""


@dataclass(frozen=True)
class ControlScan:
    """The result of `scan_control`: valid files and validation errors."""

    files: list[ControlFile]
    errors: list[ValidationIssue]

    def compose(self, scope: Scope, *, include_skills: bool = True) -> Composed:
        """AGENTS.md, then nodes/<node>.md, then prompts/<role>.md, then skill lines."""
        for value in (scope.node_id, scope.role):
            if value is not None and not _STEM_RE.fullmatch(value):
                raise ValueError("invalid node id or role")
        by_path = {f.path: f for f in self.files}
        picked = [
            by_path.get("AGENTS.md"),
            by_path.get(f"nodes/{scope.node_id}.md") if scope.node_id else None,
            by_path.get(f"prompts/{scope.role}.md") if scope.role else None,
        ]
        used = [f for f in picked if f is not None]
        parts: list[str] = []
        for f in used:
            text = (
                _select_agents(f.body, scope) if f.kind == "agents" else f.body.strip()
            )
            if text:
                parts.append(text)
        skills = (
            sorted((f for f in self.files if f.kind == "skill"), key=lambda f: f.name)
            if include_skills
            else []
        )
        if skills:
            parts.append(
                "Skills:\n" + "\n".join(f"- {f.name}: {f.description}" for f in skills)
            )
        return Composed(text="\n\n".join(parts), files=[f.path for f in used + skills])


def _parse_sections(body: str) -> tuple[str, list[tuple[str, str, str]]]:
    """Split `AGENTS.md` into its common prefix and `(kind, name, text)` sections."""
    common_lines: list[str] = []
    sections: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    current_key: tuple[str, str] | None = None
    current_lines: list[str] = []
    fence: tuple[str, int] | None = None
    for line in body.splitlines():
        if fence is not None:
            char, length = fence
            if re.match(rf"^ {{0,3}}{re.escape(char)}{{{length},}}\s*$", line):
                fence = None
            if current_key is None:
                common_lines.append(line)
            else:
                current_lines.append(line)
            continue
        fence_match = _FENCE_OPEN_RE.match(line)
        if fence_match:
            marker, rest = fence_match.group(1), fence_match.group(2)
            if marker[0] == "~" or "`" not in rest:
                fence = (marker[0], len(marker))
                if current_key is None:
                    common_lines.append(line)
                else:
                    current_lines.append(line)
                continue
        match = _SECTION_RE.match(line)
        if match:
            kind, raw_name = match.group(1), match.group(2).strip()
            if not _STEM_RE.fullmatch(raw_name):
                raise _Invalid(f"invalid {kind} section name")
            key = (kind, raw_name)
            if key in seen:
                raise _Invalid(f"duplicate {kind} section: {raw_name}")
            seen.add(key)
            if current_key is not None:
                sections.append(
                    (current_key[0], current_key[1], "\n".join(current_lines).strip())
                )
            current_key = key
            current_lines = [line]
        elif current_key is None:
            common_lines.append(line)
        else:
            current_lines.append(line)
    if current_key is not None:
        sections.append(
            (current_key[0], current_key[1], "\n".join(current_lines).strip())
        )
    return "\n".join(common_lines).strip(), sections


def _select_agents(body: str, scope: Scope) -> str:
    """Common prefix before the first section heading, plus matching sections."""
    common, sections = _parse_sections(body)
    if not sections:
        return body.strip()
    parts: list[str] = []
    if common:
        parts.append(common)
    for kind, name, text in sections:
        if (kind == "role" and name == scope.role) or (
            kind == "node" and name == scope.node_id
        ):
            if text:
                parts.append(text)
    return "\n\n".join(parts)


def _frontmatter(text: str) -> tuple[dict[str, str], str]:
    """`key: value` pairs between leading `---` lines, and the body after them."""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 3)
    if end == -1:
        raise _Invalid("frontmatter is not closed")
    fields: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise _Invalid("frontmatter line without a colon")
        fields[key.strip()] = value.strip().strip("\"'")
    return fields, text[end + 5 :]


def _read(path: Path) -> tuple[bytes, str]:
    if path.is_symlink() or path.is_junction():
        raise _Invalid("symlinks are not allowed")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise _Invalid("file is over 64 KiB")
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        raise _Invalid("file is not UTF-8") from None
    for label, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            raise _Invalid(f"suspected secret ({label})")
    return raw, text


def _load(root: Path, path: Path, kind: FileKind, name: str) -> ControlFile:
    if not path.resolve().is_relative_to(root):
        raise _Invalid("path leaves the control folder")
    raw, text = _read(path)
    fields, body = _frontmatter(text)
    description = fields.get("description")
    if description is not None and len(description) > MAX_DESCRIPTION_CHARS:
        raise _Invalid("description is over 1024 characters")
    if "name" in fields and not _NAME_RE.fullmatch(fields["name"]):
        raise _Invalid("name must be lowercase letters, digits and hyphens, at most 64")
    if kind == "agents":
        _parse_sections(body)
    if kind == "skill":
        if fields.get("name") != name:
            raise _Invalid("skill name must match its folder")
        if not description:
            raise _Invalid("skill needs a description")
    rel = path.relative_to(root).as_posix()
    sha = hashlib.sha256(raw).hexdigest()
    frontmatter_lines = text[: len(text) - len(body)].count("\n")
    return ControlFile(rel, kind, name, description, body, sha, 1 + frontmatter_lines)


def _candidates(
    root: Path, errors: list[ValidationIssue]
) -> list[tuple[Path, FileKind, str]]:
    found: list[tuple[Path, FileKind, str]] = []
    if (root / "AGENTS.md").exists() or (root / "AGENTS.md").is_symlink():
        found.append((root / "AGENTS.md", "agents", "AGENTS"))
    folders: tuple[tuple[str, FileKind], ...] = (
        ("prompts", "prompt"),
        ("nodes", "node"),
    )
    for folder, kind in folders:
        for path in _children(root, root / folder, errors):
            if path.suffix == ".md":
                found.append((path, kind, path.stem))
    for skill_dir in _children(root, root / "skills", errors):
        if _is_link(skill_dir):
            errors.append(
                ValidationIssue(_rel(root, skill_dir), "symlinks are not allowed")
            )
        elif skill_dir.is_dir():
            found.append((skill_dir / "SKILL.md", "skill", skill_dir.name))
    return found


def _children(root: Path, folder: Path, errors: list[ValidationIssue]) -> list[Path]:
    if _is_link(folder):
        errors.append(ValidationIssue(_rel(root, folder), "symlinks are not allowed"))
        return []
    return sorted(folder.iterdir()) if folder.is_dir() else []


def _is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def scan_control(root: Path) -> ControlScan:
    """Read and validate the managed `.md` files of a control folder."""
    if _is_link(root):
        return ControlScan([], [ValidationIssue(".", "symlinks are not allowed")])
    if not root.is_dir():
        return ControlScan([], [])
    root = root.resolve()
    files: list[ControlFile] = []
    errors: list[ValidationIssue] = []
    for path, kind, name in _candidates(root, errors):
        rel = _rel(root, path)
        if not path.exists() and not path.is_symlink():
            continue  # a skill folder without SKILL.md
        try:
            if kind in ("prompt", "node") and not _STEM_RE.fullmatch(name):
                raise _Invalid("file name must be a valid id")
            files.append(_load(root, path, kind, name))
        except _Invalid as exc:
            errors.append(ValidationIssue(rel, str(exc)))
    return ControlScan(files, errors)


def hash_files(files: Iterable[ControlFile]) -> str:
    """One SHA-256 over the sorted (path, sha256) pairs: the value a run stores."""
    digest = hashlib.sha256()
    for path, sha in sorted((f.path, f.sha256) for f in files):
        digest.update(f"{path}\0{sha}\n".encode())
    return digest.hexdigest()
