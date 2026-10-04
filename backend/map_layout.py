import math

COLORS = {
    "line": "#36454F",
    "mile_marker": "#64748B",
    "speed": "#DC2626",
    "intersection": "#2563EB",
    "stream": "#0284C7",
    "asset": "#059669",
    "marker": "#D97706",
    "marker_label": "#92400E",
}

THEMES = {
    "classic": COLORS,
    "high_contrast": {
        "line": "#000000",
        "mile_marker": "#1F2937",
        "speed": "#C1121F",
        "intersection": "#1D3FBF",
        "stream": "#055A8C",
        "asset": "#03612C",
        "marker": "#9A3412",
        "marker_label": "#7C2D12",
    },
    "muted": {
        "line": "#57534E",
        "mile_marker": "#A8A29E",
        "speed": "#C97B63",
        "intersection": "#7C96AB",
        "stream": "#8FB8C8",
        "asset": "#8FAE8B",
        "marker": "#C9A227",
        "marker_label": "#8A6D1A",
    },
}


def get_theme(name, custom=None):
    if name == "custom":
        safe = {k: v for k, v in (custom or {}).items()
                if k in COLORS and isinstance(v, str) and v.startswith("#")}
        return {**COLORS, **safe}
    return THEMES.get(name, COLORS)


SUPS = "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079"


def _sup(n):
    return "".join(SUPS[int(d)] for d in str(n))

ICON_GLYPH = {
    "lodging": "L", "parking": "P", "food": "F", "viewpoint": "V",
    "star": "\u2605", "info": "i", "trailhead": "T", "fuel": "G",
    "camp": "C", "museum": "M", "medical": "+", "shop": "S",
}

ICON_LABELS = {
    "lodging": "Lodging", "parking": "Parking", "food": "Food", "viewpoint": "Viewpoint",
    "star": "Point of Interest", "info": "Info", "trailhead": "Trailhead", "fuel": "Fuel",
    "camp": "Campground", "museum": "Museum", "medical": "Medical", "shop": "Shop",
}

ASSET_GLYPH = {"hospital": "H", "airport": "A", "park": "P"}
ASSET_LABELS = {"hospital": "Hospital", "airport": "Airport", "park": "Park"}


def compute_pages(route, max_pages=2):
    """Pages never cross mile 0. Negative (from start landmark) pages first, descending from 0."""
    min_m, max_m = route["min_mile"], route["max_mile"]
    span_neg = max(0.0, -min_m)
    span_pos = max(0.0, max_m)
    total = span_neg + span_pos
    if total <= 0:
        return []
    max_pages = max(1, min(12, int(max_pages or 2)))
    if span_neg > 0.2 and span_pos > 0.2:
        max_pages = max(2, max_pages)
        neg_pages = max(1, round(max_pages * span_neg / total))
        pos_pages = max(1, max_pages - neg_pages)
    elif span_neg > 0.2:
        neg_pages, pos_pages = max_pages, 0
    else:
        neg_pages, pos_pages = 0, max_pages

    neg_block, pos_block = [], []
    if neg_pages:
        per = span_neg / neg_pages
        for i in range(neg_pages):
            neg_block.append({
                "direction": route.get("neg_direction") or "Outbound",
                "start_mile": -i * per,
                "end_mile": -(i + 1) * per,
            })
    if pos_pages:
        per = span_pos / pos_pages
        for i in range(pos_pages):
            pos_block.append({
                "direction": route.get("pos_direction") or "Outbound",
                "start_mile": i * per,
                "end_mile": (i + 1) * per,
            })
    # south/west-bound pages lead (guidebook convention: Page 1 Southbound, Page 2 Northbound)
    if neg_block and pos_block and pos_block[0]["direction"] in ("Southbound", "Westbound"):
        pages = pos_block + neg_block
    else:
        pages = neg_block + pos_block
    for idx, p in enumerate(pages):
        p["page_num"] = idx + 1
        p["span"] = abs(p["end_mile"] - p["start_mile"])
    return pages


