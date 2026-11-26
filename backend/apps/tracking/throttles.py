import re

from django.core.cache import cache
from rest_framework.throttling import SimpleRateThrottle


class RailRadarLookupThrottle(SimpleRateThrottle):
    """Limit upstream-backed lookups per client IP, regardless of auth state."""

    scope = "railradar_lookup"

    def allow_request(self, request, view):
        # Ordinary text search never calls RailRadar; keep it unaffected.
        query = request.query_params.get("q", "")
        if request.path.rstrip("/").endswith("/trains") and not re.fullmatch(r"\d{4,5}", query.strip()):
            return True
        train_number = view.kwargs.get("train_number")
        if request.path.rstrip("/").endswith("/live") and train_number:
            date_key = request.query_params.get("date") or "auto"
            if cache.get(f"railpulse:live:{train_number}:{date_key}") is not None:
                return True
        if request.path.rstrip("/").endswith("/trains") and re.fullmatch(r"\d{4,5}", query.strip()):
            if cache.get(f"railpulse:live:{query.strip()}:auto") is not None:
                return True
        return super().allow_request(request, view)

    def get_cache_key(self, request, view):
        # Nginx overwrites X-Real-IP from the socket address. Avoid trusting the
        # client-controlled X-Forwarded-For chain for quota protection.
        ident = request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")
        if not ident:
            return None
        return self.cache_format % {"scope": self.scope, "ident": ident}


class TrackingHeartbeatThrottle(SimpleRateThrottle):
    scope = "tracking_heartbeat"

    def get_cache_key(self, request, view):
        ident = request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR")
        if not ident:
            return None
        return self.cache_format % {"scope": self.scope, "ident": ident}
