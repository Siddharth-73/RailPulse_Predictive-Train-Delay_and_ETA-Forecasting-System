from functools import lru_cache

from django.conf import settings

from .models import ETAPrediction, ModelVersion


class ModelUnavailableError(Exception):
    """Raised when the trained ETA artifact has not been prepared or loaded."""


@lru_cache(maxsize=1)
def _load_model(path, modified_at):
    # modified_at is part of the cache key so a locally retrained artifact is
    # picked up by the next request without restarting Django.
    try:
        import joblib

        bundle = joblib.load(path)
    except (ImportError, OSError, ValueError, EOFError) as exc:
        raise ModelUnavailableError("The ETA model artifact could not be loaded.") from exc
    if not isinstance(bundle, dict) or "model" not in bundle or "model_version" not in bundle:
        raise ModelUnavailableError("The ETA model artifact has an unsupported format.")
    return bundle


def _extract_confidence_interval(bundle, predicted_delay):
    conformal = bundle.get("conformal_intervals")
    if not isinstance(conformal, dict):
        return None
    levels = conformal.get("levels") or {}
    default_cov = conformal.get("default_coverage", 0.80)
    level_key = f"{default_cov:.2f}"
    level_info = levels.get(level_key) or next(iter(levels.values()), None)
    if not isinstance(level_info, dict) or level_info.get("half_width_minutes") is None:
        return None
    half_width = float(level_info["half_width_minutes"])
    return {
        "method": conformal.get("method", "split_conformal"),
        "coverage_target": float(default_cov),
        "half_width_min": round(half_width, 1),
        "lower_delay_min": round(predicted_delay - half_width, 1),
        "upper_delay_min": round(predicted_delay + half_width, 1),
        "holdout_empirical_coverage": level_info.get("holdout_empirical_coverage"),
    }


def predict_next_station_delay(features):
    path = settings.ETA_MODEL_PATH
    if not path.is_file():
        raise ModelUnavailableError("The ETA model has not been trained yet.")
    bundle = _load_model(str(path), path.stat().st_mtime_ns)
    try:
        import pandas as pd
    except ImportError as exc:
        raise ModelUnavailableError("Install the backend ML requirements to load the ETA model.") from exc
    row = pd.DataFrame(
        [{
            "train_category": features["train_category"],
            "current_departure_delay_min": features["current_departure_delay_min"],
            "scheduled_segment_minutes": features["scheduled_segment_minutes"],
            "next_scheduled_hour": features["next_scheduled_hour"],
            "day_of_week": features["day_of_week"],
        }]
    )
    prediction = float(bundle["model"].predict(row)[0])
    rounded = round(prediction, 1)
    confidence_interval = _extract_confidence_interval(bundle, rounded)
    return {
        "predicted_arrival_delay_min": rounded,
        "confidence_interval": confidence_interval,
        "model_version": bundle["model_version"],
        "target": "next_station_arrival_delay",
        "units": "minutes",
        "experimental": True,
    }


def build_delay_recovery(current_delay_min, predicted_delay_min):
    """Compute Delay Recovery Intelligence from current and predicted delay."""
    if current_delay_min is None or predicted_delay_min is None:
        return None
    recovery_minutes = round(float(current_delay_min) - float(predicted_delay_min), 1)
    return {
        "minutes": recovery_minutes,
        "direction": (
            "recovery"
            if recovery_minutes > 0
            else "additional_delay"
            if recovery_minutes < 0
            else "unchanged"
        ),
    }


def sync_model_version_from_bundle():
    path = settings.ETA_MODEL_PATH
    if not path.is_file():
        return None
    try:
        bundle = _load_model(str(path), path.stat().st_mtime_ns)
    except ModelUnavailableError:
        return None
    version_name = bundle["model_version"]
    obj, _ = ModelVersion.objects.update_or_create(
        version=version_name,
        defaults={
            "model_type": "RandomForestRegressor",
            "metrics": bundle.get("metrics", {}),
            "conformal_intervals": bundle.get("conformal_intervals", {}),
            "is_active": True,
        },
    )
    ModelVersion.objects.filter(is_active=True).exclude(pk=obj.pk).update(is_active=False)
    return obj


def record_eta_prediction(
    *,
    train=None,
    train_number,
    station_code,
    station_name="",
    source,
    prediction,
    input_features=None,
    predicted_arrival_time=None,
    simulation_session=None,
):
    if not isinstance(prediction, dict) or prediction.get("predicted_arrival_delay_min") is None:
        return None
    sync_model_version_from_bundle()
    ci = prediction.get("confidence_interval") or {}
    return ETAPrediction.objects.create(
        train=train,
        train_number=train_number,
        station_code=station_code,
        station_name=station_name,
        source=source,
        simulation_session=simulation_session,
        predicted_delay_min=prediction["predicted_arrival_delay_min"],
        lower_delay_min=ci.get("lower_delay_min"),
        upper_delay_min=ci.get("upper_delay_min"),
        coverage_target=ci.get("coverage_target"),
        predicted_arrival_time=predicted_arrival_time,
        model_version=prediction.get("model_version", "unknown"),
        input_features=input_features or {},
    )
