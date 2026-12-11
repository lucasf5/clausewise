import asyncio
import logging
import signal
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from clausewise.analysis.embeddings import Embedder, HashingEmbedder
from clausewise.analysis.extraction import UnsupportedDocumentError
from clausewise.config import get_settings
from clausewise.db import get_sessionmaker
from clausewise.models import AnalysisJob, Contract, ContractStatus, JobStatus
from clausewise.pipeline import analyze_contract, mark_failed

logger = logging.getLogger("clausewise.worker")

STALE_AFTER = timedelta(minutes=10)


async def claim_job(session: AsyncSession) -> AnalysisJob | None:
    now = datetime.now(UTC)
    candidate = (
        select(AnalysisJob.id)
        .where(
            or_(
                (AnalysisJob.status == JobStatus.QUEUED) & (AnalysisJob.run_after <= now),
                (AnalysisJob.status == JobStatus.RUNNING) & (AnalysisJob.locked_at < now - STALE_AFTER),
            )
        )
        .order_by(AnalysisJob.id)
        .limit(1)
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    job = await session.scalar(
        update(AnalysisJob)
        .where(AnalysisJob.id == candidate)
        .values(status=JobStatus.RUNNING, locked_at=now, attempts=AnalysisJob.attempts + 1)
        .returning(AnalysisJob)
    )
    if job is not None:
        await session.execute(
            update(Contract).where(Contract.id == job.contract_id).values(status=ContractStatus.PROCESSING)
        )
    await session.commit()
    return job


async def run_job(sessionmaker: async_sessionmaker[AsyncSession], job: AnalysisJob, embedder: Embedder) -> None:
    max_attempts = get_settings().worker_max_attempts

    async with sessionmaker() as session:
        try:
            await analyze_contract(session, job.contract_id, embedder)
            await session.execute(update(AnalysisJob).where(AnalysisJob.id == job.id).values(status=JobStatus.DONE))
            await session.commit()
            logger.info("analyzed contract %s", job.contract_id)
            return
        except UnsupportedDocumentError as error:
            await session.rollback()
            reason, retry = str(error), False
        except Exception:
            await session.rollback()
            logger.exception("analysis failed for contract %s", job.contract_id)
            reason, retry = "Analysis failed unexpectedly.", job.attempts < max_attempts

        if retry:
            await session.execute(
                update(AnalysisJob)
                .where(AnalysisJob.id == job.id)
                .values(
                    status=JobStatus.QUEUED,
                    last_error=reason,
                    run_after=datetime.now(UTC) + timedelta(seconds=15 * 2**job.attempts),
                )
            )
            await session.execute(
                update(Contract).where(Contract.id == job.contract_id).values(status=ContractStatus.QUEUED)
            )
        else:
            await session.execute(
                update(AnalysisJob).where(AnalysisJob.id == job.id).values(status=JobStatus.FAILED, last_error=reason)
            )
            await mark_failed(session, job.contract_id, reason)
        await session.commit()


async def drain(sessionmaker: async_sessionmaker[AsyncSession], embedder: Embedder) -> int:
    processed = 0
    while True:
        async with sessionmaker() as session:
            job = await claim_job(session)
        if job is None:
            return processed
        await run_job(sessionmaker, job, embedder)
        processed += 1


async def run_forever(stop: asyncio.Event) -> None:
    sessionmaker = get_sessionmaker()
    embedder = HashingEmbedder()
    poll = get_settings().worker_poll_seconds
    logger.info("worker started")

    while not stop.is_set():
        try:
            await drain(sessionmaker, embedder)
        except Exception:
            logger.exception("worker loop failed, retrying")
        try:
            await asyncio.wait_for(stop.wait(), timeout=poll)
        except TimeoutError:
            continue
    logger.info("worker stopped")


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signum, stop.set)
    await run_forever(stop)


if __name__ == "__main__":
    asyncio.run(main())
