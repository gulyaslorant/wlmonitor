from __future__ import annotations

import html
import io
import time
from typing import Any

from flask import Flask, Response, jsonify
from PIL import Image

from vienna_eink.state import AppState


def create_app(state: AppState) -> Flask:
    app = Flask(__name__)

    def _format_summary(deps: list[Any]) -> str:
        parts: list[str] = []
        for d in deps[:6]:
            parts.append(f"{d.line} → {d.towards} ({d.countdown_min}m)")
        return "; ".join(parts) if parts else "no departures"

    @app.get("/")
    def index() -> str:
        snap = state.get_snapshot()
        err = state.get_error()
        updated_at = snap.updated_at_iso if snap else "-"

        has_image = state.get_image() is not None
        img_version = str(int(time.time()))

        rows_html = ""
        if snap:
            for stop in snap.stops:
                title = html.escape(stop.title)
                summary = html.escape(_format_summary(stop.departures))
                rows_html += "<details class='station'>"
                rows_html += f"<summary><span class='st-title'>{title}</span><span class='st-summary'>{summary}</span></summary>"
                rows_html += "<table><thead><tr><th>Type</th><th>Line</th><th>Destination</th><th>Min</th></tr></thead><tbody>"
                for d in stop.departures:
                    rows_html += (
                        "<tr>"
                        f"<td class='type'>{html.escape(str(d.vehicle_type))}</td>"
                        f"<td class='line'>{html.escape(str(d.line))}</td>"
                        f"<td class='towards'>{html.escape(str(d.towards))}</td>"
                        f"<td class='mins'>{int(d.countdown_min)}</td>"
                        "</tr>"
                    )
                rows_html += "</tbody></table>"
                rows_html += "</details>"

        err_html = f"<div class='error'>{html.escape(err)}</div>" if err else ""
        image_html = (
            f"<img src='/image.png?v={img_version}' alt='eInk Render'/>"
            if has_image
            else "<div class='muted'>Noch keine Daten erhalten.</div>"
        )

        return f"""<!doctype html>
<html>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  <meta http-equiv='refresh' content='30'>
  <title>Vienna Departures</title>
  <style>
    body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 24px; color: #111; }}
    .top {{ display:flex; align-items: baseline; justify-content: space-between; gap: 16px; }}
    .muted {{ color: #666; font-size: 14px; }}
    .error {{ background:#fff4f4; border:1px solid #ffd0d0; padding:12px; border-radius:8px; margin: 12px 0; }}
    img {{ max-width: 100%; height: auto; border: 1px solid #ddd; border-radius: 12px; }}
    table {{ border-collapse: collapse; width: 100%; margin: 12px 0 24px; }}
    th, td {{ border-bottom: 1px solid #eee; padding: 10px 8px; text-align: left; }}
    th {{ color: #444; font-weight: 600; font-size: 14px; }}
    td.mins {{ font-variant-numeric: tabular-nums; font-weight: 700; }}
    td.line {{ font-weight: 700; }}
    details.station {{ border: 1px solid #eee; border-radius: 12px; padding: 10px 12px; margin: 14px 0; background: #fff; }}
    details.station > summary {{ cursor: pointer; display:flex; align-items: baseline; justify-content: space-between; gap: 12px; list-style: none; }}
    details.station > summary::-webkit-details-marker {{ display: none; }}
    .st-title {{ font-size: 18px; font-weight: 700; }}
    .st-summary {{ font-size: 14px; color: #555; flex: 1; text-align: right; }}
  </style>
</head>
<body>
  <div class='top'>
    <h1>Abfahrtszeiten</h1>
    <div class='muted'>Letztes Update: {updated_at}</div>
  </div>
  {err_html}
  <p class='muted'>Diese Webseite und die eInk Anzeige bekommenm die selber Datebn.</p>
  {image_html}
  {rows_html}
</body>
</html>"""

    @app.get("/api/snapshot")
    def api_snapshot() -> Response:
        d = state.get_snapshot_dict()
        if d is None:
            return jsonify({"status": "no_data"}), 503
        return jsonify(d)

    @app.get("/image.png")
    def image_png() -> Response:
        img = state.get_image()
        if img is None:
            img = Image.new("L", (800, 480), 255)

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return Response(buf.getvalue(), mimetype="image/png")

    @app.get("/favicon.ico")
    def favicon() -> Response:
        return Response(status=204)

    @app.get("/health")
    def health() -> Response:
        return jsonify({"ok": True, "has_data": state.get_snapshot() is not None})

    return app
