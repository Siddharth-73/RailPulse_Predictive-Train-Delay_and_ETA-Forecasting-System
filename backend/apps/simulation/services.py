from datetime import datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.predictions.models import ETAPrediction
from apps.predictions.services import (
    ModelUnavailableError,
    build_delay_recovery,
    predict_next_station_delay,
    record_eta_prediction,
)
from apps.trains.models import Train, TrainSchedule
from apps.trains.services import seed_trains_from_parquet
from apps.trains.station_coords import STATION_COORDS

from .models import SimulationEvent, SimulationObservation, SimulationSession, SimulationState


PLAYBACK_SPEEDS = (1, 2, 5)
TRAIN_SPEED_MULTIPLIERS = (
    Decimal("0.50"),
    Decimal("0.75"),
    Decimal("1.00"),
    Decimal("1.25"),
    Decimal("1.50"),
    Decimal("2.00"),
)


def _time_on_journey(clock_time, day_offset):
    if clock_time is None:
        return None
    return day_offset * 86400 + clock_time.hour * 3600 + clock_time.minute * 60 + clock_time.second


def build_schedule_snapshot(schedule):
    schedule_stops = list(
        schedule.stops.select_related("route_station__station", "route_station__route")
        .order_by("route_station__sequence")
    )
    if len(schedule_stops) < 2:
        raise ValueError("This schedule needs at least two scheduled station stops to start a simulation.")

    first = schedule_stops[0]
    if first.route_station.route_id != schedule.route_id:
        raise ValueError("Every scheduled stop must belong to the schedule's route.")
    if first.scheduled_departure is None:
        raise ValueError("Add a scheduled departure time at the route's first station before simulating it.")

    start_seconds = _time_on_journey(first.scheduled_departure, first.departure_day_offset)
    snapshot_stops = []
    last_target_seconds = -1

    for index, schedule_stop in enumerate(schedule_stops):
        if schedule_stop.route_station.route_id != schedule.route_id:
            raise ValueError("Every scheduled stop must belong to the schedule's route.")

        if index == 0:
            target_seconds = 0
        else:
            event_time = schedule_stop.scheduled_arrival or schedule_stop.scheduled_departure
            event_day = (
                schedule_stop.arrival_day_offset
                if schedule_stop.scheduled_arrival
                else schedule_stop.departure_day_offset
            )
            absolute_seconds = _time_on_journey(event_time, event_day)
            if absolute_seconds is None:
                raise ValueError(
                    f"Add an arrival or departure time for {schedule_stop.route_station.station.name}."
                )
            target_seconds = absolute_seconds - start_seconds
            if target_seconds < last_target_seconds:
                # Handle schedules that cross midnight without an incremented day_offset.
                while target_seconds < last_target_seconds:
                    target_seconds += 86400
            if target_seconds <= last_target_seconds:
                target_seconds = last_target_seconds + 30
        last_target_seconds = target_seconds

        route_station = schedule_stop.route_station
        station = route_station.station
        snapshot_stops.append(
            {
                "sequence": route_station.sequence,
                "schedule_stop_id": schedule_stop.id,
                "station_id": station.id,
                "station_code": station.code,
                "station_name": station.name,
                "target_elapsed_seconds": target_seconds,
                "scheduled_arrival": schedule_stop.scheduled_arrival.isoformat()
                if schedule_stop.scheduled_arrival
                else None,
                "scheduled_departure": schedule_stop.scheduled_departure.isoformat()
                if schedule_stop.scheduled_departure
                else None,
                "arrival_day_offset": schedule_stop.arrival_day_offset,
                "departure_day_offset": schedule_stop.departure_day_offset,
                "is_stop": schedule_stop.is_stop,
                "latitude": float(station.latitude) if station.latitude is not None else None,
                "longitude": float(station.longitude) if station.longitude is not None else None,
            }
        )

    today = timezone.localdate()
    start_date = today + timedelta(days=first.departure_day_offset)
    start_clock = datetime.combine(start_date, first.scheduled_departure)
    start_clock = timezone.make_aware(start_clock, timezone.get_current_timezone())

    return {
        "train": {
            "number": schedule.train.train_number,
            "name": schedule.train.name,
            "category": schedule.train.category or "UNKNOWN",
        },
        "route": {
            "name": schedule.route.name,
            "origin_code": schedule.route.origin.code,
            "origin_name": schedule.route.origin.name,
            "destination_code": schedule.route.destination.code,
            "destination_name": schedule.route.destination.name,
        },
        "operating_days": schedule.operating_days,
        "start_clock": start_clock.isoformat(),
        "stops": snapshot_stops,
    }


