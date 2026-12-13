from __future__ import annotations

import hashlib
import hmac
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import SessionLocal, get_db
from .email_auth import LOGIN, OTP_TTL, create_otp_challenge, otp_hash, source_fingerprint
from .email_delivery import EmailDeliveryError, send_otp_email
from .models import AuthLoginAttempt, OtpChallenge, User, utc_now
from .schemas import AuthResponse, UserRead
from .security import create_access_token

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth/login", tags=["authentication"])

LOGIN_FAILURE_WINDOW = timedelta(minutes=15)
LOGIN_FAILURE_RETENTION = timedelta(days=1)
MAX_LOGIN_FAILURES_PER_EMAIL = 5
MAX_LOGIN_FAILURES_PER_SOURCE = 20
COOKIE_NAME = "devflow_access"


class LoginChallengeResponse(BaseModel):
    challenge_id: str
    expires_in_seconds: int = int(OTP_TTL.total_seconds())
    resend_after_seconds: int


class LoginOtpRequest(BaseModel):
    challenge_id: str = Field(min_length=36, max_length=36)
    otp: str = Field(pattern=r"^\d{6}$")


class ResendLoginOtpRequest(BaseModel):
    challenge_id: str = Field(min_length=36, max_length=36)


class LoginChallengeStatusResponse(BaseModel):
    status: Literal["pending", "sent", "failed", "expired"]


def email_fingerprint(email: str) -> str:
    key = get_settings().jwt_secret.encode("utf-8")
    normalized = email.strip().lower()
    return hmac.new(key, f"login:{normalized}".encode("utf-8"), hashlib.sha256).hexdigest()


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def enforce_login_rate_limit(
    email_key: str,
    source_key: str,
    db: Session,
) -> None:
    now = utc_now()
    cutoff = now - LOGIN_FAILURE_WINDOW
    db.query(AuthLoginAttempt).filter(
        AuthLoginAttempt.created_at < now - LOGIN_FAILURE_RETENTION
    ).delete(synchronize_session=False)
    email_failures = db.scalar(
        select(func.count())
        .select_from(AuthLoginAttempt)
        .where(
            AuthLoginAttempt.email_fingerprint == email_key,
            AuthLoginAttempt.created_at >= cutoff,
        )
    ) or 0
    source_failures = db.scalar(
        select(func.count())
        .select_from(AuthLoginAttempt)
        .where(
            AuthLoginAttempt.source_fingerprint == source_key,
            AuthLoginAttempt.created_at >= cutoff,
        )
    ) or 0
    if (
        email_failures >= MAX_LOGIN_FAILURES_PER_EMAIL
        or source_failures >= MAX_LOGIN_FAILURES_PER_SOURCE
    ):
        db.commit()
        raise HTTPException(
            status_code=429,
            detail="Too many sign-in attempts. Please try again later.",
        )
    db.commit()


def record_failed_login(email_key: str, source_key: str, db: Session) -> None:
    db.add(
        AuthLoginAttempt(
            email_fingerprint=email_key,
            source_fingerprint=source_key,
            created_at=utc_now(),
        )
    )
    db.commit()


def clear_failed_logins(email_key: str, db: Session) -> None:
    db.query(AuthLoginAttempt).filter(
        AuthLoginAttempt.email_fingerprint == email_key
    ).delete(synchronize_session=False)
    db.commit()


def start_login_challenge(
    user: User,
    request: Request,
    db: Session,
    background_tasks: BackgroundTasks,
) -> LoginChallengeResponse:
    challenge, code = create_otp_challenge(
        user,
        LOGIN,
        source_fingerprint(request),
        db,
    )
    background_tasks.add_task(
        _deliver_login_otp,
        challenge.id,
        user.email,
        code,
    )
    return LoginChallengeResponse(
        challenge_id=challenge.id,
        resend_after_seconds=get_settings().otp_resend_cooldown_seconds,
    )


def _update_delivery_state(challenge_id: str, state: Literal["sent", "failed"]) -> None:
    with SessionLocal() as db:
        challenge = db.get(OtpChallenge, challenge_id)
        if challenge is None:
            raise RuntimeError("Login OTP challenge disappeared before delivery completed.")
        challenge.delivery_status = state
        if state == "failed":
            challenge.revoked_at = utc_now()
        db.commit()


