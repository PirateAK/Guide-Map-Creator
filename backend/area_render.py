import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from area_builder import POI_LABELS
from map_layout import COLORS, ICON_GLYPH, get_theme

PAGE_SIZES = {"letter": (8.5, 11.0), "book": (6.0, 9.0), "tabloid": (11.0, 17.0), "archd": (24.0, 36.0)}

ROAD_STYLE = {
    "major": {"lw": 2.6, "key": "line"},
    "minor": {"lw": 1.3, "color": "#94A3B8"},
    "service": {"lw": 0.7, "color": "#CBD5E1"},
    "trail": {"lw": 1.1, "key": "asset", "ls": (0, (3, 2))},
}


def render_area_pdf(area, settings, markers):
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        emit_area_page(pdf, area, settings, markers)
    buf.seek(0)
    return buf.read()


def emit_area_page(pdf, area, settings, markers):
    from pdf_render import _rc
    size = PAGE_SIZES.get(settings.get("page_size", "letter"), PAGE_SIZES["letter"])
    landscape = settings.get("orientation", "landscape") == "landscape"
    figsize = (size[1], size[0]) if landscape else size
    C = get_theme(settings.get("theme", "classic"), settings.get("custom_theme"))
    with _rc(settings):
        fig = _render_area(area, settings, markers or [], figsize, C)
    pdf.savefig(fig)
    plt.close(fig)


def _nice_scale(width_ft):
    candidates = [L for L in (100, 200, 500, 1000, 2640, 5280, 10560) if L / width_ft <= 0.28]
    return candidates[-1] if candidates else 100


