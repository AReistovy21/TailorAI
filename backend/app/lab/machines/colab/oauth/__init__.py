"""Google Colab OAuth (one-time consent) and access-token provider (P11.8k)."""

from app.lab.machines.colab.oauth.router import blueprint, register_colab_oauth
from app.lab.machines.colab.oauth.service import (
    COLAB_OAUTH_SCOPE,
    COLAB_PROVIDER_ID,
    ColabOAuthConfig,
    GoogleOAuthClient,
    UrllibGoogleOAuthClient,
)
from app.lab.machines.colab.oauth.token_provider import ColabTokenProvider

__all__ = [
    "COLAB_OAUTH_SCOPE",
    "COLAB_PROVIDER_ID",
    "ColabOAuthConfig",
    "ColabTokenProvider",
    "GoogleOAuthClient",
    "UrllibGoogleOAuthClient",
    "blueprint",
    "register_colab_oauth",
]
