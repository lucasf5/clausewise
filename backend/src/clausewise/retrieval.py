import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from clausewise.analysis.embeddings import Embedder
from clausewise.analysis.text import fold
from clausewise.models import Clause, Contract, ContractStatus

RRF_K = 60
CANDIDATES = 40


@dataclass(frozen=True, slots=True)
class SearchHit:
    clause: Clause
    contract_title: str
    score: float


async def hybrid_search(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    query: str,
    embedder: Embedder,
    limit: int = 8,
    contract_id: uuid.UUID | None = None,
) -> list[SearchHit]:
    scope = [
        Clause.organization_id == organization_id,
        Contract.organization_id == organization_id,
        Contract.status == ContractStatus.READY,
    ]
    if contract_id is not None:
        scope.append(Clause.contract_id == contract_id)

    vector_ranked = (
        await session.scalars(
            select(Clause.id)
            .join(Contract, Contract.id == Clause.contract_id)
            .where(*scope)
            .order_by(Clause.embedding.cosine_distance(embedder.embed(query)))
            .limit(CANDIDATES)
        )
    ).all()

    ts_query = func.plainto_tsquery("simple", fold(query))
    keyword_ranked = (
        await session.scalars(
            select(Clause.id)
            .join(Contract, Contract.id == Clause.contract_id)
            .where(*scope, Clause.search_vector.op("@@")(ts_query))
            .order_by(func.ts_rank_cd(Clause.search_vector, ts_query).desc())
            .limit(CANDIDATES)
        )
    ).all()

    scores: dict[uuid.UUID, float] = {}
    for ranking in (vector_ranked, keyword_ranked):
        for rank, clause_id in enumerate(ranking, start=1):
            scores[clause_id] = scores.get(clause_id, 0.0) + 1.0 / (RRF_K + rank)

    top = sorted(scores, key=lambda clause_id: scores[clause_id], reverse=True)[:limit]
    if not top:
        return []

    rows = (
        await session.execute(
            select(Clause, Contract.title).join(Contract, Contract.id == Clause.contract_id).where(Clause.id.in_(top))
        )
    ).all()
    by_id = {clause.id: (clause, title) for clause, title in rows}

    return [
        SearchHit(clause=by_id[clause_id][0], contract_title=by_id[clause_id][1], score=scores[clause_id])
        for clause_id in top
    ]
