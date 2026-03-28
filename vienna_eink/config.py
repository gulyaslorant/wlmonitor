from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import yaml


@dataclass(frozen=True)
class DisplayConfig:
    width: int
    height: int
    rotation_degrees: int = 0


@dataclass(frozen=True)
class EinkConfig:
    enabled: bool = False
    driver: str = "waveshare"
    model: str = ""


@dataclass(frozen=True)
class StopLineFilter:
    name: str
    towards: str | None = None


@dataclass(frozen=True)
class StopConfig:
    stop_id: int
    title: str
    lines: list[StopLineFilter]


@dataclass(frozen=True)
class OebbStationConfig:
    eva_id: int
    title: str
    product_prefixes: list[str]


@dataclass(frozen=True)
class AppConfig:
    refresh_seconds: int
    bind_host: str
    bind_port: int
    display: DisplayConfig
    stops: list[StopConfig]
    oebb_stations: list[OebbStationConfig]
    eink: EinkConfig


def _require(d: dict[str, Any], key: str) -> Any:
    if key not in d:
        raise ValueError(f"Missing required config key: {key}")
    return d[key]


def load_config(path: str) -> AppConfig:
    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    display_raw = _require(raw, "display")
    eink_raw = raw.get("eink", {})

    stops_raw = _require(raw, "stops")
    stops: list[StopConfig] = []
    for stop in stops_raw:
        stop_id = int(_require(stop, "stop_id"))
        title = str(_require(stop, "title"))
        lines_raw = stop.get("lines", [])
        lines: list[StopLineFilter] = []
        for line in lines_raw:
            lines.append(
                StopLineFilter(
                    name=str(_require(line, "name")),
                    towards=(str(line["towards"]) if "towards" in line else None),
                )
            )
        stops.append(StopConfig(stop_id=stop_id, title=title, lines=lines))

    oebb_raw = raw.get("oebb", {}) or {}
    oebb_stations_raw = oebb_raw.get("stations", []) or []
    oebb_stations: list[OebbStationConfig] = []
    for st in oebb_stations_raw:
        eva_id = int(_require(st, "eva_id"))
        title = str(_require(st, "title"))
        prefixes_raw = st.get("product_prefixes", []) or []
        prefixes = [str(p) for p in prefixes_raw]
        oebb_stations.append(OebbStationConfig(eva_id=eva_id, title=title, product_prefixes=prefixes))

    cfg = AppConfig(
        refresh_seconds=int(raw.get("refresh_seconds", 60)),
        bind_host=str(raw.get("bind_host", "0.0.0.0")),
        bind_port=int(raw.get("bind_port", 8000)),
        display=DisplayConfig(
            width=int(_require(display_raw, "width")),
            height=int(_require(display_raw, "height")),
            rotation_degrees=int(display_raw.get("rotation_degrees", 0)),
        ),
        stops=stops,
        oebb_stations=oebb_stations,
        eink=EinkConfig(
            enabled=bool(eink_raw.get("enabled", False)),
            driver=str(eink_raw.get("driver", "waveshare")),
            model=str(eink_raw.get("model", "")),
        ),
    )

    if cfg.refresh_seconds < 10:
        raise ValueError("refresh_seconds must be >= 10")
    if not cfg.stops and not cfg.oebb_stations:
        raise ValueError("At least one stop must be configured (stops or oebb.stations)")

    return cfg