def _record_event(session, event_type, details=None, occurred_at=None):
    return SimulationEvent.objects.create(
        session=session,
        event_type=event_type,
        details=details or {},
        occurred_at=occurred_at or timezone.now(),
    )


def _record_observation(session, state, stop_index):
    stop = session.schedule_snapshot["stops"][stop_index]
    observation, created = SimulationObservation.objects.get_or_create(
        session=session,
        schedule_stop_id=stop["schedule_stop_id"],
        defaults={
            "station_code": stop["station_code"],
            "station_name": stop["station_name"],
            "observed_at": state.simulation_time,
            "delay_minutes": state.current_delay_minutes,
            "metadata": {
                "source": "SIMULATION",
                "train_speed_multiplier": str(session.train_speed_multiplier),
                "playback_speed": session.playback_speed,
            },
        },
    )
    if created and stop_index > 0:
        _record_event(
            session,
            SimulationEvent.EventType.ARRIVAL,
            {
                "station_code": stop["station_code"],
                "station_name": stop["station_name"],
                "observation_id": observation.id,
                "source": "SIMULATION",
            },
            occurred_at=state.simulation_time,
        )
    if created:
        _record_simulation_prediction(session, state, stop_index)
    return observation


def _derive_simulation_prediction(session, state, from_index, current_delay_min):
    stops = session.schedule_snapshot["stops"]
    if from_index + 1 >= len(stops):
        return {"available": False, "reason": "journey_complete"}
    current_stop = stops[from_index]
    next_stop = stops[from_index + 1]
    segment_minutes = (next_stop["target_elapsed_seconds"] - current_stop["target_elapsed_seconds"]) / 60.0
    if not 0 < segment_minutes <= 24 * 60:
        return {"available": False, "reason": "invalid_segment_duration"}
    scheduled_arrival = state.simulation_start_time + timedelta(seconds=next_stop["target_elapsed_seconds"])
    features = {
        "train_category": session.schedule_snapshot["train"].get("category") or "UNKNOWN",
        "current_departure_delay_min": float(current_delay_min),
        "scheduled_segment_minutes": segment_minutes,
        "next_scheduled_hour": scheduled_arrival.hour,
        "day_of_week": state.simulation_start_time.weekday(),
    }
    try:
        pred = predict_next_station_delay(features)
    except ModelUnavailableError:
        return {"available": False, "reason": "eta_model_unavailable"}
    predicted_arrival = scheduled_arrival + timedelta(minutes=pred["predicted_arrival_delay_min"])
    ci = pred.get("confidence_interval")
    eta_range = None
    if ci:
        eta_range = {
            "earliest": (scheduled_arrival + timedelta(minutes=ci["lower_delay_min"])).isoformat(),
            "latest": (scheduled_arrival + timedelta(minutes=ci["upper_delay_min"])).isoformat(),
        }
    return {
        "available": True,
        **pred,
        "next_station_code": next_stop["station_code"],
        "next_station_name": next_stop["station_name"],
        "scheduled_arrival_time": scheduled_arrival.isoformat(),
        "predicted_arrival_time": predicted_arrival.isoformat(),
        "eta_range": eta_range,
        "_input_features": features,
    }