def layout_labels(items, horizontal=True):
    """Width-aware lane stacking per side. Mutates items adding 'lane'. Returns crowded flag."""
    crowded = False
    lanes_end = {"above": [], "below": []}
    for it in sorted(items, key=lambda x: x["t"]):
        w = max(0.035, 0.0054 * len(str(it.get("label", "")))) if horizontal else 0.03
        it["w"] = round(w, 4)
        ends = lanes_end[it["side"]]
        placed = False
        for lane_i, last_end in enumerate(ends):
            if it["t"] - w / 2 >= last_end + 0.006:
                it["lane"] = lane_i
                ends[lane_i] = it["t"] + w / 2
                placed = True
                break
        if not placed:
            it["lane"] = len(ends)
            ends.append(it["t"] + w / 2)
            if it["lane"] > 3:
                crowded = True
    return crowded


def page_items(route, page, settings, markers):
    """All renderable items on a page with normalized t in [0,1]."""
    s, e = page["start_mile"], page["end_mile"]
    lo, hi = min(s, e), max(s, e)
    span = hi - lo or 1.0
    toggles = settings.get("toggles", {})

    def t_of(mile):
        return (mile - s) / (e - s)

    items = []
    if toggles.get("mile_markers", True):
        step_setting = str(settings.get("mile_step", "auto"))
        step = int(step_setting) if step_setting in ("1", "2", "5") else (1 if span <= 20 else (2 if span <= 45 else 5))
        m = math.ceil(lo)
        while m <= math.floor(hi):
            if lo - 0.01 <= m <= hi + 0.01:
                items.append({"kind": "mile_marker", "t": t_of(m), "mile": m,
                              "label": f"MI {abs(m):g}", "side": "below"})
            m += step
    for f in route.get("features", []):
        if not (lo - 0.02 <= f["mile"] <= hi + 0.02):
            continue
        if f["type"] == "intersection":
            if not toggles.get("intersections", True):
                continue
            if toggles.get("major_only", False) and not f.get("major"):
                continue
            items.append({"kind": "intersection", "t": t_of(f["mile"]), "mile": f["mile"],
                          "label": f["label"], "side": "above", "major": f.get("major", False)})
        elif f["type"] == "stream" and toggles.get("streams", True):
            items.append({"kind": "stream", "t": t_of(f["mile"]), "mile": f["mile"],
                          "label": f["label"], "side": "above"})
        elif f["type"] == "speed" and toggles.get("speed_limits", True):
            items.append({"kind": "speed", "t": t_of(f["mile"]), "mile": f["mile"],
                          "label": f["label"], "side": "below"})
        elif f["type"] == "asset" and toggles.get("assets", True):
            items.append({"kind": "asset", "t": t_of(f["mile"]), "mile": f["mile"],
                          "label": f["label"], "subtype": f.get("subtype"),
                          "offset_miles": f.get("offset_miles", 0), "side": "above"})
    for mk in markers or []:
        if not (lo - 0.02 <= mk["mile"] <= hi + 0.02):
            continue
        items.append({"kind": "marker", "marker_id": mk.get("id"), "t": t_of(mk["mile"]), "mile": mk["mile"],
                      "label": mk.get("label") or mk.get("icon", "POI"),
                      "icon": mk.get("icon", "star"), "mode": mk.get("mode", "online"),
                      "note": (mk.get("note") or "").strip(),
                      "color": mk.get("color") or "",
                      "offset_miles": mk.get("offset_miles", 0), "side": mk.get("side", "above")})
    for ins in settings.get("insets") or []:
        if lo - 0.02 <= ins["mile"] <= hi + 0.02:
            items.append({"kind": "inset", "t": t_of(ins["mile"]), "mile": ins["mile"],
                          "label": ins["label"], "side": "below"})
    # zero point (start pin renders as a map pin instead of the generic flag)
    if lo <= 0 <= hi:
        if route.get("has_start_pin"):
            items.append({"kind": "pin", "pin": "start", "t": t_of(0), "mile": 0,
                          "label": route.get("zero_label", "Start"), "side": "above"})
        else:
            items.append({"kind": "zero", "t": t_of(0), "mile": 0,
                          "label": route.get("zero_label", "Start"), "side": "above"})
    if route.get("has_end_pin"):
        em = route.get("max_mile", 0)
        if lo - 0.02 <= em <= hi + 0.02:
            items.append({"kind": "pin", "pin": "end", "t": t_of(em), "mile": em,
                          "label": route.get("end_label") or "End pin", "side": "above"})

    # footnote numbering for markers with notes
    footnotes = []
    for it in sorted([i for i in items if i["kind"] == "marker" and i.get("note")], key=lambda x: x["t"]):
        num = len(footnotes) + 1
        footnotes.append({"num": num, "label": it["label"], "note": it["note"][:140]})
        it["label"] = f"{it['label']}{_sup(num)}"

    horizontal = settings.get("orientation", "landscape") == "landscape"
    crowded = layout_labels(items, horizontal)
    return items, crowded, footnotes


