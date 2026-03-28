from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import requests

from vienna_eink.config import AppConfig, StopConfig, StopLineFilter
from vienna_eink.models import Departure, Snapshot, StopSnapshot


_BASE_URL = "https://www.wienerlinien.at/ogd_realtime/monitor"


def _matches_filter(dep_line: str, dep_towards: str, flt: StopLineFilter) -> bool:
    if dep_line != flt.name:
        return False
    if flt.towards is not None and dep_towards != flt.towards:
        return False
    return True


def _filter_departures(deps: Iterable[Departure], stop_cfg: StopConfig) -> list[Departure]:
    if not stop_cfg.lines:
        return list(deps)

    allowed: list[Departure] = []
    for d in deps:
        if any(_matches_filter(d.line, d.towards, f) for f in stop_cfg.lines):
            allowed.append(d)
    return allowed


def _parse_departures(data: dict[str, Any]) -> tuple[str, list[Departure]]:
    msg = data.get("message", {})
    server_time = msg.get("serverTime")
    if not server_time:
        server_time = datetime.now().astimezone().isoformat()

    departures: list[Departure] = []

    monitors = (data.get("data") or {}).get("monitors") or []
    for monitor in monitors:
        for line in monitor.get("lines") or []:
            line_name = line.get("name") or ""
            towards = line.get("towards") or ""
            vehicle_type = line.get("type") or ""
            platform = line.get("platform")

            dep_entries = ((line.get("departures") or {}).get("departure")) or []
            for dep in dep_entries:
                dep_time = dep.get("departureTime") or {}
                countdown = dep_time.get("countdown")
                if countdown is None:
                    continue

                # vehicle.* is often identical to line.*, but we prefer vehicle if present
                vehicle = dep.get("vehicle") or {}
                departures.append(
                    Departure(
                        line=str(vehicle.get("name") or line_name),
                        towards=str(vehicle.get("towards") or towards),
                        countdown_min=int(countdown),
                        vehicle_type=str(vehicle.get("type") or vehicle_type),
                        platform=str(vehicle.get("platform") or platform) if (vehicle.get("platform") or platform) else None,
                    )
                )

    departures.sort(key=lambda d: d.countdown_min)
    return str(server_time), departures


def fetch_departures(cfg: AppConfig) -> Snapshot:
    stop_snaps: list[StopSnapshot] = []
    overall_updated_at = datetime.now().astimezone().isoformat()

    session = requests.Session()
    session.headers.update({"User-Agent": "vienna-eink/0.1"})

    for stop_cfg in cfg.stops:
        resp = session.get(
            _BASE_URL,
            params={"stopId": str(stop_cfg.stop_id)},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()

        updated_at, departures = _parse_departures(data)
        overall_updated_at = updated_at
        departures = _filter_departures(departures, stop_cfg)

        stop_snaps.append(
            StopSnapshot(
                stop_id=stop_cfg.stop_id,
                title=stop_cfg.title,
                updated_at_iso=updated_at,
                departures=departures,
            )
        )

    return Snapshot(updated_at_iso=overall_updated_at, stops=stop_snaps)
