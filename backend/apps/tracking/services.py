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

from apps.predictions.models import ETAPrediction
from apps.predictions.services import (
    ModelUnavailableError,
    build_delay_recovery,
    predict_next_station_delay,
    record_eta_prediction,
)
from apps.trains.models import Route, RouteStation, ScheduleStop, Station, Train, TrainSchedule
from apps.trains.station_coords import STATION_COORDS

from .models import APIRequestLog, ActiveTrackingSession, LiveTrainObservation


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
    """Use the trained model when live data contains valid current & next-station schedule inputs."""
    location = data.get("currentLocation") or {}
    next_halt = data.get("nextHalt") or {}
    route = data.get("route") or []
    train_info = data.get("train") or {}
    run_date = data.get("startDate")
    try:
        location_sequence = int(location["sequence"])
        journey_weekday = date.fromisoformat(run_date).weekday() if run_date else timezone.localdate().weekday()
    except (KeyError, TypeError, ValueError):
        return {"available": False, "reason": "insufficient_live_schedule_data"}
    if not isinstance(route, list):
        return {"available": False, "reason": "insufficient_live_schedule_data"}
    valid_route = sorted(
        [stop for stop in route if isinstance(stop, dict) and isinstance(stop.get("sequence"), int)],
        key=lambda stop: stop["sequence"],
    )
    current_candidates = [
        stop for stop in valid_route
        if stop["sequence"] <= location_sequence
        and (stop.get("scheduledDeparture") or stop.get("scheduledArrival"))
    ]
    if not current_candidates:
        return {"available": False, "reason": "insufficient_live_departure_data"}
    current_stop = current_candidates[-1]

    current_delay = current_stop.get("delayDeparture")
    if current_delay is None:
        current_delay = location.get("delayMinutes")
    if current_delay is None:
        current_delay = data.get("delayMinutes")
    if current_delay is None:
        return {"available": False, "reason": "insufficient_live_departure_data"}

    next_halt_seq = next_halt.get("sequence")
    next_stop = None
    if isinstance(next_halt_seq, int) and next_halt_seq > location_sequence:
        next_stop = next(
            (stop for stop in valid_route if stop["sequence"] == next_halt_seq and stop.get("scheduledArrival")),
            None,
        )
    if next_stop is None:
        next_stop = next(
            (stop for stop in valid_route if stop["sequence"] > location_sequence and stop.get("scheduledArrival")),
            None,
        )
    if next_stop is None:
        return {"available": False, "reason": "next_station_not_ahead"}

    departure = _as_datetime(current_stop.get("scheduledDeparture") or current_stop.get("scheduledArrival"))
    arrival = _as_datetime(next_stop.get("scheduledArrival"))
    if departure is None or arrival is None:
        return {"available": False, "reason": "insufficient_live_schedule_data"}
    segment_minutes = (arrival - departure).total_seconds() / 60
    if not 0 < segment_minutes <= 24 * 60:
        return {"available": False, "reason": "invalid_live_schedule_segment"}
    try:
        features = {
            "train_category": train_info.get("category") or "UNKNOWN",
            "current_departure_delay_min": float(current_delay),
            "scheduled_segment_minutes": segment_minutes,
            "next_scheduled_hour": arrival.hour,
            "day_of_week": journey_weekday,
        }
        prediction = predict_next_station_delay(features)
    except ModelUnavailableError:
        return {"available": False, "reason": "eta_model_unavailable"}
    predicted_arrival_time = (arrival + timedelta(minutes=prediction["predicted_arrival_delay_min"])).isoformat()
    ci = prediction.get("confidence_interval")
    eta_range = None
    if ci:
        eta_range = {
            "earliest": (arrival + timedelta(minutes=ci["lower_delay_min"])).isoformat(),
            "latest": (arrival + timedelta(minutes=ci["upper_delay_min"])).isoformat(),
        }
    return {
        "available": True,
        **prediction,
        "next_station_code": next_stop.get("stationCode", ""),
        "next_station_name": next_stop.get("stationName", ""),
        "scheduled_arrival_time": arrival.isoformat(),
        "predicted_arrival_time": predicted_arrival_time,
        "eta_range": eta_range,
        "_input_features": features,
    }


