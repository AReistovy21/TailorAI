"""Amazon Bedrock is on when the server names its region (instance role, no keys)."""

import os


def region() -> str | None:
    return os.environ.get("BEDROCK_REGION") or None


def is_available() -> bool:
    return region() is not None
