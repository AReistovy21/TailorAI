"""The `model_download` job (P11.3), run by the agent as its own process.

    python -I -X utf8 download.py '{"params": {...}, "modelsRoot": "<folder>"}'

Prints progress lines, then one JSON line: `{"pathName", "size", "sha256"}` (exit 0)
or `{"error", "message"}` (exit 2). With `-I` the agent package is not importable, so
this file stands alone and the agent imports its checks from here. Public models only:
no token is ever sent (P11.6). Nothing printed names a host path.
"""

import hashlib
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ID = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+")
DIR_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
DISK_RESERVE = 1024**3  # leave 1 GiB free
CHUNK = 1024 * 1024
REFUSED_EXIT = 2
MAX_FILES = 10_000


class Refused(Exception):
    """The download stops with a code the server shows to the user."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(code)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Spec:
    repo_id: str
    revision: str
    filename: str | None
    target_dir_name: str
    max_bytes: int | None


def _has_control(value: str) -> bool:
    return any(ord(char) < 32 or ord(char) == 127 for char in value)


def is_safe_relative_path(value: str) -> bool:
    """`/`-separated names inside a folder: never absolute, never `..`."""
    if not value or len(value) > 255 or value.startswith("/"):
        return False
    if "\\" in value or ":" in value or _has_control(value):
        return False
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return False
    # Windows drops a trailing dot or space: `foo.` would land on `foo`.
    if any(part.endswith((".", " ")) for part in parts):
        return False
    return parts[0].lower() != ".cache"  # the Hub library's own folder


def _no_dots(value: str) -> bool:
    return all(part not in {".", ".."} for part in value.split("/"))


def check_params(params: dict[str, object]) -> Spec:
    """The params of a download, checked again on the agent; ValueError if unsafe."""
    repo_id = params.get("repoId")
    revision = params.get("revision", "main")
    filename = params.get("filename")
    folder = params.get("targetDirName")
    max_bytes = params.get("maxBytes")
    if not isinstance(repo_id, str) or not REPO_ID.fullmatch(repo_id):
        raise ValueError("repoId")
    if not isinstance(folder, str) or not DIR_NAME.fullmatch(folder):
        raise ValueError("targetDirName")
    if folder.endswith(".") or not _no_dots(repo_id):
        raise ValueError("dot segment")
    if not isinstance(revision, str) or not 1 <= len(revision) <= 100:
        raise ValueError("revision")
    if _has_control(revision):
        raise ValueError("revision")
    if filename is not None and (
        not isinstance(filename, str) or not is_safe_relative_path(filename)
    ):
        raise ValueError("filename")
    if max_bytes is not None and (type(max_bytes) is not int or max_bytes < 1):
        raise ValueError("maxBytes")
    return Spec(repo_id, revision, filename, folder, max_bytes)


def space_error(total: int | None, max_bytes: int | None, free: int) -> str | None:
    """`too_large` or `insufficient_disk` when the Hub's sizes do not fit; None
    when they fit or when the Hub gave no sizes (nothing to check)."""
    if total is None:
        return None
    if max_bytes is not None and total > max_bytes:
        return "too_large"
    if total > free - DISK_RESERVE:
        return "insufficient_disk"
    return None


def manifest_sha256(hashes: dict[str, str]) -> str:
    """SHA-256 of `<sha256>  <name>` lines sorted by name (the `sha256sum` format)."""
    lines = "".join(f"{sha}  {name}\n" for name, sha in sorted(hashes.items()))
    return hashlib.sha256(lines.encode()).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _escape() -> Refused:
    return Refused("path_escape", "A path of the download leaves its folder.")


def target_folder(models_root: Path, name: str) -> Path:
    """`<models root>/<name>`, created; refused if it is a link or not a folder."""
    models_root.mkdir(parents=True, exist_ok=True)
    target = models_root / name
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise _escape()
    target.mkdir(exist_ok=True)
    if not target.resolve().is_relative_to(models_root.resolve()):
        raise _escape()  # a junction or similar that is_symlink does not see
    return target


def check_inside(target: Path, name: str) -> Path:
    """`target/name` with no link on the way and inside `target` once resolved."""
    path = target
    for part in name.split("/"):
        path = path / part
        if path.is_symlink():
            raise _escape()
    if not path.resolve().is_relative_to(target.resolve()):
        raise _escape()
    return path


def _say(line: str) -> None:
    print(line, flush=True)


def _endpoint() -> str | None:
    return os.environ.get("HF_ENDPOINT") or None


def _listing(spec: Spec) -> dict[str, tuple[int, str | None]]:
    """name -> (size, LFS SHA-256) of the files to download, from the Hub."""
    from huggingface_hub import HfApi
    from huggingface_hub.hf_api import RepoFile

    api = HfApi(endpoint=_endpoint(), token=False)
    tree = api.list_repo_tree(
        spec.repo_id, recursive=True, revision=spec.revision, token=False
    )
    files = {
        item.path: (item.size, item.lfs.sha256 if item.lfs else None)
        for item in tree
        if isinstance(item, RepoFile)
    }
    if spec.filename is not None:
        if spec.filename not in files:
            raise Refused("file_not_found", "The file is not in this repository.")
        files = {spec.filename: files[spec.filename]}
    if not all(is_safe_relative_path(name) for name in files):
        raise _escape()  # a Hub that names files outside the folder
    if len(files) > MAX_FILES:
        raise Refused("too_many_files", f"The repository has over {MAX_FILES} files.")
    if len({name.casefold() for name in files}) != len(files):
        raise Refused(
            "case_collision", "Two files differ only by case: they would collide."
        )
    return files


def _fetch(spec: Spec, target: Path, name: str) -> None:
    from huggingface_hub import hf_hub_download

    hf_hub_download(
        spec.repo_id,
        name,
        revision=spec.revision,
        local_dir=target,
        token=False,
        endpoint=_endpoint(),
    )


def _check_space(total: int, spec: Spec, models_root: Path) -> None:
    error = space_error(total, spec.max_bytes, shutil.disk_usage(models_root).free)
    if error == "too_large":
        raise Refused("too_large", "The files are larger than the allowed size.")
    if error == "insufficient_disk":
        raise Refused("insufficient_disk", "Not enough free disk space.")


def run(spec: Spec, models_root: Path) -> dict[str, object]:
    """Download, check and measure; returns the job output."""
    files = _listing(spec)
    total = sum(size for size, _ in files.values())  # the tree always has sizes
    models_root.mkdir(parents=True, exist_ok=True)
    _check_space(total, spec, models_root)
    target = target_folder(models_root, spec.target_dir_name)
    hashes: dict[str, str] = {}
    size = 0
    for index, (name, (listed, lfs_sha)) in enumerate(sorted(files.items()), 1):
        check_inside(target, name)
        _say(f"Downloading {index}/{len(files)}: {name} ({listed} bytes)")
        _fetch(spec, target, name)
        path = check_inside(target, name)
        actual = path.stat().st_size
        if actual != listed:
            raise Refused("size_mismatch", "A file has not the size the Hub gave.")
        hashes[name] = file_sha256(path)
        if lfs_sha is not None and hashes[name] != lfs_sha:
            raise Refused("checksum_mismatch", "A file has a wrong SHA-256.")
        size += actual
        _say(f"Downloaded {index}/{len(files)}: {name}")
    if spec.filename is not None:
        path_name = f"{spec.target_dir_name}/{spec.filename}"
        return {"pathName": path_name, "size": size, "sha256": hashes[spec.filename]}
    return {
        "pathName": spec.target_dir_name,
        "size": size,
        "sha256": manifest_sha256(hashes),
    }


def _hub_error(error: Exception) -> Refused:
    from huggingface_hub import errors

    if isinstance(error, errors.RepositoryNotFoundError | errors.GatedRepoError):
        return Refused("repo_not_found", "The repository is not public or not found.")
    if isinstance(error, errors.RevisionNotFoundError):
        return Refused("revision_not_found", "The revision is not in the repository.")
    if isinstance(error, errors.EntryNotFoundError):
        return Refused("file_not_found", "The file is not in this repository.")
    # Only the class name: library messages can carry host paths or URLs.
    return Refused("download_failed", f"The download failed ({type(error).__name__}).")


def _emit_error(refused: Refused) -> int:
    _say(json.dumps({"error": refused.code, "message": refused.message}))
    return REFUSED_EXIT


def main(argv: list[str]) -> int:
    # Library warnings and native (hf-xet) output can name host paths: silence fd 2.
    os.dup2(os.open(os.devnull, os.O_WRONLY), 2)
    sys.stderr = open(os.devnull, "w")  # noqa: SIM115  # lives as long as the process
    try:
        request = json.loads(argv[1])
        params = request["params"]
        if not isinstance(params, dict):
            raise ValueError("params")
        spec = check_params(params)
        output = run(spec, Path(request["modelsRoot"]))
    except Refused as refused:
        return _emit_error(refused)
    except (ValueError, KeyError, IndexError):
        return _emit_error(
            Refused("invalid_job_params", "The job parameters are not valid.")
        )
    except Exception as error:  # noqa: BLE001  # every failure becomes a job error
        return _emit_error(_hub_error(error))
    _say(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))


def clean_up(models_root: Path, name: str, existed: bool) -> None:
    """After a download that did not succeed: remove the folder it created, or only
    the Hub library's partial files when the folder was already there. Never
    follows a link out of the models folder."""
    target = models_root / name
    if target.is_symlink() or target.is_junction() or not target.is_dir():
        return
    if not target.resolve().is_relative_to(models_root.resolve()):
        return
    if not existed:
        shutil.rmtree(target, ignore_errors=True)
        return
    shutil.rmtree(target / ".cache" / "huggingface" / "download", ignore_errors=True)
    for root, _dirs, names in os.walk(target):  # os.walk does not follow links
        for leftover in names:
            if leftover.endswith(".incomplete"):
                (Path(root) / leftover).unlink(missing_ok=True)