def _build_live_delay_propagation(data, prediction):
    """Build station-wise observed vs predicted delay propagation along the live route."""
    route = data.get("route") or []
    location = data.get("currentLocation") or {}
    train_info = data.get("train") or {}
    run_date = data.get("startDate")
    if not isinstance(route, list) or not route:
        return []

    try:
        location_sequence = int(location["sequence"])
    except (KeyError, TypeError, ValueError):
        location_sequence = None

    try:
        journey_weekday = date.fromisoformat(run_date).weekday() if run_date else timezone.localdate().weekday()
    except (TypeError, ValueError):
        journey_weekday = timezone.localdate().weekday()

    station_codes = [s.get("stationCode") for s in route if isinstance(s, dict) and s.get("stationCode")]
    station_coords = {
        st.code: (float(st.latitude), float(st.longitude))
        for st in Station.objects.filter(code__in=station_codes, latitude__isnull=False, longitude__isnull=False)
    }

    valid_route = sorted(
        [s for s in route if isinstance(s, dict) and isinstance(s.get("sequence"), int)],
        key=lambda s: s["sequence"],
    )
    if not valid_route:
        return []

    running_delay = _number(data.get("delayMinutes"))
    prev_dep_time = None
    propagation = []
    category = train_info.get("category") or "UNKNOWN"
    upcoming_steps = 0

    for stop in valid_route:
        seq = stop["sequence"]
        code = (stop.get("stationCode") or "").strip().upper()
        name = stop.get("stationName") or ""
        sched_arr = _as_datetime(stop.get("scheduledArrival"))
        sched_dep = _as_datetime(stop.get("scheduledDeparture")) or sched_arr
        coords = station_coords.get(code) or STATION_COORDS.get(code)
        lat = _number(stop.get("latitude", stop.get("lat"))) or (coords[0] if coords else None)
        lng = _number(stop.get("longitude", stop.get("lng"))) or (coords[1] if coords else None)

        if location_sequence is None or seq <= location_sequence:
            status = "CURRENT" if location_sequence is not None and seq == location_sequence else "PASSED"
            observed = stop.get("delayArrival") if stop.get("delayArrival") is not None else stop.get("delayDeparture")
            observed_val = float(observed) if observed is not None else None
            if stop.get("delayDeparture") is not None:
                running_delay = float(stop["delayDeparture"])
            elif observed_val is not None:
                running_delay = observed_val
            prev_dep_time = sched_dep
            propagation.append(
                {
                    "sequence": seq,
                    "station_code": code,
                    "station_name": name,
                    "status": status,
                    "is_halt": bool(stop.get("isHalt", True)),
                    "actual_delay_min": observed_val,
                    "predicted_delay_min": None,
                    "lower_delay_min": None,
                    "upper_delay_min": None,
                    "scheduled_arrival": sched_arr.isoformat() if sched_arr else None,
                    "predicted_arrival": None,
                    "latitude": lat,
                    "longitude": lng,
                }
            )
            continue

        # Upcoming station: chain predictions for up to 15 upcoming stops for fast response.
        upcoming_steps += 1
        pred_delay = None
        lower_delay = None
        upper_delay = None
        pred_arr_iso = None
        if (
            prediction
            and prediction.get("available")
            and prediction.get("next_station_code") == code
        ):
            pred_delay = prediction["predicted_arrival_delay_min"]
            ci = prediction.get("confidence_interval") or {}
            lower_delay = ci.get("lower_delay_min")
            upper_delay = ci.get("upper_delay_min")
            running_delay = pred_delay
        elif upcoming_steps <= 15 and running_delay is not None and prev_dep_time is not None and sched_arr is not None:
            seg_min = (sched_arr - prev_dep_time).total_seconds() / 60
            if 0 < seg_min <= 24 * 60:
                try:
                    step_pred = predict_next_station_delay(
                        {
                            "train_category": category,
                            "current_departure_delay_min": float(running_delay),
                            "scheduled_segment_minutes": seg_min,
                            "next_scheduled_hour": sched_arr.hour,
                            "day_of_week": journey_weekday,
                        }
                    )
                    pred_delay = step_pred["predicted_arrival_delay_min"]
                    ci = step_pred.get("confidence_interval") or {}
                    lower_delay = ci.get("lower_delay_min")
                    upper_delay = ci.get("upper_delay_min")
                    running_delay = pred_delay
                except ModelUnavailableError:
                    pass

        if pred_delay is not None and sched_arr is not None:
            pred_arr_iso = (sched_arr + timedelta(minutes=pred_delay)).isoformat()
        prev_dep_time = sched_dep

        propagation.append(
            {
                "sequence": seq,
                "station_code": code,
                "station_name": name,
                "status": "UPCOMING",
                "is_halt": bool(stop.get("isHalt", True)),
                "actual_delay_min": None,
                "predicted_delay_min": pred_delay,
                "lower_delay_min": lower_delay,
                "upper_delay_min": upper_delay,
                "scheduled_arrival": sched_arr.isoformat() if sched_arr else None,
                "predicted_arrival": pred_arr_iso,
                "latitude": lat,
                "longitude": lng,
            }
        )

    return propagation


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
        delay_recovery = build_delay_recovery(
            normalized["delay_minutes"],
            prediction["predicted_arrival_delay_min"],
        )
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
        "delay_propagation": metadata.get("delay_propagation", []),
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


