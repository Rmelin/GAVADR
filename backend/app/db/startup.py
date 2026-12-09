import asyncio
import logging

from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

logger = logging.getLogger(__name__)


async def connect_for_migrations(engine: AsyncEngine) -> AsyncConnection:
    """Give Docker DNS and PostgreSQL time to become available at startup.

    Retry connection establishment only; never retry a partially run migration.
    """
    for attempt in range(1, 31):
        try:
            return await engine.connect()
        except (OSError, OperationalError):
            if attempt == 30:
                raise
            logger.warning("Database unavailable at startup (attempt %s/30); retrying in 2s", attempt)
            await asyncio.sleep(2)
    raise AssertionError("Unreachable")
