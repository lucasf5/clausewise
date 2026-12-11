import json
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from clausewise.analysis.text import sentences, tokens
from clausewise.retrieval import SearchHit

NOT_FOUND = "The contract does not seem to address this. Check with your legal team before relying on it."


@dataclass(frozen=True, slots=True)
class Answer:
    text: str
    citations: list[uuid.UUID] = field(default_factory=list)
    grounded: bool = True


class Answerer(Protocol):
    async def answer(self, question: str, hits: Sequence[SearchHit]) -> Answer: ...


class ExtractiveAnswerer:
    def __init__(self, max_sentences: int = 3, min_overlap: float = 0.25) -> None:
        self.max_sentences = max_sentences
        self.min_overlap = min_overlap

    async def answer(self, question: str, hits: Sequence[SearchHit]) -> Answer:
        question_terms = set(tokens(question))
        if not question_terms or not hits:
            return Answer(text=NOT_FOUND, grounded=False)

        scored: list[tuple[float, int, str, uuid.UUID]] = []
        for rank, hit in enumerate(hits):
            for sentence in sentences(hit.clause.text):
                overlap = len(question_terms & set(tokens(sentence))) / len(question_terms)
                scored.append((overlap - rank * 0.01, rank, sentence, hit.clause.id))

        best = [item for item in sorted(scored, key=lambda item: item[0], reverse=True) if item[0] >= self.min_overlap]
        if not best:
            return Answer(text=NOT_FOUND, grounded=False)

        chosen = best[: self.max_sentences]
        citations = list(dict.fromkeys(clause_id for *_, clause_id in chosen))
        return Answer(text=" ".join(sentence for _, _, sentence, _ in chosen), citations=citations)


SYSTEM_PROMPT = (
    "You review contracts. Answer only from the numbered clauses provided. "
    "Reply as JSON with keys 'answer' (string, same language as the question) and 'clauses' (list of clause numbers used). "
    "If the clauses do not answer the question, set 'answer' to an empty string and 'clauses' to []."
)


class OpenAIAnswerer:
    def __init__(self, api_key: str, model: str, base_url: str, client: httpx.AsyncClient | None = None) -> None:
        self.model = model
        self.client = client or httpx.AsyncClient(base_url=base_url, timeout=30.0)
        self.headers = {"Authorization": f"Bearer {api_key}"}

    async def answer(self, question: str, hits: Sequence[SearchHit]) -> Answer:
        if not hits:
            return Answer(text=NOT_FOUND, grounded=False)

        context = "\n\n".join(
            f"[{index}] {hit.clause.heading}\n{hit.clause.text}" for index, hit in enumerate(hits, start=1)
        )
        response = await self.client.post(
            "/chat/completions",
            headers=self.headers,
            json={
                "model": self.model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"Clauses:\n{context}\n\nQuestion: {question}"},
                ],
            },
        )
        response.raise_for_status()

        try:
            payload = json.loads(response.json()["choices"][0]["message"]["content"])
            text = str(payload["answer"]).strip()
            numbers = [int(number) for number in payload["clauses"]]
        except (KeyError, IndexError, TypeError, ValueError):
            return Answer(text=NOT_FOUND, grounded=False)

        citations = [hits[number - 1].clause.id for number in numbers if 1 <= number <= len(hits)]
        if not text or not citations:
            return Answer(text=NOT_FOUND, grounded=False)
        return Answer(text=text, citations=list(dict.fromkeys(citations)))