def _render_area(area, settings, markers, figsize, C=COLORS):
    fig = plt.figure(figsize=figsize)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    w, h = figsize
    sc = max(1.0, min(w, h) / 8.5)

    def pt(x):
        return x * sc

    fig.text(0.05, 0.965, settings.get("area_title") or area["title"], fontsize=pt(15), fontweight="bold", color="#0F172A")
    sub = settings.get("area_subtitle") or ("Area map \u2022 " + ("Park & trails" if area["mode"] == "park" else "Streets & detail"))
    fig.text(0.05, 0.935, sub, fontsize=pt(9), color="#475569")
    fig.text(0.95, 0.965, area.get("region", ""), fontsize=pt(9), color="#64748B", ha="right")

    # fit the data box (1 x aspect, in page-inch space) into the drawing rect
    aspect = area["aspect"] or 1.0
    rx0, rx1, ry0, ry1 = 0.05, 0.95, 0.09, 0.90
    avail_w_in = (rx1 - rx0) * w
    avail_h_in = (ry1 - ry0) * h
    s_in = min(avail_w_in / 1.0, avail_h_in / aspect)
    sx = s_in / w
    sy = s_in / h
    ox = rx0 + ((rx1 - rx0) - sx) / 2
    oy = ry0 + ((ry1 - ry0) - sy * aspect) / 2

    def XY(x, y):
        return ox + x * sx, oy + y * sy

    clip = plt.Rectangle((ox, oy), sx, sy * aspect, facecolor="#F8FAFC", edgecolor="#CBD5E1",
                         lw=0.8 * sc, zorder=0)
    ax.add_patch(clip)

    def plot(pts, zorder, **kw):
        if len(pts) < 2:
            return
        xs, ys = zip(*[XY(p[0], p[1]) for p in pts])
        ln, = ax.plot(xs, ys, zorder=zorder, solid_capstyle="round", **kw)
        ln.set_clip_path(clip)

    for b in (area.get("buildings") or []):
        if len(b["pts"]) < 3:
            continue
        bxs, bys = zip(*[XY(p[0], p[1]) for p in b["pts"]])
        bpoly = plt.Polygon(list(zip(bxs, bys)), facecolor="#E2E8F0", edgecolor="#CBD5E1", lw=0.3 * sc, zorder=1)
        bpoly.set_clip_path(clip)
        ax.add_patch(bpoly)
    for ring in (area.get("boundary") or []):
        xs, ys = zip(*[XY(p[0], p[1]) for p in ring])
        poly = plt.Polygon(list(zip(xs, ys)), facecolor=C["asset"], alpha=0.08,
                           edgecolor=C["asset"], lw=1.2 * sc, ls=(0, (4, 2)), zorder=1)
        poly.set_clip_path(clip)
        ax.add_patch(poly)
    for wp in area.get("water_polys", []):
        if len(wp["pts"]) < 3:
            continue
        xs, ys = zip(*[XY(p[0], p[1]) for p in wp["pts"]])
        poly = plt.Polygon(list(zip(xs, ys)), facecolor=C["stream"], alpha=0.25, edgecolor="none", zorder=1)
        poly.set_clip_path(clip)
        ax.add_patch(poly)
    for wl in area.get("water_lines", []):
        plot(wl["pts"], 2, color=C["stream"], lw=1.0 * sc, alpha=0.8)

    order = ["service", "trail", "minor", "major"]
    for kind in order:
        st = ROAD_STYLE[kind]
        color = st.get("color") or C[st["key"]]
        for rd in area.get("roads", []):
            if rd["kind"] != kind:
                continue
            plot(rd["pts"], 3 if kind != "major" else 4, color=color, lw=st["lw"] * sc, ls=st.get("ls", "-"))

    for lb in area.get("labels", []):
        x, y = XY(lb["x"], lb["y"])
        if not (ox <= x <= ox + sx and oy <= y <= oy + sy * aspect):
            continue
        ax.text(x, y, lb["text"], fontsize=pt(5.2 if lb["kind"] != "major" else 6.2),
                color="#334155" if lb["kind"] != "trail" else C["asset"],
                style="italic" if lb["kind"] == "trail" else "normal",
                ha="center", va="center", zorder=6,
                bbox=dict(facecolor="white", alpha=0.65, edgecolor="none", pad=0.6))

    from area_builder import POI_DEFS
    poi_glyph = {kd: gl for kd, gl, _ in POI_DEFS}
    for p in area.get("pois", []):
        x, y = XY(p["x"], p["y"])
        ax.scatter([x], [y], s=52 * sc * sc, facecolor=C["asset"], edgecolor="white", lw=0.9 * sc, zorder=7)
        ax.text(x, y, poi_glyph.get(p["kind"], "?"), fontsize=pt(4.8), color="white",
                ha="center", va="center", fontweight="bold", zorder=8)

    notes = []
    for mk in markers:
        x, y = XY(mk["x"], mk["y"])
        c = mk.get("color") or C["marker"]
        ax.scatter([x], [y], s=95 * sc * sc, facecolor=c, edgecolor="white", lw=1.2 * sc, zorder=9)
        ax.text(x, y, ICON_GLYPH.get(mk.get("icon"), "\u2605"), fontsize=pt(5.8), color="white",
                ha="center", va="center", fontweight="bold", zorder=10)
        label = mk.get("label") or ""
        if mk.get("note"):
            notes.append({"num": len(notes) + 1, "label": label or "Marker", "note": mk["note"][:140]})
            label = f"{label}*" if label else "*"
        if label:
            ax.text(x, y + 0.016, label, fontsize=pt(6.4), color=mk.get("color") or C["marker_label"],
                    fontweight="bold", ha="center", va="bottom", zorder=10,
                    bbox=dict(facecolor="white", alpha=0.65, edgecolor="none", pad=0.5))

    # legend
    kinds_present = {r["kind"] for r in area.get("roads", [])}
    entries = []
    if "major" in kinds_present:
        entries.append((C["line"], "Major roads"))
    if "minor" in kinds_present or "service" in kinds_present:
        entries.append(("#94A3B8", "Streets"))
    if "trail" in kinds_present:
        entries.append((C["asset"], "Trails / paths"))
    if area.get("water_lines") or area.get("water_polys"):
        entries.append((C["stream"], "Water"))
    if markers:
        entries.append((C["marker"], "Custom markers"))
    poi_kinds = sorted({p["kind"] for p in area.get("pois", [])})
    glyph_line = "  \u00b7  ".join(f"{poi_glyph[k]} = {POI_LABELS[k]}" for k in poi_kinds[:5])
    bh = 0.035 + 0.026 * len(entries) + (0.024 if glyph_line else 0)
    ax.add_patch(plt.Rectangle((0.045, 0.028), 0.27, bh, facecolor="white", edgecolor="#CBD5E1",
                               lw=0.8 * sc, zorder=11))
    ax.text(0.057, 0.028 + bh - 0.020, "LEGEND", fontsize=pt(6.2), fontweight="bold", color="#0F172A", zorder=12)
    for i, (c, label) in enumerate(entries):
        ey = 0.028 + bh - 0.042 - i * 0.026
        ax.add_patch(plt.Rectangle((0.057, ey - 0.004), 0.013, 0.010, facecolor=c, zorder=12))
        ax.text(0.077, ey, label, fontsize=pt(5.4), color="#334155", va="center", zorder=12)
    if glyph_line:
        ax.text(0.057, 0.038, glyph_line, fontsize=pt(4.9), color="#64748B", zorder=12)

    # scale bar
    L = _nice_scale(area["width_ft"] or 1000)
    frac = L / area["width_ft"]
    bx1 = ox + sx - 0.012
    bx0 = bx1 - frac * sx
    by = oy + 0.018
    ax.plot([bx0, bx1], [by, by], color="#334155", lw=1.6 * sc, zorder=12)
    for xx in (bx0, bx1):
        ax.plot([xx, xx], [by - 0.004, by + 0.004], color="#334155", lw=1.2 * sc, zorder=12)
    label = f"{L / 5280:g} mi" if L >= 2640 else f"{L:,} ft"
    ax.text((bx0 + bx1) / 2, by + 0.008, label, fontsize=pt(5.6), color="#334155", ha="center", zorder=12)

    # north arrow (north-up)
    cx, cy = ox + sx - 0.028, oy + sy * aspect - 0.028 * (w / h)
    from matplotlib.patches import Ellipse
    r_in = 0.22
    ax.add_patch(Ellipse((cx, cy), 2 * r_in / w, 2 * r_in / h, facecolor="white",
                         edgecolor="#CBD5E1", lw=0.8 * sc, zorder=12))
    ax.annotate("", xy=(cx, cy + 0.14 / h), xytext=(cx, cy - 0.14 / h),
                arrowprops=dict(arrowstyle="-|>", color="#334155", lw=1.0 * sc, mutation_scale=8 * sc), zorder=13)
    ax.text(cx, cy + 0.25 / h, "N", fontsize=pt(6), fontweight="bold", color="#334155",
            ha="center", va="center", zorder=13)

    if notes:
        row_h = 0.024
        nb = 0.032 + len(notes[:6]) * row_h
        ax.add_patch(plt.Rectangle((0.60, 0.028), 0.355, nb, facecolor="white", edgecolor="#CBD5E1",
                                   lw=0.8 * sc, zorder=11))
        ax.text(0.612, 0.028 + nb - 0.018, "NOTES", fontsize=pt(6.2), fontweight="bold", color="#0F172A", zorder=12)
        for i, fn in enumerate(notes[:6]):
            txt = f"{fn['num']}. {fn['label']} \u2014 {fn['note']}"
            if len(txt) > 92:
                txt = txt[:89] + "\u2026"
            ax.text(0.612, 0.028 + nb - 0.036 - i * row_h, txt, fontsize=pt(5.2), color="#334155", zorder=12)

    note = (settings.get("legend_note") or "").strip()[:90]
    if note:
        fig.text(0.5, 0.012, note, fontsize=pt(5.6), color="#64748B", ha="center", style="italic")
    return fig
