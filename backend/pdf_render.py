import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from map_layout import COLORS, ICON_GLYPH, compute_pages, page_items

PAGE_SIZES = {"letter": (8.5, 11.0), "book": (6.0, 9.0), "tabloid": (11.0, 17.0), "archd": (24.0, 36.0)}
ASSET_GLYPH = {"hospital": "H", "airport": "A", "park": "P"}


def render_pdf(route, settings, markers):
    size = PAGE_SIZES.get(settings.get("page_size", "letter"), PAGE_SIZES["letter"])
    landscape = settings.get("orientation", "landscape") == "landscape"
    figsize = (size[1], size[0]) if landscape else size
    pages = compute_pages(route, settings.get("max_pages", 2))
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        if settings.get("include_cover", True):
            fig = _render_cover(route, figsize, len(pages))
            pdf.savefig(fig)
            plt.close(fig)
        for page in pages:
            fig = _render_page(route, page, settings, markers, figsize, landscape, len(pages))
            pdf.savefig(fig)
            plt.close(fig)
    buf.seek(0)
    return buf.read()


def _render_cover(route, figsize, n_pages):
    from datetime import datetime, timezone
    fig = plt.figure(figsize=figsize)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    sc = max(1.0, min(figsize) / 8.5)

    def pt(x):
        return x * sc

    fig.text(0.5, 0.72, "L I N E A R   G U I D E   M A P", fontsize=pt(10), color="#64748B",
             ha="center", family="DejaVu Sans")
    fig.text(0.5, 0.635, route["road_name"], fontsize=pt(26), fontweight="bold", color="#0F172A", ha="center")
    fig.text(0.5, 0.585, route.get("region", ""), fontsize=pt(12), color="#475569", ha="center")

    # schematic motif with zero point
    x0, x1, y = 0.14, 0.86, 0.47
    ax.plot([x0, x1], [y, y], color=COLORS["line"], lw=5 * sc, solid_capstyle="round")
    span = route["max_mile"] - route["min_mile"] or 1
    frac = (0 - route["min_mile"]) / span
    zx = x0 + frac * (x1 - x0)
    ax.scatter([zx], [y], s=170 * sc * sc, facecolor="white", edgecolor=COLORS["line"], lw=2.4 * sc, zorder=5)
    ax.text(zx, y - 0.035, f"MILE 0 \u2022 {route.get('zero_label', 'Start')}", fontsize=pt(8),
            color="#0F172A", ha="center", fontweight="bold")
    for xx in (x0, x1):
        ax.plot([xx, xx], [y - 0.012, y + 0.012], color=COLORS["line"], lw=2 * sc)
    if route.get("neg_direction"):
        ax.text(x0, y + 0.03, f"\u25c0 {route['neg_direction']}", fontsize=pt(8), color="#475569", ha="left")
    if route.get("pos_direction"):
        ax.text(x1, y + 0.03, f"{route['pos_direction']} \u25b6", fontsize=pt(8), color="#475569", ha="right")

    stats = f"{route['total_miles']:.1f} miles  \u2022  {n_pages} map page{'s' if n_pages != 1 else ''}  \u2022  Mile 0 at {route.get('zero_label', 'Start')}"
    fig.text(0.5, 0.36, stats, fontsize=pt(10), color="#334155", ha="center")
    date_str = datetime.now(timezone.utc).strftime("%B %-d, %Y")
    fig.text(0.5, 0.08, f"Generated {date_str}  \u2022  Map data \u00a9 OpenStreetMap contributors",
             fontsize=pt(7.5), color="#94A3B8", ha="center")
    return fig


