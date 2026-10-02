import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from map_layout import COLORS, ICON_GLYPH, compute_pages, page_items

PAGE_SIZES = {"letter": (8.5, 11.0), "book": (6.0, 9.0)}
ASSET_GLYPH = {"hospital": "H", "airport": "A", "park": "P"}


def render_pdf(route, settings, markers):
    size = PAGE_SIZES.get(settings.get("page_size", "letter"), PAGE_SIZES["letter"])
    landscape = settings.get("orientation", "landscape") == "landscape"
    figsize = (size[1], size[0]) if landscape else size
    pages = compute_pages(route, settings.get("max_pages", 2))
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        for page in pages:
            fig = _render_page(route, page, settings, markers, figsize, landscape, len(pages))
            pdf.savefig(fig)
            plt.close(fig)
    buf.seek(0)
    return buf.read()


def _render_page(route, page, settings, markers, figsize, landscape, n_pages):
    fig = plt.figure(figsize=figsize)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    w, h = figsize
    aspect = w / h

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
    fig.text(0.05, 0.965, route["road_name"], fontsize=15, fontweight="bold", color="#0F172A", family="DejaVu Sans")
    lo, hi = sorted([page["start_mile"], page["end_mile"]])
    sub = f"Page {page['page_num']} of {n_pages}  \u2022  {page['direction']}  \u2022  Mile {abs(page['start_mile']):.1f} \u2192 {abs(page['end_mile']):.1f}"
    fig.text(0.05, 0.935, sub, fontsize=9, color="#475569")
    fig.text(0.95, 0.965, route.get("region", ""), fontsize=9, color="#64748B", ha="right")

    # route line
    p_start, p_end = xy(0, 0), xy(1, 0)
    ax.plot([p_start[0], p_end[0]], [p_start[1], p_end[1]], color=COLORS["line"], lw=5,
            solid_capstyle="round", zorder=2)

    def draw_perp(t, u1, u2, color, lw=0.8, ls="-"):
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
            draw_perp(t, -0.012, 0.012, COLORS["mile_marker"], lw=1.2)
            ax.text(lx, ly, it["label"], fontsize=6, color=COLORS["mile_marker"], ha=ha, va=va,
                    family="DejaVu Sans")
            continue
        if kind == "zero":
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=130, facecolor="white", edgecolor=COLORS["line"], lw=2.2, zorder=5)
            draw_perp(t, 0, u_lab * 0.82, COLORS["line"], lw=0.9)
            ax.text(lx, ly, it["label"], fontsize=8.5, fontweight="bold", color="#0F172A", ha=ha, va=va)
            continue
        if kind == "intersection":
            c = COLORS["intersection"]
            px, py = xy(t, 0)
            sz = 60 if it.get("major") else 34
            ax.scatter([px], [py], s=sz, facecolor="white", edgecolor=c, lw=1.6, zorder=4)
            if lane > 0 or True:
                draw_perp(t, 0.012, u_lab * 0.88, c, lw=0.6)
            ax.text(lx, ly, it["label"], fontsize=7 if it.get("major") else 6.2, color=c,
                    fontweight="bold" if it.get("major") else "normal", ha=ha, va=va)
        elif kind == "stream":
            c = COLORS["stream"]
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=30, marker="D", facecolor=c, edgecolor="white", lw=0.8, zorder=4)
            draw_perp(t, 0.012, u_lab * 0.88, c, lw=0.6, ls=(0, (2, 2)))
            ax.text(lx, ly, it["label"], fontsize=6.2, color=c, style="italic", ha=ha, va=va)
        elif kind == "speed":
            c = COLORS["speed"]
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=36, marker="s", facecolor=c, edgecolor="white", lw=0.8, zorder=4)
            draw_perp(t, -0.012, u_lab * 0.88, c, lw=0.6)
            ax.text(lx, ly, it["label"], fontsize=6.4, color=c, fontweight="bold", ha=ha, va=va)
        elif kind == "asset":
            c = COLORS["asset"]
            off = min(it.get("offset_miles", 0) or 0, 1.0)
            u_pt = sgn * (0.02 + off * 0.035) if off > 0.05 else 0
            px, py = xy(t, u_pt)
            draw_perp(t, 0, u_pt, c, lw=0.8, ls=(0, (2, 2)))
            ax.scatter([px], [py], s=70, facecolor=c, edgecolor="white", lw=1.0, zorder=4)
            ax.text(px, py, ASSET_GLYPH.get(it.get("subtype"), "A"), fontsize=5.5, color="white",
                    ha="center", va="center", fontweight="bold", zorder=5)
            draw_perp(t, u_pt + sgn * 0.012, u_lab * 0.9, c, lw=0.5)
            ax.text(lx, ly, it["label"], fontsize=6.2, color=c, ha=ha, va=va)
        elif kind == "marker":
            c = COLORS["marker"]
            offline = it.get("mode") == "offline"
            off = min(it.get("offset_miles", 0) or 0.3, 1.5)
            u_pt = sgn * (0.025 + off * 0.03) if offline else 0
            if offline:
                draw_perp(t, 0, u_pt, c, lw=1.1)
            px, py = xy(t, u_pt)
            ax.scatter([px], [py], s=88, facecolor=c, edgecolor="white", lw=1.2, zorder=5)
            ax.text(px, py, ICON_GLYPH.get(it.get("icon"), "\u2605"), fontsize=5.8, color="white",
                    ha="center", va="center", fontweight="bold", zorder=6)
            draw_perp(t, u_pt + sgn * 0.014, u_lab * 0.9, c, lw=0.5)
            ax.text(lx, ly, it["label"], fontsize=6.6, color="#92400E", fontweight="bold", ha=ha, va=va)

    _draw_legend(fig, ax, landscape)
    if crowded:
        fig.text(0.5, 0.015, "Dense page \u2014 consider increasing the page count for readability.",
                 fontsize=6.5, color="#B45309", ha="center", style="italic")
    return fig


def _draw_legend(fig, ax, landscape):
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
                               lw=0.8, zorder=8))
    ax.text(x0 + 0.012, y0 + bh - 0.022, "LEGEND", fontsize=6.5, fontweight="bold",
            color="#0F172A", zorder=9)
    for i, (c, label) in enumerate(entries):
        col, row = divmod(i, 3)
        ex = x0 + 0.014 + col * (bw / 2)
        ey = y0 + bh - 0.047 - row * 0.032
        ax.add_patch(plt.Rectangle((ex, ey - 0.005), 0.014, 0.011, facecolor=c, zorder=9))
        ax.text(ex + 0.021, ey, label, fontsize=5.4, color="#334155", va="center", zorder=9)
