
"""Small, readable helpers for the beginner ETA modelling notebooks."""

from pathlib import Path

import numpy as np
import pandas as pd


TIME_COLUMNS = ("scheduled_arrival", "scheduled_departure", "actual_arrival", "actual_departure")
JOURNEY_KEY = ("train_number", "start_date")


def load_daily_files(data_dir: Path) -> tuple[pd.DataFrame, list[Path]]:
    """Load the selected November sample, not the full Hugging Face dataset."""
    files = sorted(data_dir.glob("2026-11-*.parquet"))
    if not files:
        raise FileNotFoundError(f"No 2026-11-*.parquet sample files found in {data_dir}")
    frame = pd.concat((pd.read_parquet(path) for path in files), ignore_index=True)
    frame["start_date"] = pd.to_datetime(frame["start_date"], errors="coerce")
    for column in TIME_COLUMNS:
        frame[column] = pd.to_datetime(frame[column], errors="coerce")
    return frame, files


def build_training_examples(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Create point-in-time features X and the next-stop arrival-delay target y.

    One candidate row uses a reported departure at station i to predict the
    reported arrival at station i+1. Columns from i+1 are shifted for alignment;
    only its target is retained. Future arrival values are never model features.
    """
    ordered = frame.sort_values([*JOURNEY_KEY, "seq"], kind="stable").copy()
    by_journey = ordered.groupby(list(JOURNEY_KEY), sort=False, dropna=False)

    shift_columns = {
        "next_seq": "seq",
        "next_station_code": "station_code",
        "next_scheduled_arrival": "scheduled_arrival",
        "next_actual_arrival": "actual_arrival",
        "next_arrival_reported": "arrival_reported",
        "next_arrival_delay_min": "arrival_delay_min",
    }
    for destination, source in shift_columns.items():
        ordered[destination] = by_journey[source].shift(-1)

    ordered["scheduled_segment_minutes"] = (
        ordered["next_scheduled_arrival"] - ordered["scheduled_departure"]
    ).dt.total_seconds() / 60

    eligible = ordered
    diagnostics = {"Raw station rows": len(eligible)}

    eligible = eligible.loc[eligible["status"].eq("completed")]
    diagnostics["After completed-run filter"] = len(eligible)

    eligible = eligible.loc[eligible["seq"].add(1).eq(eligible["next_seq"])]
    diagnostics["After adjacent-sequence filter"] = len(eligible)

    known_departure = eligible["departure_reported"].eq(True) & eligible["departure_delay_min"].notna()
    known_arrival = (
        eligible["next_arrival_reported"].eq(True)
        & eligible["next_actual_arrival"].notna()
        & eligible["next_arrival_delay_min"].notna()
    )
    eligible = eligible.loc[
        known_departure
        & eligible["actual_departure"].notna()
        & known_arrival
    ]
    diagnostics["After reported current departure and next arrival"] = len(eligible)

    eligible = eligible.loc[eligible["actual_departure"].lt(eligible["next_actual_arrival"])]
    diagnostics["After actual timestamp order filter"] = len(eligible)

    segment_is_valid = eligible["scheduled_segment_minutes"].gt(0) & eligible[
        "scheduled_segment_minutes"
    ].le(24 * 60)
    eligible = eligible.loc[segment_is_valid]
    diagnostics["After scheduled segment filter (0 to 24 hours)"] = len(eligible)

    delay_is_reasonable = (
        eligible["departure_delay_min"].abs().le(12 * 60)
        & eligible["next_arrival_delay_min"].abs().le(12 * 60)
    )
    eligible = eligible.loc[delay_is_reasonable].copy()
    diagnostics["Final usable prediction examples"] = len(eligible)

    examples = pd.DataFrame(
        {
            # Keep this key for auditing the split. Do not pass it to the model.
            "journey_id": eligible["train_number"].astype(str)
            + "_"
            + eligible["start_date"].dt.strftime("%Y-%m-%d"),
            "journey_date": eligible["start_date"],
            "train_category": eligible["category"].fillna("UNKNOWN").replace("", "UNKNOWN"),
            "current_departure_delay_min": eligible["departure_delay_min"].astype(float),
            "scheduled_segment_minutes": eligible["scheduled_segment_minutes"].astype(float),
            "next_scheduled_hour": eligible["next_scheduled_arrival"].dt.hour.astype(int),
            "day_of_week": eligible["start_date"].dt.dayofweek.astype(int),
            "target_next_arrival_delay_min": eligible["next_arrival_delay_min"].astype(float),
        }
    ).reset_index(drop=True)
    return examples, diagnostics


def chronological_split(examples: pd.DataFrame, train_fraction: float = 0.8):
    """Split by unique journey dates so no journey date appears on both sides."""
    journey_dates = np.array(sorted(examples["journey_date"].dropna().unique()))
    if len(journey_dates) < 5:
        raise ValueError("Need at least five distinct journey dates for a chronological split.")
    cut_index = max(1, min(int(np.floor(len(journey_dates) * train_fraction)), len(journey_dates) - 1))
    test_start_date = journey_dates[cut_index]
    train_rows = examples.loc[examples["journey_date"] < test_start_date].copy()
    test_rows = examples.loc[examples["journey_date"] >= test_start_date].copy()
    return train_rows, test_rows, test_start_date