def _record_simulation_prediction(session, state, stop_index):
    pred = _derive_simulation_prediction(session, state, stop_index, state.current_delay_minutes)
    if not pred.get("available"):
        return
    features = pred.pop("_input_features", {})
    record_eta_prediction(
        train=session.schedule.train,
        train_number=session.schedule_snapshot["train"]["number"],
        station_code=pred["next_station_code"],
        station_name=pred["next_station_name"],
        source=ETAPrediction.Source.SIMULATION,
        prediction=pred,
        input_features=features,
        predicted_arrival_time=datetime.fromisoformat(pred["predicted_arrival_time"]),
        simulation_session=session,
    )


@transaction.atomic
def start_simulation(schedule_id, user=None):
    try:
        schedule = (
            TrainSchedule.objects.select_related("train", "route", "route__origin", "route__destination")
            .get(pk=schedule_id, is_active=True, train__is_active=True, route__is_active=True)
        )
    except (TrainSchedule.DoesNotExist, ValueError, TypeError):
        raise ValueError("Choose an active train schedule.")

    snapshot = build_schedule_snapshot(schedule)
    start_time = datetime.fromisoformat(snapshot["start_clock"])
    session = SimulationSession.objects.create(
        schedule=schedule,
        user=user if getattr(user, "is_authenticated", False) else None,
        status=SimulationSession.Status.RUNNING,
        schedule_snapshot=snapshot,
    )
    state = SimulationState.objects.create(
        session=session,
        simulation_start_time=start_time,
        simulation_time=start_time,
        last_advanced_at=timezone.now(),
    )
    _record_observation(session, state, 0)
    _record_event(
        session,
        SimulationEvent.EventType.STARTED,
        {"train_number": snapshot["train"]["number"], "route_name": snapshot["route"]["name"]},
        occurred_at=state.simulation_time,
    )
    return session


@transaction.atomic
def advance_simulation(session, now=None):
    session = SimulationSession.objects.select_for_update().get(pk=session.pk)
    now = now or timezone.now()
    state = session.state
    elapsed_wall_seconds = max(0.0, (now - state.last_advanced_at).total_seconds())

    if session.status == SimulationSession.Status.RUNNING and elapsed_wall_seconds > 0:
        playback_seconds = elapsed_wall_seconds * session.playback_speed
        state.elapsed_simulated_seconds += Decimal(str(playback_seconds))
        state.simulation_time += timedelta(seconds=playback_seconds)

        moving_seconds = playback_seconds
        if state.is_halted:
            consumed_by_halt = min(moving_seconds, state.halt_remaining_seconds)
            state.halt_remaining_seconds = max(
                0,
                int(round(state.halt_remaining_seconds - consumed_by_halt)),
            )
            moving_seconds -= consumed_by_halt
            if state.halt_remaining_seconds == 0:
                state.is_halted = False
                _record_event(
                    session,
                    SimulationEvent.EventType.HALT_ENDED,
                    {"reason": "halt_duration_elapsed"},
                    occurred_at=state.simulation_time,
                )

        if moving_seconds > 0:
            route_progress = moving_seconds * float(session.train_speed_multiplier)
            state.route_progress_seconds += Decimal(str(route_progress))

        stops = session.schedule_snapshot["stops"]
        effective_progress = float(state.route_progress_seconds) - state.current_delay_minutes * 60
        while state.current_stop_index < len(stops) - 1:
            next_index = state.current_stop_index + 1
            if effective_progress < stops[next_index]["target_elapsed_seconds"]:
                break
            state.current_stop_index = next_index
            _record_observation(session, state, next_index)

        if state.current_stop_index >= len(stops) - 1:
            session.status = SimulationSession.Status.COMPLETED
            state.is_halted = False
            state.halt_remaining_seconds = 0
            _record_event(
                session,
                SimulationEvent.EventType.COMPLETED,
                {"station_code": stops[-1]["station_code"]},
                occurred_at=state.simulation_time,
            )

    state.last_advanced_at = now
    state.save()
    session.save(update_fields=("status", "updated_at"))
    return session


