from functools import lru_cache

from django.conf import settings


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
    return {
        "predicted_arrival_delay_min": round(prediction, 1),
        "model_version": bundle["model_version"],
        "target": "next_station_arrival_delay",
        "units": "minutes",
        "experimental": True,
    }
