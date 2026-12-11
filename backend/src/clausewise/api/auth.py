from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from clausewise.deps import CurrentUser, SessionDep
from clausewise.models import Organization, User
from clausewise.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from clausewise.security import hash_password, issue_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

_DUMMY_HASH = hash_password("timing-equalizer-password")


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterIn, session: SessionDep) -> TokenOut:
    organization = Organization(name=payload.organization.strip())
    user = User(
        organization=organization,
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from error
    return TokenOut(access_token=issue_token(user.id), user=UserOut.model_validate(user))


@router.post("/login")
async def login(payload: LoginIn, session: SessionDep) -> TokenOut:
    user = await session.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if user is None:
        verify_password(_DUMMY_HASH, payload.password)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect.")
    if not verify_password(user.password_hash, payload.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect.")
    return TokenOut(access_token=issue_token(user.id), user=UserOut.model_validate(user))


@router.get("/me")
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
