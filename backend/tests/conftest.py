import os
from collections.abc import AsyncIterator
from pathlib import Path

os.environ["CLAUSEWISE_DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://clausewise:clausewise@localhost:5433/clausewise_test"
)
os.environ.setdefault("CLAUSEWISE_JWT_SECRET", "test-secret-with-enough-entropy-for-hs256")

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from clausewise.analysis.embeddings import HashingEmbedder
from clausewise.db import get_engine, get_sessionmaker
from clausewise.main import app
from clausewise.worker import drain

BACKEND = Path(__file__).resolve().parents[1]
SAMPLES = BACKEND / "samples"


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")


@pytest.fixture(autouse=True)
async def clean_tables() -> AsyncIterator[None]:
    yield
    async with get_engine().begin() as connection:
        await connection.execute(
            text("TRUNCATE organizations, users, contracts, analysis_jobs RESTART IDENTITY CASCADE")
        )


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http


async def register(
    client: AsyncClient, email: str = "ana@example.com", organization: str = "Acme Legal"
) -> dict[str, str]:
    response = await client.post(
        "/auth/register",
        json={"organization": organization, "name": "Ana Souza", "email": email, "password": "correct-horse-42"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def upload(client: AsyncClient, headers: dict[str, str], sample: str) -> str:
    content = (SAMPLES / sample).read_bytes()
    response = await client.post("/contracts", headers=headers, files={"file": (sample, content, "text/plain")})
    assert response.status_code == 202, response.text
    return str(response.json()["id"])


async def process_queue() -> int:
    return await drain(get_sessionmaker(), HashingEmbedder())


@pytest.fixture
async def auth(client: AsyncClient) -> dict[str, str]:
    return await register(client)
