import json
import secrets
import time
from datetime import date, datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.predictions.services import ModelUnavailableError, predict_next_station_delay
from apps.trains.models import Train

from .models import APIRequestLog, LiveTrainObservation


class TrackingError(Exception):
    def __init__(self, message, *, status_code=503, code="tracking_unavailable"):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


def _month_bounds(today=None):
    today = today or timezone.localdate()
    start = today.replace(day=1)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    return start, end


def _effective_quota():
    return min(settings.RAILRADAR_MONTHLY_QUOTA, settings.RAILRADAR_QUOTA_SAFETY_LIMIT)


def _reserve_api_log(train_number):
    month_start, month_end = _month_bounds()
    lock_key = f"railpulse:railradar:quota-lock:{month_start:%Y-%m}"
    token = secrets.token_hex(16)
    if not cache.add(lock_key, token, timeout=15):
        raise TrackingError(
            "Live tracking is briefly busy. Please retry in a moment.",
            status_code=503,
            code="quota_guard_busy",
        )
    try:
        with transaction.atomic():
            used = APIRequestLog.objects.filter(
                requested_at__date__gte=month_start,
                requested_at__date__lt=month_end,
            ).count()
            allowed = _effective_quota()
            if used >= allowed:
                raise TrackingError(
                    "The monthly RailRadar request safety limit has been reached.",
                    status_code=429,
                    code="monthly_quota_safety_limit",
                )
            return APIRequestLog.objects.create(
                endpoint="GET /v1/trains/{number}/live",
                train_number=train_number,
            )
    finally:
        if cache.get(lock_key) == token:
            cache.delete(lock_key)


def _finish_log(log, *, result, status_code=None, duration_ms=None, headers=None, error_code="", trace_id=""):
    headers = headers or {}
    log.result = result
    log.http_status = status_code
    log.response_time_ms = duration_ms
    log.remaining_month = _parse_int_header(headers, "X-RateLimit-Remaining-Month")
    log.remaining_minute = _parse_int_header(headers, "X-RateLimit-Remaining-Min")
    log.provider_error_code = error_code[:80]
    log.provider_trace_id = trace_id[:100]
    log.completed_at = timezone.now()
    log.save(
        update_fields=(
            "result", "http_status", "response_time_ms", "remaining_month",
            "remaining_minute", "provider_error_code", "provider_trace_id", "completed_at",
        )
    )


def _parse_int_header(headers, name):
    try:
        value = headers.get(name)
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _parse_provider_body(body):
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}


def _provider_request(train_number, journey_date, log):
    endpoint = f"{settings.RAILRADAR_BASE_URL.rstrip('/')}/v1/trains/{quote(train_number, safe='')}/live"
    if journey_date:
        endpoint += f"?date={journey_date.isoformat()}"
    request = Request(
        endpoint,
        headers={
            "Authorization": f"Bearer {settings.RAILRADAR_API_KEY}",
            "Accept": "application/json",
            "User-Agent": "RailPulse/0.1",
        },
        method="GET",
    )
    started = time.monotonic()
    try:
        with urlopen(request, timeout=8) as response:
            body = response.read()
            headers = response.headers
            status_code = response.status
    except HTTPError as exc:
        body = exc.read()
        headers = exc.headers or {}
        status_code = exc.code
    except (TimeoutError, URLError) as exc:
        duration_ms = round((time.monotonic() - started) * 1000)
        reason = getattr(exc, "reason", None)
        timed_out = isinstance(exc, TimeoutError) or isinstance(reason, TimeoutError)
        _finish_log(
            log,
            result=APIRequestLog.Result.ERROR,
            status_code=504 if timed_out else None,
            duration_ms=duration_ms,
            error_code="UPSTREAM_TIMEOUT" if timed_out else "UPSTREAM_CONNECTION_ERROR",
        )
        raise TrackingError(
            "RailRadar did not respond in time." if timed_out else "Could not connect to RailRadar.",
            status_code=504 if timed_out else 502,
            code="railradar_timeout" if timed_out else "railradar_connection_error",
        ) from exc

    duration_ms = round((time.monotonic() - started) * 1000)
    payload = _parse_provider_body(body)
    payload = payload if isinstance(payload, dict) else {}
    meta = payload.get("meta")
    meta = meta if isinstance(meta, dict) else {}
    provider_error = payload.get("error") if isinstance(payload, dict) else {}
    provider_error = provider_error if isinstance(provider_error, dict) else {}
    provider_error_code = str(provider_error.get("code") or "")
    succeeded = 200 <= status_code < 300 and payload.get("success") is not False
    _finish_log(
        log,
        result=APIRequestLog.Result.SUCCESS if succeeded else APIRequestLog.Result.ERROR,
        status_code=status_code,
        duration_ms=duration_ms,
        headers=headers,
        error_code=provider_error_code,
        trace_id=str(meta.get("traceId") or ""),
    )
    if not succeeded:
        safe_status = status_code if status_code in (400, 401, 403, 404, 422, 429, 500, 502, 503) else 502
        raise TrackingError(
            provider_error.get("message") or "RailRadar could not provide live status for this train.",
            status_code=safe_status,
            code=provider_error_code or "railradar_request_failed",
        )
    data = payload.get("data")
    if not isinstance(data, dict):
        raise TrackingError(
            "RailRadar returned an unexpected live status response.",
            status_code=502,
            code="railradar_invalid_response",
        )
    return data, headers


