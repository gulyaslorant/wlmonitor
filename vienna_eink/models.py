from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Departure:
    line: str
    towards: str
    countdown_min: int
    vehicle_type: str
    platform: str | None = None


@dataclass(frozen=True)
class StopSnapshot:
    stop_id: int
    title: str
    updated_at_iso: str
    departures: list[Departure]


@dataclass(frozen=True)
class Snapshot:
    updated_at_iso: str
    stops: list[StopSnapshot]
