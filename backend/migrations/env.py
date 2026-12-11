import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from clausewise import models
from clausewise.db import get_engine

target_metadata = models.Base.metadata


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    async with get_engine().connect() as connection:
        await connection.run_sync(run_migrations)
    await get_engine().dispose()


asyncio.run(run_async_migrations())
