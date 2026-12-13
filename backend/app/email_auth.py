from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .email_delivery import EmailDeliveryError, send_otp_email
from .models import OtpChallenge, User, utc_now
from .security import hash_password

router = APIRouter(prefix="/auth", tags=["authentication"])
VERIFICATION = "email_verification"
PASSWORD_RESET = "password_reset"
LOGIN = "login"
OTP_TTL = timedelta(minutes=5)
RATE_WINDOW = timedelta(hours=1)
CHALLENGE_RETENTION = timedelta(days=1)
GENERIC_OTP_MESSAGE = "If the account is eligible, a code will be sent shortly."
logger = logging.getLogger(__name__)


class EmailRequest(BaseModel):
    email: EmailStr


class VerifyOtpRequest(EmailRequest):
    otp: str = Field(pattern=r"^\d{6}$")


class ResetPasswordRequest(VerifyOtpRequest):
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


class MessageResponse(BaseModel):
    message: str


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def otp_hash(user_id: str, purpose: str, code: str) -> str:
    secret = get_settings().jwt_secret.encode("utf-8")
    message = f"{user_id}:{purpose}:{code}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def source_fingerprint(request: Request) -> str:
    address = request.client.host if request.client else "unknown"
    key = get_settings().jwt_secret.encode("utf-8")
    return hmac.new(key, f"otp-source:{address}".encode("utf-8"), hashlib.sha256).hexdigest()


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _raise_delivery_error(error: EmailDeliveryError, db: Session, challenge: OtpChallenge) -> None:
    challenge.revoked_at = utc_now()
    challenge.delivery_status = "failed"
    db.commit()
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Email delivery is temporarily unavailable. Please try again later.",
    ) from error


def create_otp_challenge(
    user: User,
    purpose: str,
    source_fingerprint: str,
    db: Session,
) -> tuple[OtpChallenge, str]:
    settings = get_settings()
    now = utc_now()
    challenge_started = time.perf_counter()
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    db.query(OtpChallenge).filter(
        OtpChallenge.user_id == user.id,
        OtpChallenge.purpose == purpose,
        OtpChallenge.created_at < now - CHALLENGE_RETENTION,
    ).delete(synchronize_session=False)

    recent = db.scalar(
        select(func.count())
        .select_from(OtpChallenge)
        .where(
            OtpChallenge.user_id == user.id,
            OtpChallenge.purpose == purpose,
            OtpChallenge.created_at >= now - RATE_WINDOW,
        )
    ) or 0
    if recent >= settings.otp_max_sends_per_hour:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many code requests. Please try again later.",
        )

    latest = db.scalar(
        select(OtpChallenge)
        .where(
            OtpChallenge.user_id == user.id,
            OtpChallenge.purpose == purpose,
        )
        .order_by(OtpChallenge.created_at.desc())
        .limit(1)
    )
    if (
        latest
        and latest.delivery_status != "failed"
        and now - _as_utc(latest.created_at)
        < timedelta(seconds=settings.otp_resend_cooldown_seconds)
    ):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Please wait before requesting another code.",
        )

    source_recent = db.scalar(
        select(func.count())
        .select_from(OtpChallenge)
        .where(
            OtpChallenge.source_fingerprint == source_fingerprint,
            OtpChallenge.created_at >= now - RATE_WINDOW,
        )
    ) or 0
    if source_recent >= settings.otp_max_sends_per_hour * 3:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many code requests. Please try again later.",
        )

    if latest and latest.used_at is None and latest.revoked_at is None:
        latest.revoked_at = now

    generation_started = time.perf_counter()
    code = generate_otp()
    otp_generation_ms = (time.perf_counter() - generation_started) * 1000
    challenge = OtpChallenge(
        user_id=user.id,
        purpose=purpose,
        code_hash=otp_hash(user.id, purpose, code),
        source_fingerprint=source_fingerprint,
        attempts=0,
        created_at=now,
        expires_at=now + OTP_TTL,
    )
    insert_started = time.perf_counter()
    db.add(challenge)
    db.commit()
    otp_insert_ms = (time.perf_counter() - insert_started) * 1000
    logger.info(
        "otp_challenge_created purpose=%s otp_generation_ms=%.2f "
        "otp_insert_ms=%.2f total_ms=%.2f",
        purpose,
        otp_generation_ms,
        otp_insert_ms,
        (time.perf_counter() - challenge_started) * 1000,
    )
    return challenge, code


