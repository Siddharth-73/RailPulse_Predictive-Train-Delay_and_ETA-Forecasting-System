from pathlib import Path

from django.conf import settings
from django.db import transaction

from .models import Route, RouteStation, ScheduleStop, Station, Train, TrainSchedule
from .station_coords import STATION_COORDS


def seed_trains_from_parquet(limit=50):
    """Import real Indian Railways trains & schedules from local ml/data/raw/*.parquet (0 API calls)."""
    import pandas as pd

    raw_dir = Path(settings.PROJECT_DIR) / "ml" / "data" / "raw"
    files = sorted(raw_dir.glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"No Parquet files found in {raw_dir}")

    # Read the most recent Parquet file for fresh schedules.
    df = pd.read_parquet(files[-1])
    for col in ("scheduled_arrival", "scheduled_departure"):
        df[col] = pd.to_datetime(df[col], errors="coerce")
    df["start_date"] = pd.to_datetime(df["start_date"], errors="coerce")

    if "status" in df.columns:
        df = df[df["status"] == "completed"]

    df = df.sort_values(["train_number", "start_date", "seq"], kind="stable")
    weekday_samples = {}
    for number, observations in df.dropna(subset=["start_date"]).groupby("train_number", sort=False):
        weekday_samples[str(number).strip()[:10]] = set(observations["start_date"].dt.weekday.tolist())

    created_trains = 0
    skipped_trains = 0
    seen_numbers = set(Train.objects.values_list("train_number", flat=True))

    for (train_number, start_date), group in df.groupby(["train_number", "start_date"], sort=False):
        if created_trains >= limit:
            break
        train_num = str(train_number).strip()[:10]
        if not train_num or train_num in seen_numbers or pd.isna(start_date):
            continue

        stops = group.drop_duplicates(subset=["seq"]).sort_values("seq")
        if len(stops) < 2:
            skipped_trains += 1
            continue

        first_row = stops.iloc[0]
        if pd.isna(first_row["scheduled_departure"]):
            skipped_trains += 1
            continue

        # Ensure every subsequent stop has at least an arrival or departure time moving forward.
        valid_sequence = True
        prev_ts = first_row["scheduled_departure"]
        for _, row in stops.iloc[1:].iterrows():
            ts = row["scheduled_arrival"] if pd.notna(row["scheduled_arrival"]) else row["scheduled_departure"]
            if pd.isna(ts) or ts <= prev_ts:
                valid_sequence = False
                break
            prev_ts = ts
        if not valid_sequence:
            skipped_trains += 1
            continue

        seen_numbers.add(train_num)
        train_name = str(first_row.get("train_name") or f"Train {train_num}").strip()[:120]
        category = str(first_row.get("category") or "").strip()[:40]
        journey_date = start_date.date()

        with transaction.atomic():
            train, _ = Train.objects.get_or_create(
                train_number=train_num,
                defaults={"name": train_name, "category": category, "is_active": True},
            )
            codes = []
            seen_codes = set()
            for _, row in stops.iterrows():
                c = str(row["station_code"]).strip().upper()[:10]
                if c and c not in seen_codes:
                    seen_codes.add(c)
                    codes.append(c)

            existing_stations = {st.code: st for st in Station.objects.filter(code__in=codes)}
            to_create = []
            for c in codes:
                if c not in existing_stations:
                    coords = STATION_COORDS.get(c)
                    st = Station(
                        code=c,
                        name=c,
                        latitude=coords[0] if coords else None,
                        longitude=coords[1] if coords else None,
                    )
                    to_create.append(st)
                    existing_stations[c] = st
            if to_create:
                Station.objects.bulk_create(to_create, ignore_conflicts=True)
                existing_stations = {st.code: st for st in Station.objects.filter(code__in=codes)}

            station_objs = [
                (existing_stations[str(row["station_code"]).strip().upper()[:10]], row)
                for _, row in stops.iterrows()
                if str(row["station_code"]).strip().upper()[:10] in existing_stations
            ]
            if len(station_objs) < 2:
                continue

            origin = station_objs[0][0]
            destination = station_objs[-1][0]
            route_name = f"{origin.code} -> {destination.code} ({train_num})"[:150]
            route, _ = Route.objects.get_or_create(
                name=route_name,
                origin=origin,
                destination=destination,
                defaults={"is_active": True},
            )
            schedule, _ = TrainSchedule.objects.get_or_create(
                train=train,
                route=route,
                defaults={
                    "is_active": True,
                    "operating_days": "".join(
                        "1" if weekday in weekday_samples.get(train_num, set()) else "0"
                        for weekday in range(7)
                    ),
                },
            )
            if not route.route_stations.exists():
                seen_stations = set()
                rs_to_create = []
                row_meta = []
                seq_num = 1
                for st, row in station_objs:
                    if st.id in seen_stations:
                        continue
                    seen_stations.add(st.id)
                    rs_to_create.append(RouteStation(route=route, station=st, sequence=seq_num))
                    row_meta.append(row)
                    seq_num += 1
                created_rs = RouteStation.objects.bulk_create(rs_to_create)
                stops_to_create = []
                for rs, row in zip(created_rs, row_meta):
                    arr = row["scheduled_arrival"]
                    dep = row["scheduled_departure"]
                    arr_offset = max(0, (arr.date() - journey_date).days) if pd.notna(arr) else 0
                    dep_offset = max(0, (dep.date() - journey_date).days) if pd.notna(dep) else 0
                    stops_to_create.append(
                        ScheduleStop(
                            schedule=schedule,
                            route_station=rs,
                            scheduled_arrival=arr.time() if pd.notna(arr) else None,
                            scheduled_departure=dep.time() if pd.notna(dep) else None,
                            arrival_day_offset=arr_offset,
                            departure_day_offset=dep_offset,
                            is_stop=True,
                        )
                    )
                ScheduleStop.objects.bulk_create(stops_to_create, ignore_conflicts=True)
        created_trains += 1

    return {
        "created_trains": created_trains,
        "skipped_trains": skipped_trains,
        "source_file": files[-1].name,
    }
