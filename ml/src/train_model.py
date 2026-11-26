"""Train and save the first experimental next-station delay model."""

from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
import sklearn

from src.railpulse_ml import build_training_examples, chronological_split, load_daily_files


ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_PATH = ROOT / "artifacts" / "next_station_delay.joblib"
FEATURE_COLUMNS = [
    "train_category",
    "current_departure_delay_min",
    "scheduled_segment_minutes",
    "next_scheduled_hour",
    "day_of_week",
]
TARGET = "target_next_arrival_delay_min"


def _conformal_quantile(residuals: np.ndarray, coverage: float) -> float:
    """Compute the finite-sample split conformal half-width for a target coverage."""
    n = len(residuals)
    if n == 0:
        raise ValueError("Calibration set must not be empty.")
    level = min(1.0, float(np.ceil((n + 1) * coverage) / n))
    return float(np.quantile(residuals, level, method="higher"))


def train_and_save():
    created_at = datetime.now(timezone.utc)
    data, files = load_daily_files(ROOT / "data" / "raw")
    examples, counts = build_training_examples(data)
    train_rows, test_rows, test_start = chronological_split(examples)

    # Reserve the latest chronological dates in train_rows as a conformal calibration set.
    train_dates = sorted(train_rows["journey_date"].dropna().unique())
    if len(train_dates) >= 3:
        cal_start = train_dates[-max(1, len(train_dates) // 4)]
        fit_rows = train_rows.loc[train_rows["journey_date"] < cal_start].copy()
        cal_rows = train_rows.loc[train_rows["journey_date"] >= cal_start].copy()
    else:
        fit_rows = train_rows
        cal_rows = train_rows

    categorical = ["train_category"]
    numeric = [column for column in FEATURE_COLUMNS if column not in categorical]
    preprocessing = ColumnTransformer(
        [
            ("category", OneHotEncoder(handle_unknown="ignore"), categorical),
            ("number", "passthrough", numeric),
        ]
    )
    model = Pipeline(
        [
            ("features", preprocessing),
            (
                "forest",
                RandomForestRegressor(
                    n_estimators=100,
                    max_depth=14,
                    min_samples_leaf=15,
                    random_state=42,
                    n_jobs=-1,
                ),
            ),
        ]
    )
    model.fit(fit_rows[FEATURE_COLUMNS], fit_rows[TARGET])

    cal_predictions = model.predict(cal_rows[FEATURE_COLUMNS])
    cal_residuals = np.abs(cal_rows[TARGET].to_numpy() - cal_predictions)
    q_80 = _conformal_quantile(cal_residuals, 0.80)
    q_90 = _conformal_quantile(cal_residuals, 0.90)

    predictions = model.predict(test_rows[FEATURE_COLUMNS])
    holdout_residuals = np.abs(test_rows[TARGET].to_numpy() - predictions)
    empirical_80 = float(np.mean(holdout_residuals <= q_80))
    empirical_90 = float(np.mean(holdout_residuals <= q_90))

    baseline = test_rows["current_departure_delay_min"]
    metrics = {
        "holdout_mae_minutes": round(float(mean_absolute_error(test_rows[TARGET], predictions)), 3),
        "holdout_rmse_minutes": round(float(root_mean_squared_error(test_rows[TARGET], predictions)), 3),
        "baseline_mae_minutes": round(float(mean_absolute_error(test_rows[TARGET], baseline)), 3),
        "baseline_rmse_minutes": round(float(root_mean_squared_error(test_rows[TARGET], baseline)), 3),
        "holdout_start_date": str(pd.Timestamp(test_start).date()),
        "training_examples": int(len(fit_rows)),
        "calibration_examples": int(len(cal_rows)),
        "holdout_examples": int(len(test_rows)),
        "conformal_80_half_width_minutes": round(q_80, 2),
        "conformal_80_holdout_coverage": round(empirical_80, 4),
        "conformal_90_half_width_minutes": round(q_90, 2),
        "conformal_90_holdout_coverage": round(empirical_90, 4),
    }
    conformal_intervals = {
        "method": "split_conformal",
        "calibration_examples": int(len(cal_rows)),
        "default_coverage": 0.80,
        "levels": {
            "0.80": {
                "half_width_minutes": round(q_80, 2),
                "holdout_empirical_coverage": round(empirical_80, 4),
            },
            "0.90": {
                "half_width_minutes": round(q_90, 2),
                "holdout_empirical_coverage": round(empirical_90, 4),
            },
        },
    }
    bundle = {
        "model": model,
        "model_version": f"next-station-delay-rf-{created_at:%Y%m%dT%H%M%S%fZ}",
        "created_at": created_at.isoformat(),
        "sklearn_version": sklearn.__version__,
        "feature_columns": FEATURE_COLUMNS,
        "target": TARGET,
        "source_files": [path.name for path in files],
        "cleaning_counts": counts,
        "metrics": metrics,
        "conformal_intervals": conformal_intervals,
    }
    ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, ARTIFACT_PATH, compress=3)
    print(f"Saved model: {ARTIFACT_PATH}")
    print(f"Version: {bundle['model_version']}")
    print(f"Metrics: {metrics}")
    return bundle


if __name__ == "__main__":
    train_and_save()
