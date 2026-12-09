"""Wipe the public schema of the core database (used by deploy-hub.sh with RESET_CORE=1)."""
import asyncio
import os

import asyncpg


async def main() -> None:
    url = os.environ["CORE_DATABASE_URL"].replace("+asyncpg", "")
    conn = await asyncpg.connect(url)
    await conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    await conn.close()


asyncio.run(main())
