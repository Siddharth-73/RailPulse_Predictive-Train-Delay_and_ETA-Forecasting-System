from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.accounts.models import AccountActionToken

from .models import ActiveTrackingSession
from .services import TrackingError, get_live_train_status


@shared_task(name="apps.tracking.tasks.refresh_active_tracked_trains")
def refresh_active_tracked_trains():
    """Refresh only trains actively viewed in the last 5 minutes, respecting cache and quota."""
    cutoff = timezone.now() - timedelta(minutes=5)
    # Deactivate sessions where nobody has sent a heartbeat recently.
    ActiveTrackingSession.objects.filter(is_active=True, last_viewed_at__lt=cutoff).update(is_active=False)

    active_sessions = ActiveTrackingSession.objects.filter(is_active=True, last_viewed_at__gte=cutoff)
    refreshed = 0
    errors = 0
    for session in active_sessions:
        try:
            get_live_train_status(session.train_number, journey_date=session.journey_date)
            refreshed += 1
        except TrackingError:
            errors += 1
    return {"refreshed": refreshed, "errors": errors}


@shared_task(name="apps.tracking.tasks.cleanup_expired_tokens_and_sessions")
def cleanup_expired_tokens_and_sessions():
    """Remove expired account tokens and old inactive viewing sessions."""
    now = timezone.now()
    deleted_tokens, _ = AccountActionToken.objects.filter(expires_at__lt=now - timedelta(days=1)).delete()
    deleted_sessions, _ = ActiveTrackingSession.objects.filter(
        is_active=False,
        last_viewed_at__lt=now - timedelta(days=1),
    ).delete()
    return {"deleted_tokens": deleted_tokens, "deleted_sessions": deleted_sessions}
