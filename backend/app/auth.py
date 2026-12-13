import logging
import secrets
import time
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .email_auth import source_fingerprint
from .login_otp import (
    COOKIE_NAME,
    LoginChallengeResponse,
    clear_failed_logins,
    email_fingerprint,
    enforce_login_rate_limit,
    record_failed_login,
    set_auth_cookie,
    start_login_challenge,
)
from .models import User
from .schemas import AuthResponse, LoginRequest, UserCreate, UserRead, UserUpdate
from .security import get_token_subject, hash_password, password_context, verify_password

router = APIRouter(prefix="/auth", tags=["authentication"])
bearer_scheme = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)
_DUMMY_PASSWORD_HASH = password_context.hash(secrets.token_urlsafe(32))


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    token = credentials.credentials if credentials else request.cookies.get(COOKIE_NAME)
    user_id = get_token_subject(token) if token else None
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verify your email address before accessing this account.",
        )
    return user


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserCreate,
    db: Session = Depends(get_db),
) -> AuthResponse:
    started_at = time.perf_counter()
    email = str(payload.email).lower()
    lookup_started = time.perf_counter()
    if db.scalar(select(User).where(User.email == email)):
        logger.info(
            "auth_registration outcome=duplicate total_ms=%.2f",
            (time.perf_counter() - started_at) * 1000,
        )
        raise HTTPException(status_code=409, detail="Email is already registered")
    user_lookup_ms = (time.perf_counter() - lookup_started) * 1000
    hash_started = time.perf_counter()
    password_hash = hash_password(payload.password)
    password_hash_ms = (time.perf_counter() - hash_started) * 1000
    user = User(
        email=email,
        name=payload.name,
        password_hash=password_hash,
        email_verified=False,
    )
    insert_started = time.perf_counter()
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered") from None
    db_insert_ms = (time.perf_counter() - insert_started) * 1000
    logger.info(
        "auth_registration outcome=created user_lookup_ms=%.2f password_hash_ms=%.2f "
        "db_insert_ms=%.2f total_ms=%.2f",
        user_lookup_ms,
        password_hash_ms,
        db_insert_ms,
        (time.perf_counter() - started_at) * 1000,
    )
    return AuthResponse(user=UserRead.model_validate(user))


@router.post(
    "/login",
    response_model=LoginChallengeResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def login(
    payload: LoginRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> LoginChallengeResponse:
    started_at = time.perf_counter()
    email = str(payload.email).lower()
    email_key = email_fingerprint(email)
    source_key = source_fingerprint(request)
    rate_limit_started = time.perf_counter()
    enforce_login_rate_limit(email_key, source_key, db)
    rate_limit_ms = (time.perf_counter() - rate_limit_started) * 1000

    lookup_started = time.perf_counter()
    user = db.scalar(select(User).where(User.email == email))
    user_lookup_ms = (time.perf_counter() - lookup_started) * 1000

    password_started = time.perf_counter()
    valid_password = verify_password(
        payload.password,
        user.password_hash if user is not None else _DUMMY_PASSWORD_HASH,
    )
    password_verify_ms = (time.perf_counter() - password_started) * 1000
    if user is None or not valid_password:
        record_failed_login(email_key, source_key, db)
        logger.info(
            "auth_login outcome=rejected rate_limit_ms=%.2f user_lookup_ms=%.2f "
            "password_verify_ms=%.2f total_ms=%.2f",
            rate_limit_ms,
            user_lookup_ms,
            password_verify_ms,
            (time.perf_counter() - started_at) * 1000,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    clear_failed_logins(email_key, db)
    challenge_started = time.perf_counter()
    challenge = start_login_challenge(user, request, db, background_tasks)
    logger.info(
        "auth_login outcome=challenge rate_limit_ms=%.2f user_lookup_ms=%.2f "
        "password_verify_ms=%.2f challenge_setup_ms=%.2f total_ms=%.2f",
        rate_limit_ms,
        user_lookup_ms,
        password_verify_ms,
        (time.perf_counter() - challenge_started) * 1000,
        (time.perf_counter() - started_at) * 1000,
    )
    return challenge


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax")


@router.get("/me", response_model=UserRead)
def read_profile(user: User = Depends(get_current_user)) -> User:
    return user


@router.patch("/me", response_model=UserRead)
def update_profile(
    payload: UserUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    user.name = payload.name
    db.commit()
    db.refresh(user)
    return user


_set_auth_cookie = set_auth_cookie
