from __future__ import annotations

import html
import json
from dataclasses import dataclass
from datetime import datetime

import requests

from vienna_eink.models import Departure


_BASE_URL = "https://fahrplan.oebb.at/bin/stboard.exe/dn"


@dataclass(frozen=True)
class OebbDepartures:
    station_name: str
    station_eva_id: str
    departures: list[Departure]


def _extract_json_object(text: str) -> str:
    marker = "journeysObj"
    idx = text.find(marker)
    if idx < 0:
        raise ValueError("ÖBB response did not contain journeysObj")

    brace_start = text.find("{", idx)
    if brace_start < 0:
        raise ValueError("ÖBB response did not contain a JSON object")

    brace_end = text.rfind("}")
    if brace_end <= brace_start:
        raise ValueError("ÖBB response JSON object bounds not found")

    return text[brace_start : brace_end + 1]


def _parse_departure_datetime(date_str: str, time_str: str) -> datetime:
    # date: dd.mm.yyyy, time: HH:MM
    # We keep it naive (local time) to avoid timezone library issues on minimal systems.
    return datetime.strptime(f"{date_str} {time_str}", "%d.%m.%Y %H:%M")


def fetch_oebb_stationboard(
    *,
    eva_id: str | int,
    query_input: str | None = None,
    max_journeys: int = 20,
    include_product_prefixes: list[str] | None = None,
) -> OebbDepartures:
    params: dict[str, str] = {
        "L": "vs_scotty.vs_liveticker",
        "boardType": "dep",
        "time": "now",
        "selectDate": "today",
        "productsFilter": "1111111111111111",
        "start": "yes",
        "outputMode": "tickerDataOnly",
        "maxJourneys": str(max_journeys),
    }

    eva_id_str = str(eva_id)
    params["evaId"] = eva_id_str
    if query_input is not None:
        params["input"] = query_input

    resp = requests.get(_BASE_URL, params=params, timeout=10)
    resp.raise_for_status()

    obj_text = _extract_json_object(resp.text)
    data = json.loads(obj_text)

    station_name = str(data.get("stationName") or "")
    station_eva_id = str(data.get("stationEvaId") or eva_id_str)

    now = datetime.now()
    prefixes = include_product_prefixes

    departures: list[Departure] = []
    for j in data.get("journey") or []:
        pr = html.unescape(str(j.get("pr") or "")).strip()
        if not pr:
            continue

        if prefixes is not None:
            if not any(pr.startswith(p) for p in prefixes):
                continue

        ti = str(j.get("ti") or "").strip()
        da = str(j.get("da") or "").strip()
        if not ti or not da:
            continue

        dep_dt = _parse_departure_datetime(da, ti)
        countdown = int((dep_dt - now).total_seconds() // 60)
        if countdown < 0:
            continue

        towards = html.unescape(str(j.get("st") or "")).strip()
        track = html.unescape(str(j.get("tr") or "")).strip() or None

        vehicle_type = "ptTrain" if (pr.startswith("S") or pr.startswith("REX") or pr.startswith("RJ") or pr.startswith("IC")) else "ptOther"

        departures.append(
            Departure(
                line=pr,
                towards=towards,
                countdown_min=countdown,
                vehicle_type=vehicle_type,
                platform=track,
            )
        )

    departures.sort(key=lambda d: d.countdown_min)
    return OebbDepartures(station_name=station_name, station_eva_id=station_eva_id, departures=departures)
