from __future__ import annotations

from datetime import datetime
import time

from PIL import Image, ImageDraw, ImageFont

from vienna_eink.config import AppConfig
from vienna_eink.models import Departure, Snapshot


def _limit_per_line(deps: list[Departure], max_per_line: int) -> list[Departure]:
    counts: dict[str, int] = {}
    out: list[Departure] = []
    for d in deps:
        key = d.line
        n = counts.get(key, 0)
        if n >= max_per_line:
            continue
        counts[key] = n + 1
        out.append(d)
    return out


def _load_font(size: int) -> ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/Library/Fonts/Arial.ttf",
    ):
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


def _icon_letter(vehicle_type: str) -> str:
    vt = (vehicle_type or "").lower()
    if "metro" in vt:
        return "U"
    if "train" in vt:
        return "S"
    if "tram" in vt:
        return "T"
    if "bus" in vt:
        return "B"
    return "?"


def _draw_icon(draw: ImageDraw.ImageDraw, x: int, y: int, size: int, vehicle_type: str, font: ImageFont.ImageFont) -> None:
    r = max(4, size // 6)
    draw.rounded_rectangle([x, y, x + size, y + size], radius=r, outline=0, width=2, fill=255)
    letter = _icon_letter(vehicle_type)
    bbox = draw.textbbox((0, 0), letter, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((x + (size - tw) // 2, y + (size - th) // 2 - 1), letter, font=font, fill=0)


def _format_minutes(mins: int) -> str:
    if mins <= 0:
        return "now"
    return f"{mins} min"


def _text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _truncate_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> str:
    if max_w <= 0:
        return ""
    if _text_width(draw, text, font) <= max_w:
        return text

    suffix = "..."
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi) // 2
        cand = text[:mid].rstrip() + suffix
        if _text_width(draw, cand, font) <= max_w:
            lo = mid + 1
        else:
            hi = mid
    n = max(0, lo - 1)
    return text[:n].rstrip() + suffix


def _title_marquee_strip(text: str, font: ImageFont.ImageFont, width: int, height: int) -> Image.Image:
    img = Image.new("L", (width, height), 255)
    d = ImageDraw.Draw(img)
    d.text((0, 0), text, font=font, fill=0)
    return img


def _title_marquee(
    *,
    text: str,
    font: ImageFont.ImageFont,
    width: int,
    height: int,
    now_s: float,
) -> Image.Image:
    base = Image.new("L", (width, height), 255)
    d = ImageDraw.Draw(base)
    tw = _text_width(d, text, font)
    if tw <= width:
        d.text((0, 0), text, font=font, fill=0)
        return base

    gap = 48
    speed = 26
    phase = (sum(ord(c) for c in text) % 500) / 500.0
    offset = int(((now_s * speed) + (phase * (tw + gap))) % (tw + gap))

    strip_w = tw + gap + width
    strip = Image.new("L", (strip_w, height), 255)
    sd = ImageDraw.Draw(strip)
    sd.text((0, 0), text, font=font, fill=0)
    sd.text((tw + gap, 0), text, font=font, fill=0)

    return strip.crop((offset, 0, offset + width, height))


def _render_stop(
    *,
    img: Image.Image,
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    col_w: int,
    h: int,
    padding: int,
    stop_title: str,
    departures: list[Departure],
    max_rows: int,
    font_row: ImageFont.ImageFont,
    font_icon: ImageFont.ImageFont,
    icon_size: int,
    row_h: int,
) -> int:
    title_h = 30
    title_img = _title_marquee(text=stop_title, font=font_row, width=col_w, height=title_h, now_s=time.time())
    img.paste(title_img, (x, y))
    y += 34

    shown = 0
    for dep in departures:
        if y + row_h > h - padding:
            break
        if shown >= max_rows:
            break

        _draw_icon(draw, x, y + 5, icon_size, dep.vehicle_type, font_icon)

        x_line = x + icon_size + 12
        draw.text((x_line, y + 6), dep.line, font=font_row, fill=0)

        x_dest = x_line + 60
        mins_text = _format_minutes(dep.countdown_min)
        mins_bbox = draw.textbbox((0, 0), mins_text, font=font_row)
        mins_w = mins_bbox[2] - mins_bbox[0]
        mins_x = x + col_w - mins_w
        draw.text((mins_x, y + 6), mins_text, font=font_row, fill=0)

        dest_max_w = mins_x - 10 - x_dest
        dest_text = _truncate_text(draw, dep.towards, font=font_row, max_w=dest_max_w)
        draw.text((x_dest, y + 6), dest_text, font=font_row, fill=0)

        y += row_h
        shown += 1

    y += 16
    return y


def render_dashboard(cfg: AppConfig, snapshot: Snapshot) -> Image.Image:
    w, h = cfg.display.width, cfg.display.height
    img = Image.new("L", (w, h), 255)
    draw = ImageDraw.Draw(img)

    font_title = _load_font(30)
    font_row = _load_font(24)
    font_icon = _load_font(22)
    font_small = _load_font(16)

    now_str = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")

    padding = 18
    y = padding

    draw.text((padding, y), "Vienna Departures", font=font_title, fill=0)
    ts_bbox = draw.textbbox((0, 0), now_str, font=font_small)
    ts_w = ts_bbox[2] - ts_bbox[0]
    draw.text((w - padding - ts_w, y + 10), now_str, font=font_small, fill=0)

    y += 46
    draw.line([padding, y, w - padding, y], fill=0, width=2)
    y += 16

    row_h = 40
    icon_size = 28

    col_w = w - 2 * padding
    max_rows_per_stop = 3
    for stop in snapshot.stops:
        y = _render_stop(
            img=img,
            draw=draw,
            x=padding,
            y=y,
            col_w=col_w,
            h=h,
            padding=padding,
            stop_title=stop.title,
            departures=stop.departures,
            max_rows=max_rows_per_stop,
            font_row=font_row,
            font_icon=font_icon,
            icon_size=icon_size,
            row_h=row_h,
        )
        if y > h - padding:
            break

    rot = cfg.display.rotation_degrees % 360
    if rot:
        img = img.rotate(rot, expand=False, fillcolor=255)

    return img