@transaction.atomic
def apply_simulation_action(session, action, data=None):
    session = SimulationSession.objects.select_for_update().get(pk=session.pk)
    data = data or {}
    if action not in ("reset", "advance") and session.status == SimulationSession.Status.COMPLETED:
        raise ValueError("This simulation is complete. Reset it before changing its controls.")

    state = session.state
    now = timezone.now()
    if action != "reset":
        advance_simulation(session, now=now)
        state.refresh_from_db()
        session.refresh_from_db()

    if action not in ("reset", "advance") and session.status == SimulationSession.Status.COMPLETED:
        return session

    if action == "advance":
        return session
    if action == "pause":
        if session.status == SimulationSession.Status.RUNNING:
            session.status = SimulationSession.Status.PAUSED
            _record_event(session, SimulationEvent.EventType.PAUSED, occurred_at=state.simulation_time)
    elif action == "resume":
        session.status = SimulationSession.Status.RUNNING
        state.last_advanced_at = now
        _record_event(session, SimulationEvent.EventType.RESUMED, occurred_at=state.simulation_time)
    elif action == "reset":
        start_time = datetime.fromisoformat(session.schedule_snapshot["start_clock"])
        session.status = SimulationSession.Status.PAUSED
        state.simulation_start_time = start_time
        state.simulation_time = start_time
        state.last_advanced_at = now
        state.elapsed_simulated_seconds = 0
        state.route_progress_seconds = 0
        state.current_stop_index = 0
        state.current_delay_minutes = 0
        state.is_halted = False
        state.halt_remaining_seconds = 0
        session.playback_speed = 1
        session.train_speed_multiplier = Decimal("1.00")
        session.observations.all().delete()
        _record_event(session, SimulationEvent.EventType.RESET, occurred_at=start_time)
        state.save()
        session.save(update_fields=("status", "playback_speed", "train_speed_multiplier", "updated_at"))
        _record_observation(session, state, 0)
        return session
    elif action == "playback_speed":
        try:
            speed = int(data.get("value"))
        except (TypeError, ValueError):
            raise ValueError("Playback speed must be 1, 2, or 5.")
        if speed not in PLAYBACK_SPEEDS:
            raise ValueError("Playback speed must be 1, 2, or 5.")
        session.playback_speed = speed
        _record_event(
            session,
            SimulationEvent.EventType.PLAYBACK_CHANGED,
            {"value": speed},
            occurred_at=state.simulation_time,
        )
    elif action == "train_speed":
        try:
            speed = Decimal(str(data.get("value")))
        except Exception:
            raise ValueError("Train speed multiplier must be one of 0.5, 0.75, 1, 1.25, 1.5, or 2.")
        if speed not in TRAIN_SPEED_MULTIPLIERS:
            raise ValueError("Train speed multiplier must be one of 0.5, 0.75, 1, 1.25, 1.5, or 2.")
        session.train_speed_multiplier = speed
        _record_event(
            session,
            SimulationEvent.EventType.SPEED_CHANGED,
            {"value": str(speed)},
            occurred_at=state.simulation_time,
        )
    elif action == "delay":
        try:
            delta = int(data.get("delta_minutes"))
        except (TypeError, ValueError):
            raise ValueError("Delay change must be a whole number of minutes.")
        if not -60 <= delta <= 60:
            raise ValueError("Change delay by between -60 and +60 minutes at a time.")
        old_delay = state.current_delay_minutes
        state.current_delay_minutes = min(360, max(0, old_delay + delta))
        _record_event(
            session,
            SimulationEvent.EventType.DELAY_CHANGED,
            {"previous_minutes": old_delay, "current_minutes": state.current_delay_minutes},
            occurred_at=state.simulation_time,
        )
    elif action == "halt":
        try:
            duration = int(data.get("duration_minutes"))
        except (TypeError, ValueError):
            raise ValueError("Halt duration must be a whole number of minutes.")
        if not 1 <= duration <= 180:
            raise ValueError("Halt duration must be between 1 and 180 minutes.")
        was_halted = state.is_halted
        prev_remaining_min = int(round(state.halt_remaining_seconds / 60)) if was_halted else 0
        state.is_halted = True
        state.halt_remaining_seconds = duration * 60
        delta_delay = duration - prev_remaining_min
        state.current_delay_minutes = min(360, max(0, state.current_delay_minutes + delta_delay))
        _record_event(
            session,
            SimulationEvent.EventType.HALT_STARTED,
            {
                "duration_minutes": duration,
                "updated_existing_halt": was_halted,
                "current_delay_minutes": state.current_delay_minutes,
            },
            occurred_at=state.simulation_time,
        )
    elif action == "end_halt":
        if state.is_halted:
            state.is_halted = False
            state.halt_remaining_seconds = 0
            _record_event(
                session,
                SimulationEvent.EventType.HALT_ENDED,
                {"reason": "ended_by_user"},
                occurred_at=state.simulation_time,
            )
    elif action == "next_station":
        next_index = state.current_stop_index + 1
        next_stop = session.schedule_snapshot["stops"][next_index]
        state.current_stop_index = next_index
        target_progress = next_stop["target_elapsed_seconds"] + state.current_delay_minutes * 60
        state.route_progress_seconds = Decimal(
            str(max(float(state.route_progress_seconds), target_progress))
        )
        state.is_halted = False
        state.halt_remaining_seconds = 0
        _record_observation(session, state, next_index)
        _record_event(
            session,
            SimulationEvent.EventType.MANUAL_ADVANCE,
            {"station_code": next_stop["station_code"]},
            occurred_at=state.simulation_time,
        )
        if next_index == len(session.schedule_snapshot["stops"]) - 1:
            session.status = SimulationSession.Status.COMPLETED
            _record_event(
                session,
                SimulationEvent.EventType.COMPLETED,
                {"station_code": next_stop["station_code"], "manual": True},
                occurred_at=state.simulation_time,
            )
    else:
        raise ValueError("Unknown simulation action.")

    state.last_advanced_at = now
    state.save()
    session.save(update_fields=("status", "playback_speed", "train_speed_multiplier", "updated_at"))
    return session