def _render_page(route, page, settings, markers, figsize, landscape, n_pages):
    fig = plt.figure(figsize=figsize)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    w, h = figsize
    aspect = w / h
    sc = max(1.0, min(w, h) / 8.5)

    def pt(x):
        return x * sc

    items, crowded = page_items(route, page, settings, markers)

    if landscape:
        m0, m1 = 0.07, 0.93
        line_u = 0.5

        def xy(t, u):
            return m0 + t * (m1 - m0), line_u + u
        ha_rot = 0
    else:
        m0, m1 = 0.88, 0.12
        line_u = 0.5

        def xy(t, u):
            return line_u + u / aspect * 0.75, m0 + t * (m1 - m0)
        ha_rot = 0

    # header
    fig.text(0.05, 0.965, route["road_name"], fontsize=pt(15), fontweight="bold", color="#0F172A", family="DejaVu Sans")
    lo, hi = sorted([page["start_mile"], page["end_mile"]])
    sub = f"Page {page['page_num']} of {n_pages}  \u2022  {page['direction']}  \u2022  Mile {abs(page['start_mile']):.1f} \u2192 {abs(page['end_mile']):.1f}"
    fig.text(0.05, 0.935, sub, fontsize=pt(9), color="#475569")
    fig.text(0.95, 0.965, route.get("region", ""), fontsize=pt(9), color="#64748B", ha="right")

    # route line
    p_start, p_end = xy(0, 0), xy(1, 0)
    ax.plot([p_start[0], p_end[0]], [p_start[1], p_end[1]], color=COLORS["line"], lw=5 * sc,
            solid_capstyle="round", zorder=2)

    def draw_perp(t, u1, u2, color, lw=0.8 * sc, ls="-"):
        a, b = xy(t, u1), xy(t, u2)
        ax.plot([a[0], b[0]], [a[1], b[1]], color=color, lw=lw, ls=ls, zorder=1)

    lane_step = 0.052 if landscape else 0.045
    base = 0.055

    for it in sorted(items, key=lambda i: i["t"]):
        t = max(0.0, min(1.0, it["t"]))
        kind = it["kind"]
        sgn = 1 if it["side"] == "above" else -1
        lane = it.get("lane", 0)
        u_lab = sgn * (base + lane * lane_step)
        lx, ly = xy(t, u_lab)
        if landscape:
            ha, va = "center", ("bottom" if sgn > 0 else "top")
        else:
            ha, va = ("left" if sgn > 0 else "right"), "center"

        if kind == "mile_marker":
            draw_perp(t, -0.012, 0.012, COLORS["mile_marker"], lw=1.2 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(6), color=COLORS["mile_marker"], ha=ha, va=va,
                    family="DejaVu Sans")
            continue
        if kind == "zero":
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=130 * sc * sc, facecolor="white", edgecolor=COLORS["line"], lw=2.2 * sc, zorder=5)
            draw_perp(t, 0, u_lab * 0.82, COLORS["line"], lw=0.9 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(8.5), fontweight="bold", color="#0F172A", ha=ha, va=va)
            continue
        if kind == "intersection":
            c = COLORS["intersection"]
            px, py = xy(t, 0)
            sz = 60 if it.get("major") else 34
            ax.scatter([px], [py], s=sz * sc * sc, facecolor="white", edgecolor=c, lw=1.6 * sc, zorder=4)
            if lane > 0 or True:
                draw_perp(t, 0.012, u_lab * 0.88, c, lw=0.6 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(7 if it.get("major") else 6.2), color=c,
                    fontweight="bold" if it.get("major") else "normal", ha=ha, va=va)
        elif kind == "stream":
            c = COLORS["stream"]
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=30 * sc * sc, marker="D", facecolor=c, edgecolor="white", lw=0.8 * sc, zorder=4)
            draw_perp(t, 0.012, u_lab * 0.88, c, lw=0.6 * sc, ls=(0, (2, 2)))
            ax.text(lx, ly, it["label"], fontsize=pt(6.2), color=c, style="italic", ha=ha, va=va)
        elif kind == "speed":
            c = COLORS["speed"]
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=36 * sc * sc, marker="s", facecolor=c, edgecolor="white", lw=0.8 * sc, zorder=4)
            draw_perp(t, -0.012, u_lab * 0.88, c, lw=0.6 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(6.4), color=c, fontweight="bold", ha=ha, va=va)
        elif kind == "asset":
            c = COLORS["asset"]
            off = min(it.get("offset_miles", 0) or 0, 1.0)
            u_pt = sgn * (0.02 + off * 0.035) if off > 0.05 else 0
            px, py = xy(t, u_pt)
            draw_perp(t, 0, u_pt, c, lw=0.8 * sc, ls=(0, (2, 2)))
            ax.scatter([px], [py], s=70 * sc * sc, facecolor=c, edgecolor="white", lw=1.0 * sc, zorder=4)
            ax.text(px, py, ASSET_GLYPH.get(it.get("subtype"), "A"), fontsize=pt(5.5), color="white",
                    ha="center", va="center", fontweight="bold", zorder=5)
            draw_perp(t, u_pt + sgn * 0.012, u_lab * 0.9, c, lw=0.5 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(6.2), color=c, ha=ha, va=va)
        elif kind == "marker":
            c = COLORS["marker"]
            offline = it.get("mode") == "offline"
            off = min(it.get("offset_miles", 0) or 0.3, 1.5)
            u_pt = sgn * (0.025 + off * 0.03) if offline else 0
            if offline:
                draw_perp(t, 0, u_pt, c, lw=1.1 * sc)
            px, py = xy(t, u_pt)
            ax.scatter([px], [py], s=88 * sc * sc, facecolor=c, edgecolor="white", lw=1.2 * sc, zorder=5)
            ax.text(px, py, ICON_GLYPH.get(it.get("icon"), "\u2605"), fontsize=pt(5.8), color="white",
                    ha="center", va="center", fontweight="bold", zorder=6)
            draw_perp(t, u_pt + sgn * 0.014, u_lab * 0.9, c, lw=0.5 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(6.6), color="#92400E", fontweight="bold", ha=ha, va=va)

    _draw_legend(fig, ax, landscape, sc)
    if crowded:
        fig.text(0.5, 0.015, "Dense page \u2014 consider increasing the page count for readability.",
                 fontsize=pt(6.5), color="#B45309", ha="center", style="italic")
    return fig


def _draw_legend(fig, ax, landscape, sc=1.0):
    def pt(x):
        return x * sc

    entries = [
        (COLORS["mile_marker"], "Mile Markers"),
        (COLORS["speed"], "MPH Changes"),
        (COLORS["intersection"], "Named Roads / Intersections"),
        (COLORS["stream"], "Water Crossings"),
        (COLORS["asset"], "Airports / Hospitals / Parks"),
        (COLORS["marker"], "Custom Markers"),
    ]
    x0, y0 = (0.045, 0.045) if landscape else (0.045, 0.035)
    bw, bh = (0.26, 0.145) if landscape else (0.42, 0.115)
    ax.add_patch(plt.Rectangle((x0, y0), bw, bh, facecolor="white", edgecolor="#CBD5E1",
                               lw=0.8 * sc, zorder=8))
    ax.text(x0 + 0.012, y0 + bh - 0.022, "LEGEND", fontsize=pt(6.5), fontweight="bold",
            color="#0F172A", zorder=9)
    for i, (c, label) in enumerate(entries):
        col, row = divmod(i, 3)
        ex = x0 + 0.014 + col * (bw / 2)
        ey = y0 + bh - 0.047 - row * 0.032
        ax.add_patch(plt.Rectangle((ex, ey - 0.005), 0.014, 0.011, facecolor=c, zorder=9))
        ax.text(ex + 0.021, ey, label, fontsize=pt(5.4), color="#334155", va="center", zorder=9)
