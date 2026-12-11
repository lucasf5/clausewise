from httpx import AsyncClient
from sqlalchemy import select, update

from clausewise.db import get_sessionmaker
from clausewise.models import AnalysisJob, ContractFile, JobStatus
from tests.conftest import SAMPLES, process_queue, register, upload


async def test_register_login_and_me(client: AsyncClient) -> None:
    headers = await register(client, email="Owner@Example.com")

    me = await client.get("/auth/me", headers=headers)
    login = await client.post("/auth/login", json={"email": "owner@example.com", "password": "correct-horse-42"})

    assert me.json()["email"] == "owner@example.com"
    assert me.json()["organization"]["name"] == "Acme Legal"
    assert login.status_code == 200
    assert login.json()["user"]["id"] == me.json()["id"]


async def test_duplicate_emails_and_bad_credentials_are_rejected(client: AsyncClient) -> None:
    await register(client)

    duplicate = await client.post(
        "/auth/register",
        json={"organization": "Other", "name": "Ana", "email": "ana@example.com", "password": "correct-horse-42"},
    )
    wrong = await client.post("/auth/login", json={"email": "ana@example.com", "password": "wrong-password"})
    unknown = await client.post("/auth/login", json={"email": "nobody@example.com", "password": "wrong-password"})

    assert duplicate.status_code == 409
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


async def test_requests_without_a_valid_token_are_rejected(client: AsyncClient) -> None:
    assert (await client.get("/contracts")).status_code == 401
    assert (await client.get("/contracts", headers={"Authorization": "Bearer forged"})).status_code == 401


async def test_upload_is_queued_then_analyzed(client: AsyncClient, auth: dict[str, str]) -> None:
    contract_id = await upload(client, auth, "contrato-prestacao-servicos.txt")

    queued = await client.get(f"/contracts/{contract_id}", headers=auth)
    assert queued.json()["status"] == "queued"
    assert await process_queue() == 1

    detail = (await client.get(f"/contracts/{contract_id}", headers=auth)).json()
    assert detail["status"] == "ready"
    assert detail["title"] == "Contrato de prestação de serviços de tecnologia"
    assert detail["language"] == "pt"
    assert detail["risk_score"] == 100
    assert detail["finding_counts"] == {"high": 4, "medium": 4}
    assert [finding["severity"] for finding in detail["findings"]][:4] == ["high"] * 4
    assert len(detail["clauses"]) == 11
    assert detail["clauses"][5]["clause_label"] == "Liability"

    liability = next(finding for finding in detail["findings"] if finding["rule"] == "unlimited_liability")
    assert liability["clause_id"] == detail["clauses"][5]["id"]
    assert "ilimitada" in liability["evidence"]

    listing = (await client.get("/contracts", headers=auth)).json()
    assert listing[0]["finding_counts"] == {"high": 4, "medium": 4}


async def test_original_files_are_discarded_after_analysis(client: AsyncClient, auth: dict[str, str]) -> None:
    await upload(client, auth, "master-services-agreement.txt")
    await process_queue()

    async with get_sessionmaker()() as session:
        assert (await session.scalars(select(ContractFile))).all() == []


async def test_contracts_are_isolated_per_organization(client: AsyncClient, auth: dict[str, str]) -> None:
    contract_id = await upload(client, auth, "master-services-agreement.txt")
    await process_queue()
    intruder = await register(client, email="mallory@example.com", organization="Rival Corp")

    assert (await client.get(f"/contracts/{contract_id}", headers=intruder)).status_code == 404
    assert (await client.delete(f"/contracts/{contract_id}", headers=intruder)).status_code == 404
    assert (
        await client.post(f"/contracts/{contract_id}/questions", headers=intruder, json={"question": "liability cap?"})
    ).status_code == 404
    assert (await client.get("/contracts", headers=intruder)).json() == []
    assert (await client.get("/search", headers=intruder, params={"q": "liability"})).json() == []


