from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


TIME_COLUMNS = (
    "scheduled_arrival",
    "scheduled_departure",
    "actual_arrival",
    "actual_departure",
)
JOURNEY_COLUMNS = ("train_number", "start_date")


def inspect_files(paths: list[Path]) -> None:
    frame = pd.concat((pd.read_parquet(path) for path in paths), ignore_index=True)
    missing_required = sorted(set((*JOURNEY_COLUMNS, "seq", "station_code")) - set(frame.columns))
    if missing_required:
        raise ValueError(f"Missing required columns: {', '.join(missing_required)}")

    for column in TIME_COLUMNS:
        if column in frame:
            frame[column] = pd.to_datetime(frame[column], errors="coerce")

    frame["start_date"] = pd.to_datetime(frame["start_date"], errors="coerce").dt.date
    frame = frame.sort_values([*JOURNEY_COLUMNS, "seq"], kind="stable").reset_index(drop=True)
    journeys = frame.groupby(list(JOURNEY_COLUMNS), dropna=False, sort=False)
    duplicate_stop_key = frame.duplicated([*JOURNEY_COLUMNS, "seq"], keep=False)
    journey_sequence_checks = journeys["seq"].agg(
        rows="size",
        unique_sequences="nunique",
        minimum_sequence="min",
        maximum_sequence="max",
    )
    non_increasing_arrivals = 0
    non_increasing_schedule = 0
    if "actual_arrival" in frame:
        non_increasing_arrivals = int(
            journeys["actual_arrival"].apply(
                lambda times: int((times.dropna().diff().dt.total_seconds() < 0).sum())
            ).sum()
        )
    if "scheduled_arrival" in frame:
        non_increasing_schedule = int(
            journeys["scheduled_arrival"].apply(
                lambda times: int((times.dropna().diff().dt.total_seconds() < 0).sum())
            ).sum()
        )

    print(f"Files inspected: {len(paths)}")
    print(f"Total Parquet size: {sum(path.stat().st_size for path in paths) / (1024 * 1024):.1f} MiB")
    print(f"Rows: {len(frame):,}")
    print(f"Columns: {len(frame.columns)}")
    print(f"Journeys by train_number + start_date: {journeys.ngroups:,}")
    print(f"Date range: {frame['start_date'].min()} to {frame['start_date'].max()}")
    print("\nStatus counts:")
    print(frame["status"].value_counts(dropna=False).to_string() if "status" in frame else "status column absent")
    print("\nArrival target completeness:")
    for column in ("actual_arrival", "arrival_delay_min", "arrival_reported"):
        if column in frame:
            print(f"  {column}: {frame[column].notna().mean():.1%} present")
    print("\nReported versus estimated arrival rows:")
    if "arrival_reported" in frame:
        print(frame["arrival_reported"].value_counts(dropna=False).to_string())
    else:
        print("  arrival_reported column absent")
    print(f"\nDuplicate journey + sequence rows: {int(duplicate_stop_key.sum()):,}")
    print(f"Journeys with repeated sequence numbers: {int((journey_sequence_checks['rows'] != journey_sequence_checks['unique_sequences']).sum()):,}")
    print(f"Actual-arrival backward steps within journeys: {non_increasing_arrivals:,}")
    print(f"Scheduled-arrival backward steps within journeys: {non_increasing_schedule:,}")
    if "run_quality" in frame:
        print(f"Run quality median (non-null): {frame['run_quality'].median():.3f}")
    if "arrival_delay_min" in frame:
        delay = frame["arrival_delay_min"].dropna()
        if not delay.empty:
            print(
                "Arrival delay min / median / max: "
                f"{delay.min():.0f} / {delay.median():.0f} / {delay.max():.0f} minutes"
            )
            print(f"Absolute arrival delay > 12 hours: {int((delay.abs() > 720).sum()):,}")
    if {"status", "arrival_reported", "actual_arrival", "arrival_delay_min"}.issubset(frame.columns):
        supervised_targets = frame.loc[
            frame["status"].eq("completed")
            & frame["arrival_reported"].eq(True)
            & frame["actual_arrival"].notna()
            & frame["arrival_delay_min"].notna()
            & frame["arrival_delay_min"].abs().le(720)
        ]
        print(f"\nReported completed arrival targets within ±12h: {len(supervised_targets):,}")
    print("\nColumn missingness:")
    print((frame.isna().mean().mul(100).round(1).astype(str) + "%").sort_values(ascending=False).to_string())
    print("\nFirst five rows (identifiers and station/timing fields only):")
    preview = [column for column in ("train_number", "start_date", "seq", "station_code", *TIME_COLUMNS, "arrival_delay_min", "arrival_reported", "run_quality") if column in frame]
    print(frame[preview].head().to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect one local railway-delay Parquet file.")
    parser.add_argument("files", nargs="+", type=Path, help="One or more Parquet files")
    args = parser.parse_args()
    inspect_files(args.files)


if __name__ == "__main__":
    main()
