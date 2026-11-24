"""Adapter over the Hugging Face Hub HTTP API (the only code that holds HF_TOKEN)."""

import json
import urllib.error
import urllib.request
from collections.abc import Sequence
from typing import IO, Protocol
from urllib.parse import quote, urlencode, urljoin, urlsplit

from app.lab.hf_connector.errors import HubAccessError, HubError, ModelNotFoundError

HUB_URL = "https://huggingface.co"
TIMEOUT_SECONDS = 30.0
MAX_REDIRECTS = 5
_REDIRECT_CODES = (301, 302, 303, 307, 308)

type JsonObject = dict[str, object]


class HubClient(Protocol):
    def model_info(self, model_id: str) -> JsonObject:
        """Repository metadata, including file sizes."""
        ...

    def get_json_file(self, model_id: str, filename: str) -> JsonObject | None:
        """A JSON file of the repository, or None when the repository lacks it."""
        ...


class HubSearchClient(Protocol):
    def search_models(
        self,
        *,
        pipeline_tag: str | None,
        tags: Sequence[str],
        search: str | None,
        limit: int,
    ) -> list[JsonObject]:
        """Most downloaded models matching the filters."""
        ...


class HubFileSource(Protocol):
    def open_file(self, model_id: str, file_name: str) -> IO[bytes]:
        """The bytes of one repository file; the caller closes the stream."""
        ...


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Redirects are followed by hand, so the token can be kept off other hosts."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _origin(url: str) -> tuple[str, str]:
    parts = urlsplit(url)
    return parts.scheme, parts.netloc


class UrllibHubClient:
    def __init__(self, token: str | None, base_url: str = HUB_URL) -> None:
        self._token = token
        self._base_url = base_url

    def open_file(self, model_id: str, file_name: str) -> IO[bytes]:
        return self._open(
            f"{self._base_url}/{quote(model_id)}/resolve/main/{quote(file_name)}"
        )

    def _open(self, url: str) -> IO[bytes]:
        """GET `url`, following redirects by hand so the token never leaves the Hub."""
        hub = _origin(self._base_url)
        for _ in range(MAX_REDIRECTS + 1):
            request = urllib.request.Request(url)
            # Same origin only: the scheme is part of it, so https -> http drops it too.
            if self._token and _origin(url) == hub:
                request.add_header("Authorization", f"Bearer {self._token}")
            try:
                return _OPENER.open(request, timeout=TIMEOUT_SECONDS)  # type: ignore[no-any-return]  # urllib types the stream loosely
            except urllib.error.HTTPError as error:
                location = error.headers.get("Location")
                error.close()
                if error.code in _REDIRECT_CODES and location:
                    url = urljoin(url, location)
                    if urlsplit(url).scheme not in ("http", "https"):
                        raise HubError(
                            "Hub redirected to an unsupported address"
                        ) from None
                    continue
                if error.code in (401, 403):
                    raise HubAccessError(error.code) from None
                if error.code == 404:
                    raise ModelNotFoundError("File not found on the Hub") from None
                raise HubError(f"Hub returned HTTP {error.code}") from None
            except (OSError, ValueError):
                raise HubError("Hub request failed") from None
        raise HubError("Hub redirected too many times")

    def token_is_valid(self) -> bool:
        """Whether the Hub accepts this client's token."""
        try:
            return self._get_json("/api/whoami-v2") is not None
        except HubAccessError:
            return False

    def model_info(self, model_id: str) -> JsonObject:
        result = self._get_json(f"/api/models/{quote(model_id)}?blobs=true")
        if result is None:
            raise ModelNotFoundError("Model not found on the Hub")
        if not isinstance(result, dict):
            raise HubError("Hub returned an unexpected payload")
        return result

    def get_json_file(self, model_id: str, filename: str) -> JsonObject | None:
        result = self._get_json(f"/{quote(model_id)}/resolve/main/{filename}")
        if result is not None and not isinstance(result, dict):
            raise HubError("Hub returned an unexpected payload")
        return result

    def search_models(
        self,
        *,
        pipeline_tag: str | None,
        tags: Sequence[str],
        search: str | None,
        limit: int,
    ) -> list[JsonObject]:
        params = [("sort", "downloads"), ("direction", "-1"), ("full", "false")]
        params.append(("limit", str(limit)))
        if pipeline_tag:
            params.append(("pipeline_tag", pipeline_tag))
        params.extend(("filter", tag) for tag in tags)
        if search:
            params.append(("search", search))
        hits = self._get_json("/api/models?" + urlencode(params))
        if not isinstance(hits, list):
            raise HubError("Hub returned an unexpected payload")
        return hits

    def _get_json(self, path: str) -> JsonObject | list[JsonObject] | None:
        try:
            with self._open(self._base_url + path) as response:
                data = json.loads(response.read())
        except ModelNotFoundError:
            return None
        except (OSError, ValueError):
            raise HubError("Hub request failed") from None
        if not isinstance(data, dict | list):
            raise HubError("Hub returned an unexpected payload")
        return data
