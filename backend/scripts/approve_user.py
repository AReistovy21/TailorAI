"""Owner tool: list the accounts waiting for approval, or approve one.

Run from `backend/` with the app environment: `python -m scripts.approve_user`
lists them, `python -m scripts.approve_user someone@example.com` approves one.
"""

import asyncio
import sys

from app.core.auth.service import approve_user, list_pending
from app.core.errors import NotFoundError
from app.core.settings import Settings
from app.db.core import build_core_sessionmaker


async def main(argv: list[str]) -> None:
    maker = build_core_sessionmaker(Settings.from_env().core_database_url)
    async with maker() as session:
        if argv:
            try:
                admins = Settings.from_env().admin_emails
                user = await approve_user(session, argv[0], admins)
            except NotFoundError as error:
                sys.exit(str(error))
            print(f"approved {user.email}")
            if user.email.lower() in admins:
                print("owner account: set the password with Forgot password")
            return
        for user in await list_pending(session):
            print(user.email, user.created_at.isoformat())


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
