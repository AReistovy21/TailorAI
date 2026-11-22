"""Google and GitHub adapters, with the HTTP layer faked."""

from urllib.parse import parse_qs, urlsplit

import pytest

from app.core.auth.oauth_providers import (
    GithubProvider,
    GoogleProvider,
    JsonValue,
    OAuthError,
    build_oauth_providers,
)
from app.core.settings import Settings


class FakeHttp:
    """Answers by URL and records what was sent."""

    def __init__(self, answers: dict[str, JsonValue]) -> None:
        self.answers = answers
        self.posts: list[tuple[str, dict[str, str], dict[str, str]]] = []
        self.gets: list[tuple[str, dict[str, str]]] = []

    def post_form(
        self, url: str, data: dict[str, str], headers: dict[str, str]
    ) -> JsonValue:
        self.posts.append((url, data, headers))
        return self.answers[url]

    def get_json(self, url: str, headers: dict[str, str]) -> JsonValue:
        self.gets.append((url, headers))
        return self.answers[url]


REDIRECT = "http://localhost:5173/api/auth/oauth/google/callback"


def test_google_authorization_url_has_client_scope_state_and_pkce() -> None:
    provider = GoogleProvider("cid", "secret", FakeHttp({}))

    url = provider.authorization_url(REDIRECT, "st", "chal")

    parts = urlsplit(url)
    query = parse_qs(parts.query)
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == (
        "https://accounts.google.com/o/oauth2/v2/auth"
    )
    assert query["client_id"] == ["cid"]
    assert query["redirect_uri"] == [REDIRECT]
    assert query["response_type"] == ["code"]
    assert query["scope"] == ["openid email"]
    assert query["state"] == ["st"]
    assert query["code_challenge"] == ["chal"]
    assert query["code_challenge_method"] == ["S256"]


def test_google_fetch_profile_exchanges_the_code_then_reads_userinfo() -> None:
    http = FakeHttp(
        {
            "https://oauth2.googleapis.com/token": {"access_token": "tok"},
            "https://openidconnect.googleapis.com/v1/userinfo": {
                "sub": "123",
                "email": "A@Gmail.com",
                "email_verified": True,
            },
        }
    )
    provider = GoogleProvider("cid", "secret", http)

    profile = provider.fetch_profile("the-code", REDIRECT, "verifier")

    assert (profile.subject, profile.email, profile.email_verified) == (
        "123",
        "a@gmail.com",
        True,
    )
    _, data, _ = http.posts[0]
    assert data == {
        "grant_type": "authorization_code",
        "code": "the-code",
        "redirect_uri": REDIRECT,
        "client_id": "cid",
        "client_secret": "secret",
        "code_verifier": "verifier",
    }
    assert http.gets[0][1] == {"Authorization": "Bearer tok"}


def test_google_fetch_profile_given_no_access_token_raises() -> None:
    http = FakeHttp({"https://oauth2.googleapis.com/token": {"error": "invalid_grant"}})

    with pytest.raises(OAuthError):
        GoogleProvider("cid", "secret", http).fetch_profile("c", REDIRECT, "v")


def test_google_fetch_profile_given_unverified_email_flags_it() -> None:
    http = FakeHttp(
        {
            "https://oauth2.googleapis.com/token": {"access_token": "tok"},
            "https://openidconnect.googleapis.com/v1/userinfo": {
                "sub": "1",
                "email": "x@y.io",
                "email_verified": False,
            },
        }
    )

    profile = GoogleProvider("cid", "secret", http).fetch_profile("c", REDIRECT, "v")

    assert profile.email_verified is False


def test_github_authorization_url_asks_for_user_emails() -> None:
    url = GithubProvider("gid", "gsecret", FakeHttp({})).authorization_url(
        REDIRECT, "st", "chal"
    )

    parts = urlsplit(url)
    query = parse_qs(parts.query)
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == (
        "https://github.com/login/oauth/authorize"
    )
    assert query["scope"] == ["read:user user:email"]
    assert query["state"] == ["st"]
    assert query["code_challenge_method"] == ["S256"]


def _github_http(emails: list[object]) -> FakeHttp:
    return FakeHttp(
        {
            "https://github.com/login/oauth/access_token": {"access_token": "gh-tok"},
            "https://api.github.com/user": {"id": 42, "email": "public@x.io"},
            "https://api.github.com/user/emails": emails,
        }
    )


def test_github_fetch_profile_uses_the_primary_verified_email() -> None:
    http = _github_http(
        [
            {"email": "other@x.io", "primary": False, "verified": True},
            {"email": "Main@X.io", "primary": True, "verified": True},
        ]
    )

    profile = GithubProvider("gid", "gsecret", http).fetch_profile("c", REDIRECT, "v")

    assert (profile.subject, profile.email, profile.email_verified) == (
        "42",
        "main@x.io",
        True,
    )
    assert http.posts[0][2] == {"Accept": "application/json"}
    assert http.gets[0][1]["Authorization"] == "Bearer gh-tok"


def test_github_fetch_profile_given_no_verified_email_flags_it() -> None:
    http = _github_http([{"email": "main@x.io", "primary": True, "verified": False}])

    profile = GithubProvider("gid", "gsecret", http).fetch_profile("c", REDIRECT, "v")

    assert profile.email_verified is False


def test_github_fetch_profile_given_no_email_at_all_raises() -> None:
    with pytest.raises(OAuthError):
        GithubProvider("gid", "gsecret", _github_http([])).fetch_profile(
            "c", REDIRECT, "v"
        )


def _settings(
    *,
    github_client_id: str | None = None,
    github_client_secret: str | None = None,
    google_client_secret: str | None = None,
) -> Settings:
    return Settings(
        core_database_url="postgresql+asyncpg://x",
        redis_url="redis://x",
        allowed_origin="http://localhost:5173",
        github_client_id=github_client_id,
        github_client_secret=github_client_secret,
        google_client_secret=google_client_secret,
    )


def test_build_oauth_providers_given_no_keys_returns_none() -> None:
    assert build_oauth_providers(_settings()) == {}


def test_build_oauth_providers_given_only_github_keys_returns_github() -> None:
    providers = build_oauth_providers(
        _settings(github_client_id="a", github_client_secret="b")
    )

    assert list(providers) == ["github"]


def test_settings_repr_hides_the_oauth_secrets() -> None:
    settings = _settings(
        google_client_secret="google-hidden-value",
        github_client_secret="gh-hidden-value",
    )

    assert "google-hidden-value" not in repr(settings)
    assert "gh-hidden-value" not in repr(settings)
