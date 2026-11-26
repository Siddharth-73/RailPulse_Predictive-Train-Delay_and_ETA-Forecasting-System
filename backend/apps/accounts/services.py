import hashlib
import hmac
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import AccountActionToken


class InvalidAccountToken(Exception):
    pass


def _token_digest(raw_token):
    return hmac.HMAC(
        settings.SECRET_KEY.encode("utf-8"),
        raw_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def create_account_token_raw(user, purpose):
    now = timezone.now()
    lifetime = (
        settings.EMAIL_VERIFICATION_TIMEOUT
        if purpose == AccountActionToken.Purpose.VERIFY_EMAIL
        else settings.PASSWORD_RESET_TIMEOUT
    )
    raw_token = secrets.token_urlsafe(32)
    with transaction.atomic():
        AccountActionToken.objects.filter(
            user=user,
            purpose=purpose,
            consumed_at__isnull=True,
        ).update(consumed_at=now)
        AccountActionToken.objects.create(
            user=user,
            purpose=purpose,
            token_hash=_token_digest(raw_token),
            expires_at=now + timedelta(seconds=lifetime),
        )
    return raw_token, lifetime


def issue_account_token(user, purpose):
    if purpose == AccountActionToken.Purpose.VERIFY_EMAIL:
        page = "/verify-email"
        subject = "Verify your रेलPulse email"
        instruction = "Use this link to verify your email address and activate your account:"
    else:
        page = "/password-reset"
        subject = "Reset your रेलPulse password"
        instruction = "Use this link to choose a new password:"

    raw_token, lifetime = create_account_token_raw(user, purpose)

    query = urlencode({"token": raw_token})
    link = f"{settings.FRONTEND_BASE_URL.rstrip('/')}{page}?{query}"
    message = (
        f"Hello,\n\n{instruction}\n\n{link}\n\n"
        f"This link expires in {max(lifetime // 60, 1)} minutes. "
        "If you did not request this, you can ignore this email.\n"
    )
    try:
        sent = send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
        if sent != 1:
            raise RuntimeError("The account email could not be sent.")
        return {"delivered": True, "dev_link": link if settings.DEBUG else None}
    except Exception as exc:
        if settings.DEBUG:
            # In local dev (e.g. Resend onboarding@resend.dev restricting recipients),
            # log the verification/reset link so signup & password reset stay testable.
            print(f"\n[रेलPulse DEV EMAIL FALLBACK] To: {user.email}\nSubject: {subject}\nLink: {link}\nReason: {exc}\n")
            return {"delivered": False, "dev_link": link}
        raise RuntimeError("The account email could not be sent.") from exc


def consume_account_token(raw_token, purpose):
    digest = _token_digest(raw_token)
    now = timezone.now()
    with transaction.atomic():
        token = (
            AccountActionToken.objects.select_for_update()
            .select_related("user")
            .filter(token_hash=digest, purpose=purpose)
            .first()
        )
        if (
            token is None
            or token.consumed_at is not None
            or token.expires_at <= now
            or not hmac.compare_digest(token.token_hash, digest)
        ):
            raise InvalidAccountToken
        token.consumed_at = now
        token.save(update_fields=("consumed_at",))
        return token.user
