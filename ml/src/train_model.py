"""Train and save the first experimental next-station delay model."""

from datetime import datetime, timezone
from pathlib import Path

import joblib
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


def train_and_save():
    data, files = load_daily_files(ROOT / "data" / "raw")
    examples, counts = build_training_examples(data)
    train_rows, test_rows, test_start = chronological_split(examples)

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
    model.fit(train_rows[FEATURE_COLUMNS], train_rows[TARGET])

    predictions = model.predict(test_rows[FEATURE_COLUMNS])
    baseline = test_rows["current_departure_delay_min"]
    metrics = {
        "holdout_mae_minutes": round(float(mean_absolute_error(test_rows[TARGET], predictions)), 3),
        "holdout_rmse_minutes": round(float(root_mean_squared_error(test_rows[TARGET], predictions)), 3),
        "baseline_mae_minutes": round(float(mean_absolute_error(test_rows[TARGET], baseline)), 3),
        "baseline_rmse_minutes": round(float(root_mean_squared_error(test_rows[TARGET], baseline)), 3),
        "holdout_start_date": str(pd.Timestamp(test_start).date()),
        "training_examples": int(len(train_rows)),
        "holdout_examples": int(len(test_rows)),
    }
    bundle = {
        "model": model,
        "model_version": "next-station-delay-rf-2026-11-sample-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sklearn_version": sklearn.__version__,
        "feature_columns": FEATURE_COLUMNS,
        "target": TARGET,
        "source_files": [path.name for path in files],
        "cleaning_counts": counts,
        "metrics": metrics,
    }
    ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, ARTIFACT_PATH, compress=3)
    print(f"Saved model: {ARTIFACT_PATH}")
    print(f"Version: {bundle['model_version']}")
    print(f"Metrics: {metrics}")
    return bundle


if __name__ == "__main__":
    train_and_save()
