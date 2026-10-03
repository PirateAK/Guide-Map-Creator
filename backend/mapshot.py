"""Server-side OSM tile stitching -> JPEG data URL with pins drawn on top."""
import base64
import io
import math
from concurrent.futures import ThreadPoolExecutor

import requests
from PIL import Image, ImageDraw, ImageFont

TILE = 256
TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
UA = {"User-Agent": "GuideMapCreator/1.0 (map view capture)"}
PIN_COLORS = {"start": "#059669", "end": "#DC2626", "center": "#2563EB"}
PIN_LABELS = {"start": "START", "end": "END", "center": "CENTER"}


def _font(size):
    try:
        from matplotlib import font_manager
        return ImageFont.truetype(font_manager.findfont("DejaVu Sans"), size)
    except Exception:
        return ImageFont.load_default()


def _global_px(lat, lon, zoom):
    scale = TILE * (2 ** zoom)
    x = (lon + 180.0) / 360.0 * scale
    siny = math.sin(math.radians(max(min(lat, 85.05), -85.05)))
    y = (0.5 - math.log((1 + siny) / (1 - siny)) / (4 * math.pi)) * scale
    return x, y


def _fetch_tile(z, x, y):
    n = 2 ** z
    if y < 0 or y >= n:
        return None
    x = x % n
    try:
        r = requests.get(TILE_URL.format(z=z, x=x, y=y), headers=UA, timeout=20)
        r.raise_for_status()
        return Image.open(io.BytesIO(r.content)).convert("RGB")
    except Exception:
        return None


def _draw_pin(draw, px, py, key, font):
    color = PIN_COLORS.get(key, "#2563EB")
    cx, cy = px, py - 24
    draw.polygon([(cx - 9, cy + 4), (cx + 9, cy + 4), (px, py)], fill=color)
    draw.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=color, outline="#ffffff", width=2)
    draw.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill="#ffffff")
    label = PIN_LABELS.get(key, key.upper())
    tw = draw.textlength(label, font=font)
    bx0, by0 = cx - tw / 2 - 5, cy - 32
    draw.rounded_rectangle([bx0, by0, bx0 + tw + 10, by0 + 16], radius=7, fill=color)
    draw.text((bx0 + 5, by0 + 2), label, fill="#ffffff", font=font)


def _draw_north(draw, width, font):
    cx, cy = width - 30, 32
    draw.ellipse([cx - 17, cy - 17, cx + 17, cy + 17], fill="#ffffff", outline="#64748b")
    draw.polygon([(cx, cy - 12), (cx - 6, cy + 3), (cx, cy - 1), (cx + 6, cy + 3)], fill="#1e293b")
    tw = draw.textlength("N", font=font)
    draw.text((cx - tw / 2, cy + 3), "N", fill="#1e293b", font=font)


_SCALE_CANDS = [(100, "ft"), (250, "ft"), (500, "ft"), (1000, "ft"), (2000, "ft"),
                (0.5, "mi"), (1, "mi"), (2, "mi"), (5, "mi"), (10, "mi"), (25, "mi"),
                (50, "mi"), (100, "mi"), (250, "mi"), (500, "mi")]


def _draw_scalebar(draw, lat, zoom, width, height, font):
    mpp = 40075016.686 * math.cos(math.radians(lat)) / (TILE * (2 ** zoom))
    best = None
    for v, unit in _SCALE_CANDS:
        meters = v * (0.3048 if unit == "ft" else 1609.344)
        px = meters / mpp
        if px <= width * 0.3:
            best = (v, unit, px)
    if not best:
        return
    v, unit, px = best
    label = f"{v:g} {unit}"
    x0, y1 = 12, height - 14
    draw.rectangle([x0 - 5, y1 - 24, x0 + px + 10 + draw.textlength(label, font=font), y1 + 6], fill="#ffffff")
    draw.line([x0, y1, x0 + px, y1], fill="#1e293b", width=2)
    draw.line([x0, y1 - 6, x0, y1], fill="#1e293b", width=2)
    draw.line([x0 + px, y1 - 6, x0 + px, y1], fill="#1e293b", width=2)
    draw.text((x0 + px + 6, y1 - 13), label, fill="#1e293b", font=font)


def render_mapshot(lat, lon, zoom, width, height, pins, decorations=True):
    zoom = max(1, min(19, int(round(zoom))))
    width = max(200, min(1600, int(width)))
    height = max(200, min(1600, int(height)))
    cx, cy = _global_px(lat, lon, zoom)
    left, top = cx - width / 2, cy - height / 2
    tx0, ty0 = int(left // TILE), int(top // TILE)
    tx1, ty1 = int((left + width) // TILE), int((top + height) // TILE)

    img = Image.new("RGB", (width, height), "#d9e2e9")
    coords = [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    with ThreadPoolExecutor(max_workers=8) as ex:
        tiles = list(ex.map(lambda c: _fetch_tile(zoom, c[0], c[1]), coords))
    got = 0
    for (tx, ty), tile in zip(coords, tiles):
        if tile is None:
            continue
        got += 1
        img.paste(tile, (int(tx * TILE - left), int(ty * TILE - top)))
    if got == 0:
        raise RuntimeError("No map tiles could be downloaded — check the internet connection")

    draw = ImageDraw.Draw(img)
    pin_font = _font(11)
    for key in ("center", "start", "end"):
        p = (pins or {}).get(key)
        if not p:
            continue
        px, py = _global_px(p["lat"], p["lon"], zoom)
        px, py = px - left, py - top
        if -20 <= px <= width + 20 and -20 <= py <= height + 20:
            _draw_pin(draw, px, py, key, pin_font)

    attr = "© OpenStreetMap contributors"
    attr_font = _font(10)
    if decorations:
        deco_font = _font(12)
        _draw_north(draw, width, deco_font)
        _draw_scalebar(draw, lat, zoom, width, height, deco_font)
    tw = draw.textlength(attr, font=attr_font)
    draw.rectangle([width - tw - 10, height - 17, width, height], fill=(255, 255, 255, 200))
    draw.text((width - tw - 5, height - 15), attr, fill="#475569", font=attr_font)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    data_url = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    return data_url, width, height
