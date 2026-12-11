import asyncio
import hashlib
from pathlib import Path

from sqlalchemy import select

from clausewise.analysis.extraction import TEXT
from clausewise.db import get_sessionmaker
from clausewise.models import AnalysisJob, Contract, ContractFile, Organization, User
from clausewise.security import hash_password

DEMO_EMAIL = "demo@clausewise.dev"
DEMO_PASSWORD = "clausewise-demo-2026"
SAMPLES = Path(__file__).resolve().parents[2] / "samples"


async def seed() -> None:
    async with get_sessionmaker()() as session:
        if await session.scalar(select(User).where(User.email == DEMO_EMAIL)):
            return

        organization = Organization(name="Demo Legal Team")
        user = User(
            organization=organization,
            name="Demo Reviewer",
            email=DEMO_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
        )
        session.add(user)
        await session.flush()

        for sample in sorted(SAMPLES.glob("*.txt")):
            content = sample.read_bytes()
            contract = Contract(
                organization_id=organization.id,
                uploaded_by_id=user.id,
                title=sample.stem,
                filename=sample.name,
                media_type=TEXT,
                size_bytes=len(content),
                sha256=hashlib.sha256(content).hexdigest(),
            )
            session.add(contract)
            await session.flush()
            session.add_all(
                [ContractFile(contract_id=contract.id, content=content), AnalysisJob(contract_id=contract.id)]
            )

        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed())