def _as_datetime(value):
    if not value:
        return None
    parsed = parse_datetime(value) if isinstance(value, str) else None
    if parsed and timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _number(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _derive_prediction(data):
    """Use the trained model only when live data contains matching point-in-time inputs."""
    location = data.get("currentLocation") or {}
    route = data.get("route") or []
    train_info = data.get("train") or {}
    run_date = data.get("startDate")
    try:
        location_sequence = int(location["sequence"])
        journey_weekday = date.fromisoformat(run_date).weekday()
    except (KeyError, TypeError, ValueError):
        return {"available": False, "reason": "insufficient_live_schedule_data"}
    if not isinstance(route, list):
        return {"available": False, "reason": "insufficient_live_schedule_data"}
    valid_route = [stop for stop in route if isinstance(stop, dict) and isinstance(stop.get("sequence"), int)]
    current_candidates = [
        stop for stop in valid_route
        if stop["sequence"] <= location_sequence
        and stop.get("delayDeparture") is not None
        and stop.get("scheduledDeparture")
    ]
    if not current_candidates:
        return {"available": False, "reason": "insufficient_live_departure_data"}
    current_stop = max(current_candidates, key=lambda stop: stop["sequence"])
    next_stop = next(
        (stop for stop in valid_route if stop["sequence"] == current_stop["sequence"] + 1),
        None,
    )
    if next_stop is None or next_stop["sequence"] <= location_sequence or not next_stop.get("scheduledArrival"):
        return {"available": False, "reason": "next_station_not_ahead"}
    departure = _as_datetime(current_stop.get("scheduledDeparture"))
    arrival = _as_datetime(next_stop.get("scheduledArrival"))
    if departure is None or arrival is None:
        return {"available": False, "reason": "insufficient_live_schedule_data"}
    segment_minutes = (arrival - departure).total_seconds() / 60
    if not 0 < segment_minutes <= 24 * 60:
        return {"available": False, "reason": "invalid_live_schedule_segment"}
    try:
        prediction = predict_next_station_delay(
            {
                "train_category": train_info.get("category") or "UNKNOWN",
                "current_departure_delay_min": float(current_stop["delayDeparture"]),
                "scheduled_segment_minutes": segment_minutes,
                "next_scheduled_hour": arrival.hour,
                "day_of_week": journey_weekday,
            }
        )
    except ModelUnavailableError:
        return {"available": False, "reason": "eta_model_unavailable"}
    return {"available": True, **prediction}


def _serialize_observation(observation, *, prediction=None, cache_hit=False, usage=None):
    normalized = observation.normalized_payload
    metadata = normalized.get("metadata", {})
    prediction = prediction if prediction is not None else metadata.get("prediction")
    delay_recovery = None
    if (
        normalized.get("delay_minutes") is not None
        and isinstance(prediction, dict)
        and prediction.get("available")
        and prediction.get("predicted_arrival_delay_min") is not None
    ):
        recovery_minutes = round(
            float(normalized["delay_minutes"])
            - float(prediction["predicted_arrival_delay_min"]),
            1,
        )
        delay_recovery = {
            "minutes": recovery_minutes,
            "direction": "recovery" if recovery_minutes > 0 else "additional_delay" if recovery_minutes < 0 else "unchanged",
        }
    return {
        "source": "LIVE",
        "train_number": normalized["train_number"],
        "journey_date": normalized["journey_date"],
        "station": normalized["station"],
        "observed_at": normalized["observed_at"],
        "delay_minutes": normalized["delay_minutes"],
        "status": metadata.get("status"),
        "is_live": metadata.get("is_live"),
        "tracking_mode": metadata.get("tracking_mode"),
        "current_location": metadata.get("current_location"),
        "next_station": metadata.get("next_station"),
        "exceptions": metadata.get("exceptions", []),
        "route": metadata.get("route", []),
        "fetched_at": observation.fetched_at.isoformat(),
        "served_from_cache": cache_hit,
        "prediction": prediction,
        "delay_recovery": delay_recovery,
        "api_usage": usage,
    }


def _usage_summary():
    month_start, month_end = _month_bounds()
    used = APIRequestLog.objects.filter(
        requested_at__date__gte=month_start,
        requested_at__date__lt=month_end,
    ).count()
    limit = _effective_quota()
    return {"used": used, "safety_limit": limit, "remaining": max(limit - used, 0)}


def _save_observation(train_number, requested_date, data):
    journey_date = data.get("startDate")
    try:
        journey_date = date.fromisoformat(journey_date) if journey_date else requested_date
    except (TypeError, ValueError):
        journey_date = requested_date
    journey_date = journey_date or timezone.localdate()
    location = data.get("currentLocation") or {}
    next_halt = data.get("nextHalt") or {}
    train_data = data.get("train") or {}
    provider_updated_at = _as_datetime(data.get("lastUpdatedAt"))
    prediction = _derive_prediction(data)
    train_number_value = data.get("trainNumber") or train_number
    current_location = {
        "station_code": location.get("stationCode", ""),
        "station_name": location.get("stationName", ""),
        "status": location.get("status", ""),
        "latitude": _number(location.get("latitude", location.get("lat"))),
        "longitude": _number(location.get("longitude", location.get("lng"))),
        "distance_from_origin_km": _number(location.get("distanceFromOriginKm")),
        "speed_kmh": _number(location.get("speedKmh")),
    }
    next_station = {
        "code": next_halt.get("stationCode", ""),
        "name": next_halt.get("stationName", ""),
    }
    normalized = {
        "source": "LIVE",
        "train_number": train_number_value,
        "journey_date": journey_date.isoformat(),
        "observed_at": provider_updated_at.isoformat() if provider_updated_at else None,
        "delay_minutes": data.get("delayMinutes"),
        "station": {
            "code": current_location["station_code"],
            "name": current_location["station_name"],
        },
        "metadata": {
            "train_name": data.get("trainName") or train_data.get("name") or "",
            "status": data.get("status") or "unknown",
            "is_live": bool(data.get("isLive")),
            "tracking_mode": data.get("trackingMode") or "unknown",
            "current_location": current_location,
            "next_station": next_station,
            "exceptions": data.get("exceptions") or [],
            "route": data.get("route") or [],
            "prediction": prediction,
        },
    }
    train = Train.objects.filter(train_number=normalized["train_number"]).first()
    observation = LiveTrainObservation.objects.create(
        train=train,
        train_number=normalized["train_number"],
        journey_date=journey_date,
        provider_updated_at=provider_updated_at,
        status=normalized["metadata"]["status"],
        is_live=normalized["metadata"]["is_live"],
        delay_minutes=normalized["delay_minutes"],
        current_station_code=current_location["station_code"],
        current_station_name=current_location["station_name"],
        next_station_code=next_station["code"],
        next_station_name=next_station["name"],
        latitude=current_location["latitude"],
        longitude=current_location["longitude"],
        speed_kmh=current_location["speed_kmh"],
        normalized_payload=normalized,
        provider_payload=data,
    )
    return observation


def get_live_train_status(train_number, journey_date=None):
    if not settings.RAILRADAR_API_KEY:
        raise TrackingError(
            "RailRadar is not configured. Set RAILRADAR_API_KEY in the backend environment.",
            status_code=503,
            code="railradar_not_configured",
        )
    requested_date = journey_date or timezone.localdate()
    date_key = journey_date.isoformat() if journey_date else "auto"
    cache_key = f"railpulse:live:{train_number}:{date_key}"
    cached = cache.get(cache_key)
    if cached is not None:
        return {**cached, "source": "LIVE", "served_from_cache": True}

    request_lock = f"railpulse:live-lock:{train_number}:{date_key}"
    lock_token = secrets.token_hex(16)
    if not cache.add(request_lock, lock_token, timeout=15):
        for _ in range(15):
            time.sleep(0.1)
            cached = cache.get(cache_key)
            if cached is not None:
                return {**cached, "source": "LIVE", "served_from_cache": True}
        raise TrackingError(
            "A live refresh for this train is already in progress. Please retry shortly.",
            status_code=503,
            code="refresh_in_progress",
        )

    try:
        # A request may have completed between the initial read and lock acquisition.
        cached = cache.get(cache_key)
        if cached is not None:
            return {**cached, "source": "LIVE", "served_from_cache": True}
        log = _reserve_api_log(train_number)
        data, headers = _provider_request(train_number, journey_date, log)
        observation = _save_observation(train_number, journey_date, data)
        response = _serialize_observation(
            observation,
            usage=_usage_summary(),
        )
        response["api_usage"] = {
            **(response.get("api_usage") or {}),
            "provider_remaining_month": _parse_int_header(headers, "X-RateLimit-Remaining-Month"),
            "provider_remaining_minute": _parse_int_header(headers, "X-RateLimit-Remaining-Min"),
        }
        cache.set(cache_key, response, timeout=settings.RAILRADAR_CACHE_SECONDS)
        return response
    finally:
        if cache.get(request_lock) == lock_token:
            cache.delete(request_lock)
