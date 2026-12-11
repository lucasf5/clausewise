import uuid
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from clausewise.analysis.embeddings import Embedder, HashingEmbedder
from clausewise.answering import Answerer, ExtractiveAnswerer, OpenAIAnswerer
from clausewise.config import get_settings
from clausewise.db import get_session
from clausewise.models import User
from clausewise.security import read_token

SessionDep = Annotated[AsyncSession, Depends(get_session)]

_bearer = HTTPBearer(auto_error=False)


async def current_user(
    session: SessionDep, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    user_id: uuid.UUID | None = read_token(credentials.credentials) if credentials else None
    user = await session.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"}
        )
    return user


CurrentUser = Annotated[User, Depends(current_user)]


@lru_cache
def get_embedder() -> Embedder:
    return HashingEmbedder()


@lru_cache
def get_answerer() -> Answerer:
    settings = get_settings()
    if settings.answerer == "openai":
        if settings.openai_api_key is None:
            raise RuntimeError("CLAUSEWISE_OPENAI_API_KEY is required when CLAUSEWISE_ANSWERER=openai.")
        return OpenAIAnswerer(
            api_key=settings.openai_api_key.get_secret_value(),
            model=settings.openai_model,
            base_url=settings.openai_base_url,
        )
    return ExtractiveAnswerer()


EmbedderDep = Annotated[Embedder, Depends(get_embedder)]
AnswererDep = Annotated[Answerer, Depends(get_answerer)]