def _deliver_login_otp(challenge_id: str, email: str, code: str) -> None:
    started_at = time.perf_counter()
    try:
        send_otp_email(email, code, LOGIN)
    except EmailDeliveryError:
        _update_delivery_state(challenge_id, "failed")
        logger.warning(
            "login_otp_delivery outcome=failed challenge_id=%s duration_ms=%.2f",
            challenge_id,
            (time.perf_counter() - started_at) * 1000,
        )
        return
    _update_delivery_state(challenge_id, "sent")
    logger.info(
        "login_otp_delivery outcome=accepted challenge_id=%s duration_ms=%.2f",
        challenge_id,
        (time.perf_counter() - started_at) * 1000,
    )


def _get_challenge(challenge_id: str, db: Session, *, lock: bool = False) -> OtpChallenge:
    statement = select(OtpChallenge).where(
        OtpChallenge.id == challenge_id,
        OtpChallenge.purpose == LOGIN,
    )
    if lock:
        statement = statement.with_for_update()
    challenge = db.scalar(statement)
    if challenge is None:
        raise HTTPException(status_code=400, detail="The code is invalid or expired.")
    return challenge


def _verify_login_challenge(challenge_id: str, code: str, db: Session) -> User:
    challenge = _get_challenge(challenge_id, db, lock=True)
    now = utc_now()
    invalid = HTTPException(status_code=400, detail="The code is invalid or expired.")
    if challenge.delivery_status == "failed":
        raise HTTPException(
            status_code=503,
            detail="Email delivery failed. Please request a new sign-in code.",
        )
    if challenge.delivery_status == "pending":
        raise HTTPException(
            status_code=409,
            detail="Your sign-in code is still being sent. Try again shortly.",
        )
    if (
        challenge.used_at is not None
        or challenge.revoked_at is not None
        or _as_utc(challenge.expires_at) <= now
        or challenge.attempts >= get_settings().otp_max_verify_attempts
    ):
        raise invalid

    challenge.attempts += 1
    expected_hash = otp_hash(challenge.user_id, LOGIN, code)
    if not hmac.compare_digest(challenge.code_hash, expected_hash):
        if challenge.attempts >= get_settings().otp_max_verify_attempts:
            challenge.revoked_at = now
        db.commit()
        raise invalid

    user = db.get(User, challenge.user_id)
    if user is None:
        db.rollback()
        raise invalid
    challenge.used_at = now
    user.email_verified = True
    db.commit()
    return user


def set_auth_cookie(response: Response, user_id: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=COOKIE_NAME,
        value=create_access_token(user_id),
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )


@router.post("/verify-otp", response_model=AuthResponse)
def verify_login_otp(
    payload: LoginOtpRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthResponse:
    user = _verify_login_challenge(payload.challenge_id, payload.otp, db)
    set_auth_cookie(response, user.id)
    return AuthResponse(user=UserRead.model_validate(user))


@router.post("/resend-otp", response_model=LoginChallengeResponse, status_code=202)
def resend_login_otp(
    payload: ResendLoginOtpRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> LoginChallengeResponse:
    old_challenge = _get_challenge(payload.challenge_id, db, lock=True)
    now = utc_now()
    if old_challenge.used_at is not None or (
        old_challenge.delivery_status != "failed"
        and (
            old_challenge.revoked_at is not None
            or _as_utc(old_challenge.expires_at) <= now
        )
    ):
        raise HTTPException(status_code=400, detail="The code is invalid or expired.")
    user = db.get(User, old_challenge.user_id)
    if user is None:
        raise HTTPException(status_code=400, detail="The code is invalid or expired.")

    challenge, code = create_otp_challenge(
        user,
        LOGIN,
        source_fingerprint(request),
        db,
    )
    background_tasks.add_task(_deliver_login_otp, challenge.id, user.email, code)
    return LoginChallengeResponse(
        challenge_id=challenge.id,
        resend_after_seconds=get_settings().otp_resend_cooldown_seconds,
    )


@router.get(
    "/challenges/{challenge_id}",
    response_model=LoginChallengeStatusResponse,
)
def login_challenge_status(
    challenge_id: str,
    db: Session = Depends(get_db),
) -> LoginChallengeStatusResponse:
    challenge = _get_challenge(challenge_id, db)
    if challenge.delivery_status == "failed":
        state = "failed"
    elif _as_utc(challenge.expires_at) <= utc_now() or challenge.revoked_at is not None:
        state = "expired"
    else:
        state = challenge.delivery_status
    return LoginChallengeStatusResponse(status=state)
