"""Google and GitHub sign-in behind one small adapter (OAuth 2.0 code flow + PKCE)."""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlencode

from app.core.settings import Settings

TIMEOUT_SECONDS = 10.0

type JsonValue = dict[str, object] | list[object]


class OAuthError(Exception):
    """The provider refused, or sent something we cannot use."""


@dataclass(frozen=True)
class OAuthProfile:
    """Who the provider says the user is; `email_verified` is the provider's claim."""

    subject: str
    email: str
    email_verified: bool


class OAuthProvider(Protocol):
    def authorization_url(
        self, redirect_uri: str, state: str, code_challenge: str
    ) -> str:
        """Where to send the browser to ask the user for consent."""
        ...

    def fetch_profile(
        self, code: str, redirect_uri: str, code_verifier: str
    ) -> OAuthProfile:
        """Trade the code for a token and read the user's profile."""
        ...


class HttpClient(Protocol):
    def post_form(
        self, url: str, data: dict[str, str], headers: dict[str, str]
    ) -> JsonValue: ...

    def get_json(self, url: str, headers: dict[str, str]) -> JsonValue: ...


class UrllibHttpClient:
    """The real HTTP layer: fixed provider URLs, a timeout, JSON in and out."""

    def post_form(
        self, url: str, data: dict[str, str], headers: dict[str, str]
    ) -> JsonValue:
        request = urllib.request.Request(  # noqa: S310 - URLs are constants above
            url, data=urlencode(data).encode(), headers=headers, method="POST"
        )
        return _read_json(request)

    def get_json(self, url: str, headers: dict[str, str]) -> JsonValue:
        return _read_json(urllib.request.Request(url, headers=headers))  # noqa: S310


def _read_json(request: urllib.request.Request) -> JsonValue:
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            body = json.load(response)
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as error:
        raise OAuthError(f"provider request failed: {type(error).__name__}") from error
    if not isinstance(body, dict | list):
        raise OAuthError("provider sent an unexpected answer")
    return body


def _object(value: JsonValue) -> dict[str, object]:
    if not isinstance(value, dict):
        raise OAuthError("provider sent an unexpected answer")
    return value


def _access_token(answer: JsonValue) -> str:
    token = _object(answer).get("access_token")
    if not isinstance(token, str) or not token:
        raise OAuthError("provider sent no access token")
    return token


def _authorize_url(base: str, params: dict[str, str]) -> str:
    return f"{base}?{urlencode(params)}"


class GoogleProvider:
    AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

    def __init__(self, client_id: str, client_secret: str, http: HttpClient) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = http

    def authorization_url(
        self, redirect_uri: str, state: str, code_challenge: str
    ) -> str:
        return _authorize_url(
            self.AUTHORIZE_URL,
            {
                "client_id": self._client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid email",
                "state": state,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            },
        )

    def fetch_profile(
        self, code: str, redirect_uri: str, code_verifier: str
    ) -> OAuthProfile:
        answer = self._http.post_form(
            self.TOKEN_URL,
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "code_verifier": code_verifier,
            },
            {},
        )
        token = _access_token(answer)
        info = _object(
            self._http.get_json(self.USERINFO_URL, {"Authorization": f"Bearer {token}"})
        )
        subject, email = info.get("sub"), info.get("email")
        if not isinstance(subject, str) or not isinstance(email, str):
            raise OAuthError("Google sent no account id or email")
        return OAuthProfile(subject, email.lower(), info.get("email_verified") is True)


class GithubProvider:
    AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
    TOKEN_URL = "https://github.com/login/oauth/access_token"
    USER_URL = "https://api.github.com/user"
    EMAILS_URL = "https://api.github.com/user/emails"

    def __init__(self, client_id: str, client_secret: str, http: HttpClient) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = http

    def authorization_url(
        self, redirect_uri: str, state: str, code_challenge: str
    ) -> str:
        return _authorize_url(
            self.AUTHORIZE_URL,
            {
                "client_id": self._client_id,
                "redirect_uri": redirect_uri,
                "scope": "read:user user:email",
                "state": state,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            },
        )

    def fetch_profile(
        self, code: str, redirect_uri: str, code_verifier: str
    ) -> OAuthProfile:
        answer = self._http.post_form(
            self.TOKEN_URL,
            {
                "code": code,
                "redirect_uri": redirect_uri,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "code_verifier": code_verifier,
            },
            {"Accept": "application/json"},
        )
        headers = {
            "Authorization": f"Bearer {_access_token(answer)}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "TailorAI",
        }
        subject = _object(self._http.get_json(self.USER_URL, headers)).get("id")
        if not isinstance(subject, int):
            raise OAuthError("GitHub sent no account id")
        emails = self._http.get_json(self.EMAILS_URL, headers)
        email, is_verified = _best_email(emails)
        return OAuthProfile(str(subject), email, is_verified)


def _best_email(emails: JsonValue) -> tuple[str, bool]:
    """The primary verified address, else any verified one, else the primary."""
    entries = [
        e for e in emails if isinstance(e, dict) and isinstance(e.get("email"), str)
    ]
    verified = [e for e in entries if e.get("verified") is True]
    primary = [e for e in entries if e.get("primary") is True]
    for pool in (
        [e for e in verified if e in primary],
        verified,
        primary,
        entries,
    ):
        if pool:
            chosen = pool[0]
            return str(chosen["email"]).lower(), chosen.get("verified") is True
    raise OAuthError("GitHub sent no email address")


def build_oauth_providers(
    settings: Settings, http: HttpClient | None = None
) -> dict[str, OAuthProvider]:
    """The providers whose client id and secret are both configured."""
    client = http or UrllibHttpClient()
    providers: dict[str, OAuthProvider] = {}
    if settings.google_client_id and settings.google_client_secret:
        providers["google"] = GoogleProvider(
            settings.google_client_id, settings.google_client_secret, client
        )
    if settings.github_client_id and settings.github_client_secret:
        providers["github"] = GithubProvider(
            settings.github_client_id, settings.github_client_secret, client
        )
    return providers