def _upsert_railway_records_from_railradar(train_number_value, data, journey_date):
    """Automatically save/update Train, Station, Route, and Schedule records from RailRadar."""
    train_data = data.get("train") or {}
    train_name = (
        data.get("trainName")
        or train_data.get("name")
        or f"Train {train_number_value}"
    )[:120]
    category = (train_data.get("category") or "")[:40]

    with transaction.atomic():
        train, _ = Train.objects.update_or_create(
            train_number=train_number_value[:10],
            defaults={
                "name": train_name,
                "category": category,
                "is_active": True,
            },
        )

        route_list = data.get("route") or []
        valid_stops = sorted(
            [
                s for s in route_list
                if isinstance(s, dict) and s.get("stationCode") and isinstance(s.get("sequence"), int)
            ],
            key=lambda s: s["sequence"],
        )
        if len(valid_stops) < 2:
            return train

        codes = []
        seen_codes = set()
        for stop in valid_stops:
            code = str(stop["stationCode"]).strip().upper()[:10]
            if code and code not in seen_codes:
                seen_codes.add(code)
                codes.append(code)

        existing_stations = {st.code: st for st in Station.objects.filter(code__in=codes)}
        stations_to_create = []
        for stop in valid_stops:
            code = str(stop["stationCode"]).strip().upper()[:10]
            if not code or code in existing_stations:
                continue
            coords = STATION_COORDS.get(code)
            lat = _number(stop.get("latitude", stop.get("lat"))) or (coords[0] if coords else None)
            lng = _number(stop.get("longitude", stop.get("lng"))) or (coords[1] if coords else None)
            st = Station(
                code=code,
                name=(stop.get("stationName") or code)[:120],
                latitude=round(lat, 6) if lat is not None and -90 <= lat <= 90 else None,
                longitude=round(lng, 6) if lng is not None and -180 <= lng <= 180 else None,
            )
            stations_to_create.append(st)
            existing_stations[code] = st

        if stations_to_create:
            Station.objects.bulk_create(stations_to_create, ignore_conflicts=True)
            existing_stations = {st.code: st for st in Station.objects.filter(code__in=codes)}

        stations_by_code = existing_stations
        ordered_stops = [
            s for s in valid_stops
            if str(s["stationCode"]).strip().upper()[:10] in stations_by_code
        ]
        if len(ordered_stops) < 2:
            return train

        origin = stations_by_code[str(ordered_stops[0]["stationCode"]).strip().upper()[:10]]
        destination = stations_by_code[str(ordered_stops[-1]["stationCode"]).strip().upper()[:10]]
        route_name = f"{origin.code} -> {destination.code} ({train.train_number})"[:150]
        route, _ = Route.objects.get_or_create(
            name=route_name,
            origin=origin,
            destination=destination,
            defaults={"is_active": True},
        )

        schedule, _ = TrainSchedule.objects.get_or_create(
            train=train,
            route=route,
            defaults={"is_active": True},
        )

        if not route.route_stations.exists():
            route_stations_to_create = []
            stop_meta = []
            seen_station_ids = set()
            prev_dist = None
            seq_idx = 1
            for stop in ordered_stops:
                code = str(stop["stationCode"]).strip().upper()[:10]
                station_obj = stations_by_code[code]
                if station_obj.id in seen_station_ids:
                    continue
                seen_station_ids.add(station_obj.id)
                dist = _number(stop.get("distanceFromOriginKm"))
                seg_dist = None
                if dist is not None and prev_dist is not None and dist >= prev_dist:
                    seg_dist = round(dist - prev_dist, 2)
                if dist is not None:
                    prev_dist = dist

                route_stations_to_create.append(
                    RouteStation(
                        route=route,
                        station=station_obj,
                        sequence=seq_idx,
                        distance_from_previous_km=seg_dist,
                    )
                )
                stop_meta.append(stop)
                seq_idx += 1

            created_rs = RouteStation.objects.bulk_create(route_stations_to_create)
            schedule_stops_to_create = []
            for rs, stop in zip(created_rs, stop_meta):
                sched_arr_dt = _as_datetime(stop.get("scheduledArrival"))
                sched_dep_dt = _as_datetime(stop.get("scheduledDeparture"))
                arr_offset = max(0, (sched_arr_dt.date() - journey_date).days) if sched_arr_dt else 0
                dep_offset = max(0, (sched_dep_dt.date() - journey_date).days) if sched_dep_dt else 0
                schedule_stops_to_create.append(
                    ScheduleStop(
                        schedule=schedule,
                        route_station=rs,
                        scheduled_arrival=sched_arr_dt.time() if sched_arr_dt else None,
                        scheduled_departure=sched_dep_dt.time() if sched_dep_dt else None,
                        arrival_day_offset=arr_offset,
                        departure_day_offset=dep_offset,
                        is_stop=True,
                    )
                )
            ScheduleStop.objects.bulk_create(schedule_stops_to_create, ignore_conflicts=True)
        return train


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
    raw_prediction = _derive_prediction(data)
    input_features = raw_prediction.pop("_input_features", None) if isinstance(raw_prediction, dict) else None
    delay_propagation = _build_live_delay_propagation(data, raw_prediction)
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
            "delay_propagation": delay_propagation,
            "prediction": raw_prediction,
        },
    }
    train = _upsert_railway_records_from_railradar(normalized["train_number"], data, journey_date)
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
    if isinstance(raw_prediction, dict) and raw_prediction.get("available"):
        record_eta_prediction(
            train=train,
            train_number=normalized["train_number"],
            station_code=raw_prediction.get("next_station_code") or next_station["code"],
            station_name=raw_prediction.get("next_station_name") or next_station["name"],
            source=ETAPrediction.Source.LIVE,
            prediction=raw_prediction,
            input_features=input_features,
            predicted_arrival_time=_as_datetime(raw_prediction.get("predicted_arrival_time")),
        )
    return observation


def touch_active_tracking(train_number, journey_date=None):
    ActiveTrackingSession.objects.update_or_create(
        train_number=train_number,
        journey_date=journey_date,
        defaults={"is_active": True},
    )


def stop_active_tracking(train_number, journey_date=None):
    ActiveTrackingSession.objects.filter(
        train_number=train_number,
        journey_date=journey_date,
    ).update(is_active=False)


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
