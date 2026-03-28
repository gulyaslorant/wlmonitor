from __future__ import annotations

import re
from datetime import datetime

from vienna_eink.config import AppConfig
from vienna_eink.models import Snapshot, StopSnapshot
from vienna_eink.oebb_api import fetch_oebb_stationboard
from vienna_eink.wl_api import fetch_departures as fetch_wienerlinien


def _normalize_station_title(title: str) -> str:
    t = (title or "").strip().lower()
    t = re.sub(r"\([^)]*\)", "", t)  # drop (Wien)
    t = t.replace("bhf.", "")
    t = t.replace("bahnhof", "")
    t = t.replace(" s", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _merge_by_name_across_sources(items: list[tuple[str, StopSnapshot]], now_iso: str) -> list[StopSnapshot]:
    # Only merge when a station appears in more than one source (wl + oebb)
    buckets: dict[str, list[tuple[str, StopSnapshot]]] = {}
    for source, snap in items:
        key = _normalize_station_title(snap.title)
        buckets.setdefault(key, []).append((source, snap))

    merged: list[StopSnapshot] = []
    for _, bucket in buckets.items():
        sources = {src for src, _ in bucket}
        if len(sources) <= 1:
            merged.extend([s for _, s in bucket])
            continue

        # Prefer WL metadata if available
        wl = next((s for src, s in bucket if src == "wl"), None)
        base = wl or bucket[0][1]

        all_deps = []
        for _, s in bucket:
            all_deps.extend(s.departures)
        all_deps.sort(key=lambda d: d.countdown_min)

        merged.append(
            StopSnapshot(
                stop_id=base.stop_id,
                title=base.title,
                updated_at_iso=now_iso,
                departures=all_deps,
            )
        )

    # Keep a stable order: by title
    merged.sort(key=lambda s: s.title)
    return merged


def _limit_departures_per_stop(stops: list[StopSnapshot], max_per_stop: int) -> list[StopSnapshot]:
    limited: list[StopSnapshot] = []
    for stop in stops:
        limited.append(
            StopSnapshot(
                stop_id=stop.stop_id,
                title=stop.title,
                updated_at_iso=stop.updated_at_iso,
                departures=list(stop.departures[:max_per_stop]),
            )
        )
    return limited


def fetch_snapshot(cfg: AppConfig) -> Snapshot:
    now_iso = datetime.now().astimezone().isoformat()

    items: list[tuple[str, StopSnapshot]] = []

    last_error: Exception | None = None

    if cfg.stops:
        try:
            wl_snapshot = fetch_wienerlinien(cfg)
            for s in wl_snapshot.stops:
                items.append(("wl", s))
        except Exception as e:
            last_error = e

    for st in cfg.oebb_stations:
        try:
            oebb = fetch_oebb_stationboard(
                eva_id=st.eva_id,
                max_journeys=20,
                include_product_prefixes=(st.product_prefixes or None),
            )
            items.append(
                (
                    "oebb",
                    StopSnapshot(
                        stop_id=st.eva_id,
                        title=st.title or oebb.station_name,
                        updated_at_iso=now_iso,
                        departures=oebb.departures,
                    ),
                )
            )
        except Exception as e:
            last_error = e

    if not items:
        if last_error is not None:
            raise last_error
        raise RuntimeError("No data sources configured")

    stops = _merge_by_name_across_sources(items, now_iso)
    stops = _limit_departures_per_stop(stops, 3)
    return Snapshot(updated_at_iso=now_iso, stops=stops)