def simulation_payload(session):
    state = session.state
    stops = session.schedule_snapshot["stops"]
    current_index = min(state.current_stop_index, len(stops) - 1)
    current_stop = stops[current_index]
    next_stop = stops[current_index + 1] if current_index + 1 < len(stops) else None

    next_arrival_eta = None
    if next_stop:
        target_progress = next_stop["target_elapsed_seconds"] + state.current_delay_minutes * 60
        remaining_progress = max(0.0, target_progress - float(state.route_progress_seconds))
        remaining_clock_seconds = remaining_progress / float(session.train_speed_multiplier)
        if state.is_halted:
            remaining_clock_seconds += state.halt_remaining_seconds
        next_arrival_eta = (state.simulation_time + timedelta(seconds=remaining_clock_seconds)).isoformat()

    prediction = _derive_simulation_prediction(session, state, current_index, state.current_delay_minutes)
    if isinstance(prediction, dict):
        prediction.pop("_input_features", None)
    delay_recovery = None
    if prediction.get("available"):
        delay_recovery = build_delay_recovery(
            state.current_delay_minutes,
            prediction["predicted_arrival_delay_min"],
        )

    obs_by_stop = {
        obs.schedule_stop_id: obs
        for obs in session.observations.all()
        if obs.schedule_stop_id is not None
    }
    delay_propagation = []
    running_delay = float(state.current_delay_minutes)
    upcoming_steps = 0
    for index, stop in enumerate(stops):
        sched_arr = state.simulation_start_time + timedelta(seconds=stop["target_elapsed_seconds"])
        obs = obs_by_stop.get(stop["schedule_stop_id"])
        coords = STATION_COORDS.get((stop["station_code"] or "").strip().upper())
        lat = stop.get("latitude") if stop.get("latitude") is not None else (coords[0] if coords else None)
        lng = stop.get("longitude") if stop.get("longitude") is not None else (coords[1] if coords else None)
        if index <= current_index:
            status = "CURRENT" if index == current_index else "PASSED"
            actual_val = float(obs.delay_minutes) if obs else (float(state.current_delay_minutes) if index == current_index else None)
            delay_propagation.append(
                {
                    "sequence": stop["sequence"],
                    "station_code": stop["station_code"],
                    "station_name": stop["station_name"],
                    "status": status,
                    "is_halt": bool(stop.get("is_stop", True)),
                    "actual_delay_min": actual_val,
                    "predicted_delay_min": None,
                    "lower_delay_min": None,
                    "upper_delay_min": None,
                    "scheduled_arrival": sched_arr.isoformat(),
                    "predicted_arrival": None,
                    "latitude": lat,
                    "longitude": lng,
                }
            )
            continue

        upcoming_steps += 1
        pred_delay = None
        lower_delay = None
        upper_delay = None
        pred_arr_iso = None
        if upcoming_steps <= 15:
            step_pred = _derive_simulation_prediction(session, state, index - 1, running_delay)
            if step_pred.get("available"):
                pred_delay = step_pred["predicted_arrival_delay_min"]
                if upcoming_steps == 1:
                    ci = step_pred.get("confidence_interval") or {}
                    lower_delay = ci.get("lower_delay_min")
                    upper_delay = ci.get("upper_delay_min")
                pred_arr_iso = step_pred.get("predicted_arrival_time")
                running_delay = pred_delay
        delay_propagation.append(
            {
                "sequence": stop["sequence"],
                "station_code": stop["station_code"],
                "station_name": stop["station_name"],
                "status": "UPCOMING",
                "is_halt": bool(stop.get("is_stop", True)),
                "actual_delay_min": None,
                "predicted_delay_min": pred_delay,
                "lower_delay_min": lower_delay,
                "upper_delay_min": upper_delay,
                "scheduled_arrival": sched_arr.isoformat(),
                "predicted_arrival": pred_arr_iso,
                "latitude": lat,
                "longitude": lng,
            }
        )

    return {
        "id": str(session.id),
        "status": session.status,
        "train": session.schedule_snapshot["train"],
        "route": session.schedule_snapshot["route"],
        "simulation_time": state.simulation_time.isoformat(),
        "playback_speed": session.playback_speed,
        "train_speed_multiplier": float(session.train_speed_multiplier),
        "current_delay_minutes": state.current_delay_minutes,
        "is_halted": state.is_halted,
        "halt_remaining_seconds": state.halt_remaining_seconds,
        "current_station_index": current_index,
        "current_station": current_stop,
        "next_station": next_stop,
        "next_arrival_eta": next_arrival_eta,
        "prediction": prediction,
        "delay_recovery": delay_recovery,
        "delay_propagation": delay_propagation,
        "stations": [
            {
                **stop,
                "status": "PASSED" if index < current_index else "CURRENT" if index == current_index else "UPCOMING",
            }
            for index, stop in enumerate(stops)
        ],
        "observations": [
            observation.as_normalized()
            for observation in session.observations.select_related(
                "session__schedule__train"
            ).order_by("-observed_at", "-id")[:20]
        ],
        "events": [
            {
                "event_type": event.event_type,
                "details": event.details,
                "occurred_at": event.occurred_at.isoformat(),
            }
            for event in session.events.all()[:12]
        ],
    }


def simulation_options():
    if Train.objects.count() == 0:
        try:
            seed_trains_from_parquet(limit=50)
        except FileNotFoundError:
            pass
    schedules = (
        TrainSchedule.objects.filter(is_active=True, train__is_active=True, route__is_active=True)
        .select_related("train", "route", "route__origin", "route__destination")
        .prefetch_related("stops")
        .order_by("train__train_number", "route__name")
    )
    results = []
    for schedule in schedules:
        if len(schedule.stops.all()) < 2:
            continue
        results.append(
            {
                "schedule_id": schedule.id,
                "train_number": schedule.train.train_number,
                "train_name": schedule.train.name,
                "route_name": schedule.route.name,
                "origin_code": schedule.route.origin.code,
                "destination_code": schedule.route.destination.code,
                "operating_days": schedule.operating_days,
            }
        )
    return results
