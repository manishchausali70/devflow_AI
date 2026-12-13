import logging
import time

import httpx

from .config import get_settings

logger = logging.getLogger(__name__)


class EmailDeliveryError(RuntimeError):
    pass


def send_otp_email(email: str, code: str, purpose: str) -> None:
    settings = get_settings()
    if not settings.resend_api_key:
        raise EmailDeliveryError("RESEND_API_KEY is not configured.")

    if purpose == "email_verification":
        subject = "Verify your DevFlow AI email"
        action = "verify your email address"
    elif purpose == "login":
        subject = "Your DevFlow AI sign-in code"
        action = "sign in to DevFlow AI"
    else:
        subject = "Reset your DevFlow AI password"
        action = "reset your password"

    response: httpx.Response
    started_at = time.perf_counter()
    try:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={
                "from": settings.email_from,
                "to": [email],
                "subject": subject,
                "html": (
                    "<p>Your DevFlow AI verification code is:</p>"
                    f"<p style=\"font-size:24px;font-weight:700;letter-spacing:8px\">{code}</p>"
                    f"<p>Use this code to {action}. It expires in 5 minutes.</p>"
                    "<p>If you did not request this, you can ignore this email.</p>"
                ),
                "text": (
                    f"Your DevFlow AI code is {code}. Use it to {action}. "
                    "It expires in 5 minutes. If you did not request this, ignore this email."
                ),
            },
            timeout=10.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        logger.warning(
            "otp_email_delivery outcome=failed purpose=%s duration_ms=%.2f",
            purpose,
            (time.perf_counter() - started_at) * 1000,
        )
        raise EmailDeliveryError("Resend could not deliver the email.") from error
    logger.info(
        "otp_email_delivery outcome=accepted purpose=%s duration_ms=%.2f",
        purpose,
        (time.perf_counter() - started_at) * 1000,
    )