async def test_upload_validation(client: AsyncClient, auth: dict[str, str]) -> None:
    content = (SAMPLES / "master-services-agreement.txt").read_bytes()
    await client.post("/contracts", headers=auth, files={"file": ("msa.txt", content)})

    duplicate = await client.post("/contracts", headers=auth, files={"file": ("copy.txt", content)})
    wrong_type = await client.post("/contracts", headers=auth, files={"file": ("photo.png", b"\x89PNG\r\n\x1a\n")})
    too_large = await client.post(
        "/contracts", headers=auth, files={"file": ("big.txt", b"a" * (10 * 1024 * 1024 + 1))}
    )

    assert duplicate.status_code == 409
    assert wrong_type.status_code == 415
    assert too_large.status_code == 413


async def test_unreadable_documents_fail_without_retries(client: AsyncClient, auth: dict[str, str]) -> None:
    response = await client.post(
        "/contracts", headers=auth, files={"file": ("tiny.txt", b"Too short to be a contract.")}
    )
    await process_queue()

    detail = (await client.get(f"/contracts/{response.json()['id']}", headers=auth)).json()
    assert detail["status"] == "failed"
    assert "too little text" in detail["error"]


async def test_unexpected_errors_are_retried_with_backoff(
    client: AsyncClient, auth: dict[str, str], monkeypatch
) -> None:
    async def explode(*_: object) -> None:
        raise RuntimeError("database hiccup")

    monkeypatch.setattr("clausewise.worker.analyze_contract", explode)
    contract_id = await upload(client, auth, "master-services-agreement.txt")
    await process_queue()

    async with get_sessionmaker()() as session:
        job = await session.scalar(select(AnalysisJob))
        assert job is not None
        assert (job.status, job.attempts, job.last_error) == (JobStatus.QUEUED, 1, "Analysis failed unexpectedly.")
        await session.execute(update(AnalysisJob).values(run_after=job.locked_at, attempts=3))
        await session.commit()

    await process_queue()
    detail = (await client.get(f"/contracts/{contract_id}", headers=auth)).json()
    assert detail["status"] == "failed"


async def test_questions_are_answered_with_citations(client: AsyncClient, auth: dict[str, str]) -> None:
    contract_id = await upload(client, auth, "master-services-agreement.txt")
    await process_queue()
    clauses = {
        clause["heading"]: clause["id"]
        for clause in (await client.get(f"/contracts/{contract_id}", headers=auth)).json()["clauses"]
    }

    answer = (
        await client.post(
            f"/contracts/{contract_id}/questions",
            headers=auth,
            json={"question": "Is liability limited to the fees paid?"},
        )
    ).json()
    unknown = (
        await client.post(
            f"/contracts/{contract_id}/questions", headers=auth, json={"question": "Who pays for parking spaces?"}
        )
    ).json()

    assert answer["grounded"] is True
    assert "limited to the fees paid" in answer["answer"]
    assert answer["citations"][0]["clause_id"] == clauses["8. Limitation of Liability"]
    assert unknown == {"answer": unknown["answer"], "grounded": False, "citations": []}


async def test_questions_wait_for_analysis(client: AsyncClient, auth: dict[str, str]) -> None:
    contract_id = await upload(client, auth, "master-services-agreement.txt")

    response = await client.post(
        f"/contracts/{contract_id}/questions", headers=auth, json={"question": "Who owns the IP?"}
    )

    assert response.status_code == 409


async def test_hybrid_search_ranks_matching_clauses_first(client: AsyncClient, auth: dict[str, str]) -> None:
    await upload(client, auth, "master-services-agreement.txt")
    await upload(client, auth, "contrato-prestacao-servicos.txt")
    await process_queue()

    english = (await client.get("/search", headers=auth, params={"q": "personal data breach notification"})).json()
    portuguese = (await client.get("/search", headers=auth, params={"q": "rescisão sem justa causa"})).json()

    assert english[0]["heading"] == "6. Data Protection"
    assert english[0]["clause_label"] == "Data protection"
    assert portuguese[0]["heading"] == "CLÁUSULA QUARTA - DA RESCISÃO"


async def test_deleting_a_contract_removes_its_clauses(client: AsyncClient, auth: dict[str, str]) -> None:
    contract_id = await upload(client, auth, "master-services-agreement.txt")
    await process_queue()

    assert (await client.delete(f"/contracts/{contract_id}", headers=auth)).status_code == 204
    assert (await client.get("/search", headers=auth, params={"q": "liability"})).json() == []


async def test_health(client: AsyncClient) -> None:
    assert (await client.get("/health")).json() == {"status": "ok"}
