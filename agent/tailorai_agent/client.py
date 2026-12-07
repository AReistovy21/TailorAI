"""The four calls of the agent channel (`contracts/P11.2.openapi.json`)."""

from dataclasses import dataclass

import httpx

from tailorai_agent import VERSION
from tailorai_agent.config import Config

# Above the server's 25 s long poll.
TIMEOUT = httpx.Timeout(40.0, connect=10.0)


class TokenRefused(Exception):
    """The server answered 401: the token is wrong or was rotated."""


@dataclass(frozen=True)
class Job:
    id: str
    type: str
    params: dict[str, object]
    timeout_seconds: int


class AgentClient:
    """Outbound HTTPS calls; the token travels only in the Authorization header."""

    def __init__(
        self, config: Config, transport: httpx.BaseTransport | None = None
    ) -> None:
        self._http = httpx.Client(
            base_url=config.url,
            headers={
                "Authorization": f"Bearer {config.token}",
                "User-Agent": f"tailorai-agent/{VERSION}",
            },
            timeout=TIMEOUT,
            transport=transport,
            follow_redirects=False,  # a redirect must never carry the token away
        )

    def close(self) -> None:
        self._http.close()

    def _post(self, path: str, body: object = None) -> httpx.Response:
        response = self._http.post(path, json=body)
        if response.status_code == 401:
            raise TokenRefused
        return response

    def _json(self, path: str, body: object = None) -> dict[str, object]:
        response = self._post(path, body)
        response.raise_for_status()
        try:
            data = response.json()
        except ValueError:  # e.g. an HTML page from a proxy
            raise httpx.DecodingError("the server answered no JSON") from None
        if not isinstance(data, dict):
            raise httpx.DecodingError("the server answered an unexpected shape")
        return data

    def hello(self, hardware: dict[str, object], allowed: list[str]) -> set[str]:
        """Announce this machine; returns the job types the server allows."""
        data = self._json(
            "/api/agent/hello",
            {"agentVersion": VERSION, "hardware": hardware, "allowedJobTypes": allowed},
        )
        types = data.get("allowedJobTypes")
        if not isinstance(types, list):
            return set()
        return {t for t in types if isinstance(t, str)}

    def poll(self) -> Job | None:
        """The next job (waits up to about 25 s on the server), or None."""
        job = self._json("/api/agent/poll").get("job")
        if not isinstance(job, dict):
            return None
        params = job.get("params")
        timeout = job.get("timeoutSeconds")
        return Job(
            str(job.get("id")),
            str(job.get("type")),
            params if isinstance(params, dict) else {},
            timeout if isinstance(timeout, int) and timeout >= 1 else 1,
        )

    def log(self, job_id: str, lines: list[str]) -> bool:
        """Send log lines; True when the user asked to cancel the job."""
        data = self._json(f"/api/agent/jobs/{job_id}/log", {"lines": lines})
        return data.get("cancelRequested") is True

    def result(
        self,
        job_id: str,
        status: str,
        error: dict[str, str] | None = None,
        output: dict[str, object] | None = None,
    ) -> None:
        """Close the job; a job the server already closed (409) is left as is."""
        body: dict[str, object] = {"status": status}
        if error is not None:
            body["error"] = error
        if output is not None:
            body["output"] = output
        response = self._post(f"/api/agent/jobs/{job_id}/result", body)
        if response.status_code != 409:
            response.raise_for_status()
