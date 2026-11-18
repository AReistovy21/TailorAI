"""Adapter over the Hugging Face Hub HTTP API (the only code that holds HF_TOKEN)."""

import json
import urllib.error
import urllib.request
from collections.abc import Sequence
from typing import Protocol
from urllib.parse import quote, urlencode

from app.lab.hf_connector.errors import HubAccessError, HubError, ModelNotFoundError

HUB_URL = "https://huggingface.co"
TIMEOUT_SECONDS = 30.0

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


class UrllibHubClient:
    def __init__(self, token: str | None) -> None:
        self._token = token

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
        request = urllib.request.Request(HUB_URL + path)
        if self._token:
            request.add_header("Authorization", f"Bearer {self._token}")
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                data = json.loads(response.read())
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                raise HubAccessError(error.code) from None
            if error.code == 404:
                return None
            raise HubError(f"Hub returned HTTP {error.code}") from None
        except (OSError, ValueError):
            raise HubError("Hub request failed") from None
        if not isinstance(data, dict | list):
            raise HubError("Hub returned an unexpected payload")
        return data
