from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from clausewise.api import auth, contracts
from clausewise.config import get_settings
from clausewise.deps import SessionDep


def create_app() -> FastAPI:
    app = FastAPI(
        title="Clausewise API",
        version="1.0.0",
        description="Contract review: clause extraction, risk findings and grounded answers.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(auth.router)
    app.include_router(contracts.router)

    @app.get("/health", tags=["health"])
    async def health(session: SessionDep) -> dict[str, str]:
        await session.execute(text("SELECT 1"))
        return {"status": "ok"}

    return app


app = create_app()
