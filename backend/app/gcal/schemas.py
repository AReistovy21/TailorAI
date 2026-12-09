"""API shapes of the Google Calendar feature."""

from app.core.schemas import ApiModel


class CalendarStatus(ApiModel):
    configured: bool
    connected: bool
    account_email: str | None = None


class SyncResult(ApiModel):
    pushed: int
    failed: int
