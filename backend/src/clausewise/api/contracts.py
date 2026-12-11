import hashlib
import uuid
from pathlib import PurePath
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from clausewise.analysis.extraction import UnsupportedDocumentError, sniff_media_type
from clausewise.analysis.taxonomy import TYPE_LABELS
from clausewise.config import get_settings
from clausewise.deps import AnswererDep, CurrentUser, EmbedderDep, SessionDep
from clausewise.models import AnalysisJob, Clause, Contract, ContractFile, ContractStatus, Finding, Severity
from clausewise.retrieval import hybrid_search
from clausewise.schemas import (
    AnswerOut,
    CitationOut,
    ClauseOut,
    ContractDetail,
    ContractSummary,
    FindingOut,
    QuestionIn,
    SearchHitOut,
)

router = APIRouter(tags=["contracts"])

SEVERITY_ORDER = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}


async def _owned_contract(session: SessionDep, user: CurrentUser, contract_id: uuid.UUID) -> Contract:
    contract = await session.scalar(
        select(Contract)
        .where(Contract.id == contract_id, Contract.organization_id == user.organization_id)
        .options(selectinload(Contract.clauses), selectinload(Contract.findings))
    )
    if contract is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contract not found.")
    return contract


async def _finding_counts(session: SessionDep, contract_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[Severity, int]]:
    rows = await session.execute(
        select(Finding.contract_id, Finding.severity, func.count())
        .where(Finding.contract_id.in_(contract_ids))
        .group_by(Finding.contract_id, Finding.severity)
    )
    counts: dict[uuid.UUID, dict[Severity, int]] = {}
    for contract_id, severity, total in rows:
        counts.setdefault(contract_id, {})[severity] = total
    return counts


@router.post("/contracts", status_code=status.HTTP_202_ACCEPTED)
async def upload_contract(
    session: SessionDep,
    user: CurrentUser,
    file: Annotated[UploadFile, File()],
    title: Annotated[str | None, Form(max_length=255)] = None,
) -> ContractSummary:
    limit = get_settings().max_upload_bytes
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"Files must be {limit // (1024 * 1024)} MB or smaller.")

    filename = PurePath(file.filename or "contract").name[:255]
    try:
        media_type = sniff_media_type(filename, content)
    except UnsupportedDocumentError as error:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, str(error)) from error

    contract = Contract(
        organization_id=user.organization_id,
        uploaded_by_id=user.id,
        title=(title or PurePath(filename).stem).strip()[:255] or "Untitled contract",
        filename=filename,
        media_type=media_type,
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
    )
    session.add(contract)
    try:
        await session.flush()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This file was already uploaded.") from error

    session.add_all([ContractFile(contract_id=contract.id, content=content), AnalysisJob(contract_id=contract.id)])
    await session.commit()
    return ContractSummary.model_validate(contract)


@router.get("/contracts")
async def list_contracts(session: SessionDep, user: CurrentUser) -> list[ContractSummary]:
    contracts = (
        await session.scalars(
            select(Contract)
            .where(Contract.organization_id == user.organization_id)
            .order_by(Contract.created_at.desc())
        )
    ).all()
    counts = await _finding_counts(session, [contract.id for contract in contracts])
    return [
        ContractSummary.model_validate(contract).model_copy(update={"finding_counts": counts.get(contract.id, {})})
        for contract in contracts
    ]


@router.get("/contracts/{contract_id}")
async def get_contract(contract_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> ContractDetail:
    contract = await _owned_contract(session, user, contract_id)
    findings = sorted(contract.findings, key=lambda finding: SEVERITY_ORDER[finding.severity])
    counts: dict[Severity, int] = {}
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1

    return ContractDetail(
        **ContractSummary.model_validate(contract).model_dump(exclude={"finding_counts"}),
        finding_counts=counts,
        clauses=[
            ClauseOut(
                id=clause.id,
                position=clause.position,
                heading=clause.heading,
                text=clause.text,
                clause_type=clause.clause_type,
                clause_label=TYPE_LABELS.get(clause.clause_type, "Other"),
            )
            for clause in contract.clauses
        ],
        findings=[FindingOut.model_validate(finding) for finding in findings],
    )


@router.delete("/contracts/{contract_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contract(contract_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> None:
    contract = await _owned_contract(session, user, contract_id)
    await session.delete(contract)
    await session.commit()


@router.post("/contracts/{contract_id}/questions")
async def ask_contract(
    contract_id: uuid.UUID,
    payload: QuestionIn,
    session: SessionDep,
    user: CurrentUser,
    embedder: EmbedderDep,
    answerer: AnswererDep,
) -> AnswerOut:
    contract = await _owned_contract(session, user, contract_id)
    if contract.status != ContractStatus.READY:
        raise HTTPException(status.HTTP_409_CONFLICT, "The contract is still being analyzed.")

    hits = await hybrid_search(
        session,
        organization_id=user.organization_id,
        query=payload.question,
        embedder=embedder,
        contract_id=contract.id,
        limit=5,
    )
    answer = await answerer.answer(payload.question, hits)
    by_id: dict[uuid.UUID, Clause] = {hit.clause.id: hit.clause for hit in hits}
    return AnswerOut(
        answer=answer.text,
        grounded=answer.grounded,
        citations=[
            CitationOut(clause_id=clause_id, contract_id=contract.id, heading=by_id[clause_id].heading)
            for clause_id in answer.citations
            if clause_id in by_id
        ],
    )


@router.get("/search")
async def search(
    session: SessionDep,
    user: CurrentUser,
    embedder: EmbedderDep,
    q: Annotated[str, Query(min_length=2, max_length=200)],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[SearchHitOut]:
    hits = await hybrid_search(session, organization_id=user.organization_id, query=q, embedder=embedder, limit=limit)
    return [
        SearchHitOut(
            clause_id=hit.clause.id,
            contract_id=hit.clause.contract_id,
            contract_title=hit.contract_title,
            heading=hit.clause.heading,
            clause_label=TYPE_LABELS.get(hit.clause.clause_type, "Other"),
            snippet=hit.clause.text[:280] + ("…" if len(hit.clause.text) > 280 else ""),
            score=round(hit.score, 5),
        )
        for hit in hits
    ]