def page_zooms(route, page, settings, markers):
    """Detail (zoom) boxes whose mile range intersects this page. Max 2 per page."""
    out = []
    s, e = page["start_mile"], page["end_mile"]
    lo, hi = min(s, e), max(s, e)
    zmarkers = [{**m, "note": ""} for m in (markers or [])]
    for zb in (settings.get("zoom_boxes") or []):
        try:
            a, b = float(zb.get("start_mile")), float(zb.get("end_mile"))
        except (TypeError, ValueError):
            continue
        zlo, zhi = max(min(a, b), lo), min(max(a, b), hi)
        if zhi - zlo < 0.05:
            continue
        zs, ze = (zlo, zhi) if e >= s else (zhi, zlo)
        zpage = {"start_mile": zs, "end_mile": ze, "page_num": page["page_num"],
                 "direction": page["direction"], "span": zhi - zlo}
        zsettings = {**settings, "insets": [], "mile_step": "auto", "zoom_boxes": []}
        zitems, _, _ = page_items(route, zpage, zsettings, zmarkers)
        zitems = [i for i in zitems if i["kind"] != "inset"]
        for it in zitems:
            it["lane"] = min(it.get("lane", 0), 2)
        t0 = (zs - s) / (e - s)
        t1 = (ze - s) / (e - s)
        out.append({"label": (zb.get("label") or "").strip(), "start_mile": zs, "end_mile": ze,
                    "t0": round(min(t0, t1), 4), "t1": round(max(t0, t1), 4), "items": zitems})
        if len(out) == 2:
            break
    return out


def page_elevation(route, page, threshold=5.0):
    elevs = route.get("elevations") or []
    if len(elevs) < 2:
        return None
    s, e = page["start_mile"], page["end_mile"]
    lo, hi = min(s, e), max(s, e)
    pts = [p for p in elevs if lo - 0.5 <= p["mile"] <= hi + 0.5]
    if len(pts) < 2:
        return None
    out = sorted(
        [{"t": max(0.0, min(1.0, (p["mile"] - s) / (e - s))), "ft": p["ft"], "mile": p["mile"]} for p in pts],
        key=lambda x: x["t"],
    )
    fts = [p["ft"] for p in out]

    # steepest-grade callouts (>= threshold % sustained), top 3 per page
    runs = []
    cur = None
    for a, b in zip(out, out[1:]):
        run = abs(b["mile"] - a["mile"])
        if run < 0.02:
            continue
        g = (b["ft"] - a["ft"]) / (run * 5280) * 100
        if abs(g) >= threshold:
            if cur and (a["t"] - cur["end_t"]) < 0.02 and (g > 0) == cur["up"]:
                cur["end_t"] = b["t"]
                cur["grade"] = max(cur["grade"], abs(g))
            else:
                cur = {"start_t": a["t"], "end_t": b["t"], "grade": abs(g), "up": g > 0}
                runs.append(cur)
    runs.sort(key=lambda r: -r["grade"])
    steep = []
    for r in runs:
        mid = (r["start_t"] + r["end_t"]) / 2
        if any(abs(mid - s["t"]) < 0.08 for s in steep):
            continue
        steep.append({"t": round(mid, 4), "grade": round(r["grade"], 1), "up": r["up"]})
        if len(steep) == 3:
            break
    return {"points": [{"t": p["t"], "ft": p["ft"]} for p in out],
            "min_ft": min(fts), "max_ft": max(fts), "steep": steep}


