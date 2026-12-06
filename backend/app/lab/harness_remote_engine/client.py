"""Adapter: `GET <base>/models` of an OpenAI-compatible engine, no redirects.

Neither the key nor the response body ever goes into an error or a log.
"""

import json
import urllib.error
import urllib.request

TIMEOUT_S = 10.0
MAX_BYTES = 1024 * 1024


class RemoteEngineUnreachableError(Exception):
    pass


class RemoteEngineKeyRejectedError(Exception):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an error: the key goes only to the address the server built."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def list_models(base_url: str, api_key: str | None) -> list[str]:
    """Ids of the models the engine serves."""
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    request = urllib.request.Request(  # noqa: S310  # base URL built by the service
        base_url.rstrip("/") + "/models", headers=headers
    )
    try:
        with _OPENER.open(request, timeout=TIMEOUT_S) as response:
            raw: bytes = response.read(MAX_BYTES)
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise RemoteEngineKeyRejectedError() from None
        raise RemoteEngineUnreachableError() from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise RemoteEngineUnreachableError() from None
    try:
        data = json.loads(raw)["data"]
        ids = [item["id"] for item in data]
    except (ValueError, KeyError, TypeError):
        raise RemoteEngineUnreachableError() from None
    if not all(isinstance(i, str) for i in ids):
        raise RemoteEngineUnreachableError()
    return ids
