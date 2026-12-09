"""Google OAuth and Drive over HTTPS: a small Protocol, one stdlib implementation."""

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from email.message import Message
from typing import IO, BinaryIO, Protocol, cast
from urllib.parse import quote, urlencode, urlsplit

from app.core.settings import Settings

TIMEOUT_SECONDS = 30.0
ALLOWED_HOSTS = frozenset(
    {"accounts.google.com", "oauth2.googleapis.com", "www.googleapis.com"}
)
AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"
FILES_URL = "https://www.googleapis.com/drive/v3/files"
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"
READONLY_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
SCOPE = f"{DRIVE_SCOPE} openid email"
UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
FOLDER_MIME = "application/vnd.google-apps.folder"
DRIVE_ID = re.compile(r"^[A-Za-z0-9_-]{10,100}$")
_FIELDS = "nextPageToken,files(id,name,mimeType,md5Checksum,modifiedTime,size)"

type Json = dict[str, object]


class DriveHttpError(Exception):
    """Google answered with an error status, or could not be reached (status 0)."""

    def __init__(self, status: int, error: str | None) -> None:
        super().__init__(f"google answered {status}")
        self.status = status
        self.error = error  # Google's short error code, e.g. "invalid_grant"


@dataclass(frozen=True)
class DriveConfig:
    client_id: str
    client_secret: str
    redirect_uri: str


def build_drive_config(settings: Settings) -> DriveConfig | None:
    """None (Drive not configured) unless the client id and secret are set."""
    if not settings.google_drive_client_id or not settings.google_drive_client_secret:
        return None
    return DriveConfig(
        settings.google_drive_client_id,
        settings.google_drive_client_secret,
        settings.google_drive_redirect_uri
        or f"{settings.allowed_origin}/api/lab/drive/callback",
    )


class DriveHttp(Protocol):
    def post_form(self, url: str, data: dict[str, str]) -> Json: ...

    def get_json(self, url: str, token: str) -> Json: ...

    def open_bytes(self, url: str, token: str) -> BinaryIO:
        """A stream of the body; the caller closes it."""
        ...

    def patch_bytes(self, url: str, token: str, body: bytes, content_type: str) -> Json:
        """PATCH a body (a media upload); the JSON answer."""
        ...

    def send_json(self, method: str, url: str, token: str, body: Json | None) -> Json:
        """POST, PATCH or DELETE with a JSON body; the JSON answer ({} if empty)."""
        ...


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: the answer is an error, not another host."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: Message,
        newurl: str,
    ) -> None:
        return None


_OPENER = urllib.request.build_opener(NoRedirect)


