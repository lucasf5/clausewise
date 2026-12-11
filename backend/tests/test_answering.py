import json
import uuid

import httpx

from clausewise.answering import NOT_FOUND, ExtractiveAnswerer, OpenAIAnswerer
from clausewise.models import Clause
from clausewise.retrieval import SearchHit


def hit(heading: str, text: str) -> SearchHit:
    clause = Clause(id=uuid.uuid4(), heading=heading, text=text)
    return SearchHit(clause=clause, contract_title="MSA", score=1.0)


HITS = [
    hit(
        "8. Limitation of Liability",
        "Each party's total liability is limited to the fees paid in the twelve months before the claim.",
    ),
    hit("9. Governing Law", "This Agreement is governed by the laws of the State of New York."),
]


async def test_extractive_answers_cite_their_clause() -> None:
    answer = await ExtractiveAnswerer().answer("What is the liability limit?", HITS)

    assert answer.grounded
    assert answer.citations == [HITS[0].clause.id]


async def test_extractive_answers_admit_when_nothing_matches() -> None:
    answer = await ExtractiveAnswerer().answer("Can we bring pets to the office?", HITS)

    assert (answer.text, answer.grounded, answer.citations) == (NOT_FOUND, False, [])


def openai_client(content: str, seen: list[dict[str, object]]) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return httpx.AsyncClient(base_url="https://llm.test/v1", transport=httpx.MockTransport(handler))


async def test_llm_answers_are_mapped_to_cited_clauses() -> None:
    seen: list[dict[str, object]] = []
    client = openai_client(json.dumps({"answer": "Liability is capped at 12 months of fees.", "clauses": [1]}), seen)

    answer = await OpenAIAnswerer("key", "model", "https://llm.test/v1", client).answer("Liability cap?", HITS)

    assert answer.citations == [HITS[0].clause.id]
    assert "[1] 8. Limitation of Liability" in json.dumps(seen[0])


async def test_llm_answers_without_valid_citations_are_not_trusted() -> None:
    for content in (
        json.dumps({"answer": "Yes.", "clauses": [7]}),
        "not json",
        json.dumps({"answer": "", "clauses": []}),
    ):
        answer = await OpenAIAnswerer("key", "model", "https://llm.test/v1", openai_client(content, [])).answer(
            "Q?", HITS
        )
        assert (answer.grounded, answer.citations) == (False, [])