def _issue_challenge(
    user: User,
    purpose: str,
    source: str,
    db: Session,
) -> None:
    challenge, code = create_otp_challenge(user, purpose, source, db)
    try:
        send_otp_email(user.email, code, purpose)
    except EmailDeliveryError as error:
        _raise_delivery_error(error, db, challenge)
    challenge.delivery_status = "sent"
    db.commit()


def issue_email_verification(user: User, db: Session, request: Request | None = None) -> None:
    source = source_fingerprint(request) if request else _internal_source_fingerprint()
    _issue_challenge(user, VERIFICATION, source, db)


def _internal_source_fingerprint() -> str:
    key = get_settings().jwt_secret.encode("utf-8")
    return hmac.new(key, b"otp-source:registration", hashlib.sha256).hexdigest()


def _request_code(
    email: str,
    purpose: str,
    request: Request,
    db: Session,
) -> None:
    normalized_email = str(email).lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        return
    if purpose == VERIFICATION and user.email_verified:
        return
    try:
        _issue_challenge(user, purpose, source_fingerprint(request), db)
    except HTTPException as error:
        if error.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            return
        raise


def _active_challenge(user: User, purpose: str, db: Session) -> OtpChallenge | None:
    return db.scalar(
        select(OtpChallenge)
        .where(
            OtpChallenge.user_id == user.id,
            OtpChallenge.purpose == purpose,
            OtpChallenge.used_at.is_(None),
            OtpChallenge.revoked_at.is_(None),
        )
        .order_by(OtpChallenge.created_at.desc())
        .limit(1)
        .with_for_update()
    )


def _verify_challenge(
    email: str,
    code: str,
    purpose: str,
    db: Session,
) -> tuple[User, OtpChallenge]:
    user = db.scalar(select(User).where(User.email == str(email).lower()))
    challenge = _active_challenge(user, purpose, db) if user else None
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="The code is invalid or expired.",
    )
    if user is None or challenge is None:
        raise invalid

    settings = get_settings()
    now = utc_now()
    if (
        _as_utc(challenge.expires_at) <= now
        or challenge.attempts >= settings.otp_max_verify_attempts
    ):
        raise invalid

    challenge.attempts += 1
    expected_hash = otp_hash(user.id, purpose, code)
    if not hmac.compare_digest(challenge.code_hash, expected_hash):
        if challenge.attempts >= settings.otp_max_verify_attempts:
            challenge.revoked_at = now
        db.commit()
        raise invalid

    challenge.used_at = now
    return user, challenge


@router.post("/send-otp", response_model=MessageResponse, status_code=202)
def send_otp(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    _request_code(str(payload.email), VERIFICATION, request, db)
    return MessageResponse(message=GENERIC_OTP_MESSAGE)


@router.post("/verify-otp", response_model=MessageResponse)
def verify_otp(
    payload: VerifyOtpRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    user, _ = _verify_challenge(str(payload.email), payload.otp, VERIFICATION, db)
    user.email_verified = True
    db.commit()
    return MessageResponse(message="Your email address has been verified.")


@router.post("/resend-otp", response_model=MessageResponse, status_code=202)
def resend_otp(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    _request_code(str(payload.email), VERIFICATION, request, db)
    return MessageResponse(message=GENERIC_OTP_MESSAGE)


@router.post("/forgot-password", response_model=MessageResponse, status_code=202)
def forgot_password(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    _request_code(str(payload.email), PASSWORD_RESET, request, db)
    return MessageResponse(message=GENERIC_OTP_MESSAGE)


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> MessageResponse:
    user, _ = _verify_challenge(str(payload.email), payload.otp, PASSWORD_RESET, db)
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    response.delete_cookie("devflow_access", path="/", httponly=True, samesite="lax")
    return MessageResponse(message="Your password has been reset. Please sign in.")