def _check(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
        raise DriveHttpError(0, None)


def _open(request: urllib.request.Request) -> BinaryIO:
    _check(request.full_url)
    try:
        return cast(BinaryIO, _OPENER.open(request, timeout=TIMEOUT_SECONDS))
    except urllib.error.HTTPError as error:
        raise DriveHttpError(error.code, _error_code(error)) from None
    except (urllib.error.URLError, TimeoutError):
        raise DriveHttpError(0, None) from None


def _error_code(error: urllib.error.HTTPError) -> str | None:
    try:
        body = json.loads(error.read(64 * 1024))
    except (ValueError, OSError):
        return None
    code = body.get("error") if isinstance(body, dict) else None
    return code if isinstance(code, str) else None


def _json(stream: BinaryIO) -> Json:
    with stream:
        raw = stream.read(4 * 1024 * 1024)
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except ValueError:
        raise DriveHttpError(0, None) from None
    if not isinstance(body, dict):
        raise DriveHttpError(0, None)
    return body


class UrllibDriveHttp:
    """The real layer: https to three Google hosts, a timeout, no redirects."""

    def post_form(self, url: str, data: dict[str, str]) -> Json:
        request = urllib.request.Request(  # noqa: S310 - checked by _open
            url, data=urlencode(data).encode(), method="POST"
        )
        return _json(_open(request))

    def get_json(self, url: str, token: str) -> Json:
        return _json(_open(_get(url, token)))

    def open_bytes(self, url: str, token: str) -> BinaryIO:
        return _open(_get(url, token))

    def patch_bytes(self, url: str, token: str, body: bytes, content_type: str) -> Json:
        request = urllib.request.Request(  # noqa: S310 - checked by _open
            url,
            data=body,
            method="PATCH",
            headers={"Authorization": f"Bearer {token}", "Content-Type": content_type},
        )
        return _json(_open(request))

    def send_json(self, method: str, url: str, token: str, body: Json | None) -> Json:
        request = urllib.request.Request(  # noqa: S310 - checked by _open
            url,
            data=None if body is None else json.dumps(body).encode(),
            method=method,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        return _json(_open(request))


def _get(url: str, token: str) -> urllib.request.Request:
    return urllib.request.Request(  # noqa: S310 - checked by _open
        url, headers={"Authorization": f"Bearer {token}"}
    )


def authorization_url(
    config: DriveConfig, state: str, code_challenge: str, scope: str = SCOPE
) -> str:
    query = urlencode(
        {
            "client_id": config.client_id,
            "redirect_uri": config.redirect_uri,
            "response_type": "code",
            "scope": scope,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "false",
        }
    )
    return f"{AUTHORIZE_URL}?{query}"


def exchange_code(
    http: DriveHttp, config: DriveConfig, code: str, verifier: str
) -> Json:
    return http.post_form(
        TOKEN_URL,
        {
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": verifier,
            "client_id": config.client_id,
            "client_secret": config.client_secret,
            "redirect_uri": config.redirect_uri,
        },
    )


def refresh_access_token(http: DriveHttp, config: DriveConfig, refresh: str) -> str:
    answer = http.post_form(
        TOKEN_URL,
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh,
            "client_id": config.client_id,
            "client_secret": config.client_secret,
        },
    )
    token = answer.get("access_token")
    if not isinstance(token, str) or not token:
        raise DriveHttpError(0, None)
    return token


def revoke(http: DriveHttp, token: str) -> None:
    http.post_form(REVOKE_URL, {"token": token})


def account_email(http: DriveHttp, access: str) -> str | None:
    email = http.get_json(USERINFO_URL, access).get("email")
    return email if isinstance(email, str) else None


def list_children(
    http: DriveHttp,
    access: str,
    parent: str,
    page_token: str | None = None,
    folders_only: bool = False,
) -> tuple[list[dict[str, str]], str | None]:
    """One page (100) of the live children of a validated Drive id."""
    if parent != "root" and not DRIVE_ID.fullmatch(parent):
        raise ValueError("bad drive id")
    q = f"'{parent}' in parents and trashed = false"
    if folders_only:
        q += f" and mimeType = '{FOLDER_MIME}'"
    params = {"q": q, "pageSize": "100", "fields": _FIELDS, "orderBy": "name"}
    if page_token:
        params["pageToken"] = page_token
    answer = http.get_json(f"{FILES_URL}?{urlencode(params)}", access)
    raw = answer.get("files")
    items = [
        {k: v for k, v in f.items() if isinstance(v, str)}
        for f in (raw if isinstance(raw, list) else [])
        if isinstance(f, dict)
    ]
    items = [
        i
        for i in items
        if DRIVE_ID.fullmatch(i.get("id", ""))
        and (not folders_only or i.get("mimeType") == FOLDER_MIME)
    ]
    token = answer.get("nextPageToken")
    return items, token if isinstance(token, str) and token else None


def download_url(file_id: str, export_as: str | None) -> str:
    if not DRIVE_ID.fullmatch(file_id):
        raise ValueError("bad drive id")
    if export_as:
        return f"{FILES_URL}/{file_id}/export?mimeType={quote(export_as, safe='')}"
    return f"{FILES_URL}/{file_id}?alt=media"


def search_files(
    http: DriveHttp, access: str, query: str, folders_only: bool, limit: int
) -> list[dict[str, str]]:
    """Live Drive files and folders whose name contains the text (one page)."""
    literal = query.replace("\\", "\\\\").replace("'", "\\'")
    q = f"name contains '{literal}' and trashed = false"
    if folders_only:
        q += f" and mimeType = '{FOLDER_MIME}'"
    params = {
        "q": q,
        "pageSize": str(limit),
        "fields": "files(id,name,mimeType,webViewLink)",
        "orderBy": "name",
    }
    answer = http.get_json(f"{FILES_URL}?{urlencode(params)}", access)
    raw = answer.get("files")
    items = [
        {k: v for k, v in f.items() if isinstance(v, str)}
        for f in (raw if isinstance(raw, list) else [])
        if isinstance(f, dict)
    ]
    return [i for i in items if DRIVE_ID.fullmatch(i.get("id", ""))][:limit]


_LIVE_FIELDS = (
    "id,name,mimeType,md5Checksum,modifiedTime,size,webViewLink,parents,"
    "capabilities/canEdit"
)


def _clean(raw: object) -> dict[str, str] | None:
    """String fields of a Drive file plus `canEdit`; None if it is not valid."""
    if not isinstance(raw, dict):
        return None
    item = {k: v for k, v in raw.items() if isinstance(v, str)}
    caps = raw.get("capabilities")
    item["canEdit"] = (
        "true" if isinstance(caps, dict) and caps.get("canEdit") is True else "false"
    )
    parents = raw.get("parents")
    if isinstance(parents, list) and parents and isinstance(parents[0], str):
        item["parent"] = parents[0]
    return item if DRIVE_ID.fullmatch(item.get("id", "")) else None


def browse_children(
    http: DriveHttp, access: str, parent: str, page_token: str | None
) -> tuple[list[dict[str, str]], str | None]:
    """One page (100) of live children, folders first then by name."""
    if parent != "root" and not DRIVE_ID.fullmatch(parent):
        raise ValueError("bad drive id")
    params = {
        "q": f"'{parent}' in parents and trashed = false",
        "pageSize": "100",
        "fields": f"nextPageToken,files({_LIVE_FIELDS})",
        "orderBy": "folder,name",
    }
    if page_token:
        params["pageToken"] = page_token
    answer = http.get_json(f"{FILES_URL}?{urlencode(params)}", access)
    raw = answer.get("files")
    items = [c for f in (raw if isinstance(raw, list) else []) if (c := _clean(f))]
    token = answer.get("nextPageToken")
    return items, token if isinstance(token, str) and token else None


def file_meta(http: DriveHttp, access: str, file_id: str) -> dict[str, str]:
    """Metadata of one validated Drive id (`parent` is its first parent)."""
    if file_id != "root" and not DRIVE_ID.fullmatch(file_id):
        raise ValueError("bad drive id")
    url = f"{FILES_URL}/{file_id}?{urlencode({'fields': _LIVE_FIELDS})}"
    meta = _clean(http.get_json(url, access))
    if meta is None:
        raise DriveHttpError(0, None)
    return meta


def upload_text(
    http: DriveHttp,
    access: str,
    file_id: str,
    data: bytes,
    mime: str = "text/plain",
) -> tuple[str | None, str | None]:
    """Replace the content of a file, sending its own type so Drive keeps it."""
    if not DRIVE_ID.fullmatch(file_id):
        raise ValueError("bad drive id")
    query = urlencode(
        {"uploadType": "media", "fields": "md5Checksum,modifiedTime"}, safe=","
    )
    answer = http.patch_bytes(
        f"{UPLOAD_URL}/{file_id}?{query}", access, data, f"{mime}; charset=UTF-8"
    )
    md5, modified = answer.get("md5Checksum"), answer.get("modifiedTime")
    return (
        md5 if isinstance(md5, str) else None,
        modified if isinstance(modified, str) else None,
    )
