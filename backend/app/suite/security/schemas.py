"""API shapes for 2FA TOTP, GitHub OAuth, and Enterprise SSO."""

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel


class SecurityPolicyRead(ApiModel):
    air_gapped: bool
    require_admin_2fa: bool
    github_oauth_enabled: bool
    sso_enabled: bool


class TotpStatusRead(ApiModel):
    enabled: bool
    required: bool
    air_gapped: bool


class TotpSetupRead(ApiModel):
    secret: str
    otpauth_uri: str


class TotpCodeRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class GitHubOAuthRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=512)


class SsoLoginRequest(ApiModel):
    model_config = ConfigDict(extra="forbid")

    assertion_token: str = Field(min_length=1, max_length=4096)