def page_path(route, page, smoothing=40):
    """True-shape path for a page: [{t, x, y}] with x in [0,1] along axis, y perpendicular (u units)."""
    pl = route.get("polyline") or []
    s, e = page["start_mile"], page["end_mile"]
    lo, hi = min(s, e), max(s, e)
    pts = [p for p in pl if lo - 0.02 <= p["mile"] <= hi + 0.02]
    if len(pts) < 3:
        return None
    k = math.cos(math.radians(pts[0]["lat"]))
    raw = sorted(((p["mile"] - s) / (e - s), p["lon"] * k, p["lat"]) for p in pts)
    n = 120
    rs, j = [], 0
    for i in range(n):
        t = i / (n - 1)
        while j < len(raw) - 2 and raw[j + 1][0] < t:
            j += 1
        a, b = raw[j], raw[j + 1]
        f = 0.0 if b[0] == a[0] else max(0.0, min(1.0, (t - a[0]) / (b[0] - a[0])))
        rs.append([t, a[1] + f * (b[1] - a[1]), a[2] + f * (b[2] - a[2])])
    win = 1 + 2 * int(round(max(0, min(100, smoothing or 0)) / 100 * 12))
    if win > 1:
        half = win // 2
        for col in (1, 2):
            vals = [r[col] for r in rs]
            for i in range(n):
                a0, a1 = max(0, i - half), min(n, i + half + 1)
                rs[i][col] = sum(vals[a0:a1]) / (a1 - a0)
    x0, y0 = rs[0][1], rs[0][2]
    ang = math.atan2(rs[-1][2] - y0, rs[-1][1] - x0)
    ca, sa = math.cos(-ang), math.sin(-ang)
    rot = [(t, (x - x0) * ca - (y - y0) * sa, (x - x0) * sa + (y - y0) * ca) for t, x, y in rs]
    xmin, xmax = min(r[1] for r in rot), max(r[1] for r in rot)
    span = (xmax - xmin) or 1e-9
    norm = [(t, (x - xmin) / span, y / span) for t, x, y in rot]
    ymax = max(abs(y) for _, _, y in norm) or 1e-9
    yscale = min(1.0, 0.10 / ymax)
    return [{"t": round(t, 4), "x": round(x, 4), "y": round(y * yscale, 4)} for t, x, y in norm]


def _page_bearing(route, page):
    pl = route.get("polyline") or []
    if len(pl) < 2:
        return None
    from geometry import bearing_deg

    def pt_at(m):
        for p in pl:
            if p["mile"] >= m:
                return (p["lat"], p["lon"])
        return (pl[-1]["lat"], pl[-1]["lon"])

    a, b = pt_at(page["start_mile"]), pt_at(page["end_mile"])
    if a == b:
        return None
    return round(bearing_deg(a, b), 1)


def build_page(route, page, settings, markers):
    items, crowded, footnotes = page_items(route, page, settings, markers)
    elevation = None
    if settings.get("toggles", {}).get("elevation", True):
        try:
            threshold = max(0.5, float(settings.get("grade_threshold", 5) or 5))
        except (TypeError, ValueError):
            threshold = 5.0
        elevation = page_elevation(route, page, threshold)
    caption = (settings.get("page_notes") or {}).get(str(page["page_num"]), "").strip()[:160]

    glyphs = [f"{ICON_GLYPH.get(i, '?')} = {ICON_LABELS.get(i, i.title())}"
              for i in sorted({it["icon"] for it in items if it["kind"] == "marker"})]
    glyphs += [f"{ASSET_GLYPH.get(s, '?')} = {ASSET_LABELS.get(s, s.title())}"
               for s in sorted({it.get("subtype") for it in items if it["kind"] == "asset"} - {None})]
    glyph_lines = ["  \u00b7  ".join(glyphs[i:i + 3]) for i in range(0, min(len(glyphs), 6), 3)]

    path = None
    if settings.get("view_mode") == "true":
        path = page_path(route, page, settings.get("smoothing", 40))
    bearing = _page_bearing(route, page) if settings.get("toggles", {}).get("compass", True) else None
    zooms = page_zooms(route, page, settings, markers) if settings.get("zoom_boxes") else []
    return {**page, "items": items, "crowded": crowded, "footnotes": footnotes,
            "elevation": elevation, "caption": caption, "glyph_lines": glyph_lines,
            "path": path, "bearing": bearing, "zooms": zooms}
