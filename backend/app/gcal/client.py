"""Google Calendar events: config, scope and the request body. Pure, no network."""

import re
from datetime import date, datetime, timedelta

from app.core.settings import Settings
from app.drive.client import DriveConfig, Json, build_drive_config

CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events"
SCOPE = f"{CALENDAR_SCOPE} openid email"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
TIME_ZONE = "Europe/Rome"
EVENT_ID = re.compile(r"^[A-Za-z0-9_-]{1,200}$")


def build_calendar_config(settings: Settings) -> DriveConfig | None:
    """Its own Google client (else the Drive one) and redirect; None when unset."""
    base = build_drive_config(settings)
    cid, secret = (
        settings.google_calendar_client_id,
        settings.google_calendar_client_secret,
    )
    if cid and secret:
        base = DriveConfig(cid, secret, "")
    if base is None:
        return None
    redirect = (
        settings.google_calendar_redirect_uri
        or f"{settings.allowed_origin}/api/lab/calendar/callback"
    )
    return DriveConfig(base.client_id, base.client_secret, redirect)


def event_url(event_id: str | None = None) -> str:
    if event_id is None:
        return EVENTS_URL
    if not EVENT_ID.fullmatch(event_id):
        raise ValueError("bad calendar event id")
    return f"{EVENTS_URL}/{event_id}"


def event_body(title: str, day: date, time: str | None, note: str | None) -> Json:
    """Only title, note and the date: never an area name or a file path."""
    if time is None:
        # The all-day end is exclusive; the null clears a former timed start on PATCH.
        start: Json = {"date": day.isoformat(), "dateTime": None}
        end: Json = {"date": (day + timedelta(days=1)).isoformat(), "dateTime": None}
    else:
        begin = datetime.fromisoformat(f"{day.isoformat()}T{time}:00")
        start = {
            "dateTime": begin.isoformat(),
            "timeZone": TIME_ZONE,
            "date": None,
        }
        end = {
            "dateTime": (begin + timedelta(hours=1)).isoformat(),
            "timeZone": TIME_ZONE,
            "date": None,
        }
    return {"summary": title, "description": note or "", "start": start, "end": end}
