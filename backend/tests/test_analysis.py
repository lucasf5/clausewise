import io
import math

import pytest
from docx import Document

from clausewise.analysis.embeddings import HashingEmbedder
from clausewise.analysis.extraction import DOCX, TEXT, UnsupportedDocumentError, extract_text, sniff_media_type
from clausewise.analysis.playbook import ClauseView, review, risk_score
from clausewise.analysis.segmentation import segment
from clausewise.analysis.taxonomy import classify
from clausewise.analysis.text import detect_language, fold, sentences
from clausewise.config import Settings
from clausewise.models import Severity
from tests.conftest import SAMPLES


def analyse(sample: str) -> tuple[list[ClauseView], dict[str, Severity]]:
    parts = segment((SAMPLES / sample).read_text())
    views = [
        ClauseView(index, part.heading, part.text, classify(part.heading, part.text))
        for index, part in enumerate(parts)
    ]
    return views, {draft.rule: draft.severity for draft in review(views)}


def test_fold_removes_accents_and_case() -> None:
    assert fold("CLÁUSULA Rescisão") == "clausula rescisao"


def test_sentences_split_on_terminal_punctuation() -> None:
    assert sentences("Primeira frase. Segunda frase; Terceira!") == ["Primeira frase.", "Segunda frase;", "Terceira!"]


def test_language_detection() -> None:
    assert detect_language((SAMPLES / "contrato-prestacao-servicos.txt").read_text()) == "pt"
    assert detect_language((SAMPLES / "master-services-agreement.txt").read_text()) == "en"


@pytest.mark.parametrize(
    ("sample", "expected"),
    [
        (
            "contrato-prestacao-servicos.txt",
            [
                "scope",
                "scope",
                "payment",
                "term",
                "termination",
                "liability",
                "intellectual_property",
                "non_compete",
                "penalties",
                "confidentiality",
                "governing_law",
            ],
        ),
        (
            "master-services-agreement.txt",
            [
                "scope",
                "scope",
                "payment",
                "term",
                "termination",
                "confidentiality",
                "data_protection",
                "intellectual_property",
                "liability",
                "governing_law",
            ],
        ),
    ],
)
def test_contracts_are_split_into_typed_clauses(sample: str, expected: list[str]) -> None:
    views, _ = analyse(sample)

    assert [view.clause_type for view in views] == expected


def test_risky_portuguese_contract_triggers_the_playbook() -> None:
    _, findings = analyse("contrato-prestacao-servicos.txt")

    assert findings == {
        "long_payment_terms": Severity.MEDIUM,
        "auto_renewal": Severity.HIGH,
        "short_termination_notice": Severity.MEDIUM,
        "unlimited_liability": Severity.HIGH,
        "broad_ip_assignment": Severity.MEDIUM,
        "non_compete": Severity.HIGH,
        "high_penalty": Severity.MEDIUM,
        "missing_data_protection": Severity.HIGH,
    }


def test_balanced_english_contract_only_flags_renewal() -> None:
    _, findings = analyse("master-services-agreement.txt")

    assert findings == {"auto_renewal": Severity.MEDIUM}


def test_missing_core_clauses_are_reported() -> None:
    views = [
        ClauseView(
            0, "1. Services", "Provider shall deliver the services. Customer data includes personal data.", "scope"
        )
    ]
    rules = {draft.rule for draft in review(views)}

    assert rules == {
        "missing_liability_cap",
        "missing_termination",
        "missing_confidentiality",
        "missing_data_protection",
    }


def test_risk_score_is_capped_at_100() -> None:
    views, _ = analyse("contrato-prestacao-servicos.txt")

    assert risk_score(review(views)) == 100


def test_paragraph_fallback_when_there_are_no_headings() -> None:
    parts = segment("first paragraph without headings here\n\nsecond paragraph also plain text")

    assert [part.heading for part in parts] == ["Paragraph 1", "Paragraph 2"]


def test_hashing_embeddings_are_normalised_and_semantic_enough() -> None:
    embedder = HashingEmbedder()
    liability = embedder.embed("limitation of liability capped at fees paid")
    similar = embedder.embed("liability is limited to the fees paid")
    unrelated = embedder.embed("governing law of the state of new york")

    def cosine(left: list[float], right: list[float]) -> float:
        return sum(a * b for a, b in zip(left, right, strict=True))

    assert math.isclose(sum(value * value for value in liability), 1.0, rel_tol=1e-9)
    assert cosine(liability, similar) > cosine(liability, unrelated)
    assert embedder.embed("same text") == embedder.embed("same text")


def test_text_and_docx_extraction() -> None:
    document = Document()
    for line in (SAMPLES / "master-services-agreement.txt").read_text().splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)

    assert sniff_media_type("msa.docx", buffer.getvalue()) == DOCX
    assert "Limitation of Liability" in extract_text(DOCX, buffer.getvalue())
    assert sniff_media_type("notes.txt", "Cláusula".encode()) == TEXT


@pytest.mark.parametrize(
    ("filename", "content"),
    [("image.png", b"\x89PNG\r\n"), ("fake.docx", b"not a zip"), ("latin.txt", "Cláusula".encode("latin-1"))],
)
def test_unsupported_uploads_are_rejected(filename: str, content: bytes) -> None:
    with pytest.raises(UnsupportedDocumentError):
        sniff_media_type(filename, content)


def test_documents_without_text_are_rejected() -> None:
    with pytest.raises(UnsupportedDocumentError, match="too little text"):
        extract_text(TEXT, b"short")


def test_short_jwt_secrets_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUSEWISE_JWT_SECRET", "too-short")

    with pytest.raises(ValueError, match="at least 32 characters"):
        Settings()


@pytest.mark.parametrize(
    "url", ["postgres://u:p@db:5432/app", "postgresql://u:p@db:5432/app", "postgresql+asyncpg://u:p@db:5432/app"]
)
def test_database_urls_use_the_asyncpg_driver(url: str) -> None:
    assert Settings(database_url=url).database_url == "postgresql+asyncpg://u:p@db:5432/app"
