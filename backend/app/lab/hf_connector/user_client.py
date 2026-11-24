"""The Hub client for one user: their own token first, then the server's."""

import uuid

from flask import current_app

from app.core.hf_token import service as token_service
from app.db.core import get_core_session
from app.lab.hf_connector.client import UrllibHubClient


async def hub_client_for(user_id: uuid.UUID) -> UrllibHubClient:
    """Typed as the real client; a test fake in `lab_hub_client` is returned as is."""
    async with get_core_session() as session:
        token = await token_service.get_token(
            session, current_app.extensions["hf_token_cipher"], user_id
        )
    if token is None:
        client: UrllibHubClient = current_app.extensions["lab_hub_client"]
        return client
    return UrllibHubClient(token)
