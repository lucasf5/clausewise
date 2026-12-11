import uuid
from datetime import UTC, datetime
from pathlib import PurePath

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from clausewise.analysis.embeddings import Embedder
from clausewise.analysis.extraction import extract_text
from clausewise.analysis.playbook import ClauseView, review, risk_score
from clausewise.analysis.segmentation import segment
from clausewise.analysis.taxonomy import classify
from clausewise.analysis.text import detect_language, fold
from clausewise.models import Clause, Contract, ContractFile, ContractStatus, Finding


async def analyze_contract(session: AsyncSession, contract_id: uuid.UUID, embedder: Embedder) -> None:
    contract = await session.get_one(Contract, contract_id, with_for_update=True)
    file = await session.get_one(ContractFile, contract_id)

    text = extract_text(contract.media_type, file.content)
    segments = segment(text)

    await session.execute(delete(Finding).where(Finding.contract_id == contract.id))
    await session.execute(delete(Clause).where(Clause.contract_id == contract.id))

    clauses = [
        Clause(
            contract_id=contract.id,
            organization_id=contract.organization_id,
            position=position,
            heading=part.heading,
            text=part.text,
            clause_type=classify(part.heading, part.text),
            search_text=fold(f"{part.heading}\n{part.text}"),
            embedding=embedder.embed(f"{part.heading}\n{part.text}"),
        )
        for position, part in enumerate(segments)
    ]
    session.add_all(clauses)
    await session.flush()

    drafts = review(
        [ClauseView(index, clause.heading, clause.text, clause.clause_type) for index, clause in enumerate(clauses)]
    )
    session.add_all(
        Finding(
            contract_id=contract.id,
            clause_id=clauses[draft.clause_index].id if draft.clause_index is not None else None,
            rule=draft.rule,
            severity=draft.severity,
            title=draft.title,
            explanation=draft.explanation,
            recommendation=draft.recommendation,
            evidence=draft.evidence,
        )
        for draft in drafts
    )

    if contract.title == PurePath(contract.filename).stem and segments and _is_document_title(segments[0].heading):
        contract.title = segments[0].heading.capitalize()[:255]
    contract.language = detect_language(text)
    contract.risk_score = risk_score(drafts)
    contract.status = ContractStatus.READY
    contract.error = None
    contract.analyzed_at = datetime.now(UTC)
    await session.delete(file)


def _is_document_title(heading: str) -> bool:
    return heading.isupper() and 8 <= len(heading) <= 120


async def mark_failed(session: AsyncSession, contract_id: uuid.UUID, reason: str) -> None:
    contract = await session.scalar(select(Contract).where(Contract.id == contract_id))
    if contract is not None:
        contract.status = ContractStatus.FAILED
        contract.error = reason
    await session.execute(delete(ContractFile).where(ContractFile.contract_id == contract_id))
