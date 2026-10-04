import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from map_layout import COLORS, ICON_GLYPH, build_page, compute_pages, get_theme

PAGE_SIZES = {"letter": (8.5, 11.0), "book": (6.0, 9.0), "tabloid": (11.0, 17.0), "archd": (24.0, 36.0)}
ASSET_GLYPH = {"hospital": "H", "airport": "A", "park": "P"}
FONT_FAMILIES = {"sans": "DejaVu Sans", "serif": "DejaVu Serif", "mono": "DejaVu Sans Mono"}


def _rc(settings):
    return plt.rc_context({"font.family": FONT_FAMILIES.get(settings.get("font"), "DejaVu Sans")})


def render_pdf(route, settings, markers, attachments=None):
    buf = io.BytesIO()
    with _rc(settings), PdfPages(buf) as pdf:
        _emit_project(pdf, route, settings, markers)
        for att in attachments or []:
            from area_render import emit_area_page
            emit_area_page(pdf, att["area"], settings, att.get("markers", []))
    buf.seek(0)
    return buf.read()


def _emit_project(pdf, route, settings, markers):
    size = PAGE_SIZES.get(settings.get("page_size", "letter"), PAGE_SIZES["letter"])
    landscape = settings.get("orientation", "landscape") == "landscape"
    figsize = (size[1], size[0]) if landscape else size
    C = get_theme(settings.get("theme", "classic"), settings.get("custom_theme"))
    pages = compute_pages(route, settings.get("max_pages", 2))
    if settings.get("include_cover", True):
        fig = _render_cover(route, figsize, len(pages), C)
        pdf.savefig(fig)
        plt.close(fig)
    for page in pages:
        fig = _render_page(route, page, settings, markers, figsize, landscape, len(pages), C)
        pdf.savefig(fig)
        plt.close(fig)


def render_book(title, jobs):
    """jobs: [{'name', 'route'|'area', 'settings', 'markers', 'attachments'?}] -> combined guide-book PDF."""
    from area_render import emit_area_page
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        s0 = jobs[0]["settings"]
        size = PAGE_SIZES.get(s0.get("page_size", "letter"), PAGE_SIZES["letter"])
        figsize0 = (size[1], size[0]) if s0.get("orientation", "landscape") == "landscape" else size
        fig = _render_book_cover(title, jobs, figsize0)
        pdf.savefig(fig)
        plt.close(fig)
        for job in jobs:
            with _rc(job["settings"]):
                if "area" in job:
                    emit_area_page(pdf, job["area"], job["settings"], job["markers"])
                    continue
                _emit_project(pdf, job["route"], job["settings"], job["markers"])
                for att in job.get("attachments") or []:
                    emit_area_page(pdf, att["area"], job["settings"], att.get("markers", []))
    buf.seek(0)
    return buf.read()


def _render_book_cover(title, jobs, figsize):
    from datetime import datetime, timezone
    fig = plt.figure(figsize=figsize)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    sc = max(1.0, min(figsize) / 8.5)

    fig.text(0.5, 0.80, "G U I D E   B O O K", fontsize=10 * sc, color="#64748B", ha="center")
    fig.text(0.5, 0.72, title, fontsize=26 * sc, fontweight="bold", color="#0F172A", ha="center")
    ax.plot([0.3, 0.7], [0.67, 0.67], color=COLORS["line"], lw=2 * sc)
    fig.text(0.5, 0.61, "CONTENTS", fontsize=8 * sc, color="#64748B", ha="center")
    y = 0.56
    for i, job in enumerate(jobs[:14], 1):
        if "area" in job:
            a = job["area"]
            line = f"{i}.  {job['name']}  \u2014  {a['title']}, {a.get('region', '')}  (area map)"
        else:
            r = job["route"]
            line = f"{i}.  {job['name']}  \u2014  {r['road_name']}, {r.get('region', '')}  ({r['total_miles']:.1f} mi)"
        fig.text(0.5, y, line, fontsize=9.5 * sc, color="#334155", ha="center")
        y -= 0.035
    _now = datetime.now(timezone.utc)
    date_str = f"{_now.strftime('%B')} {_now.day}, {_now.year}"
    fig.text(0.5, 0.08, f"Generated {date_str}  \u2022  Map data \u00a9 OpenStreetMap contributors",
             fontsize=7.5 * sc, color="#94A3B8", ha="center")
    return fig


def _render_cover(route, figsize, n_pages, C=COLORS):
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
             ha="center")
    fig.text(0.5, 0.635, route["road_name"], fontsize=pt(26), fontweight="bold", color="#0F172A", ha="center")
    fig.text(0.5, 0.585, route.get("region", ""), fontsize=pt(12), color="#475569", ha="center")

    # schematic motif with zero point
    x0, x1, y = 0.14, 0.86, 0.47
    ax.plot([x0, x1], [y, y], color=C["line"], lw=5 * sc, solid_capstyle="round")
    span = route["max_mile"] - route["min_mile"] or 1
    frac = (0 - route["min_mile"]) / span
    zx = x0 + frac * (x1 - x0)
    ax.scatter([zx], [y], s=170 * sc * sc, facecolor="white", edgecolor=C["line"], lw=2.4 * sc, zorder=5)
    ax.text(zx, y - 0.035, f"MILE 0 \u2022 {route.get('zero_label', 'Start')}", fontsize=pt(8),
            color="#0F172A", ha="center", fontweight="bold")
    for xx in (x0, x1):
        ax.plot([xx, xx], [y - 0.012, y + 0.012], color=C["line"], lw=2 * sc)
    if route.get("neg_direction"):
        ax.text(x0, y + 0.03, f"\u25c0 {route['neg_direction']}", fontsize=pt(8), color="#475569", ha="left")
    if route.get("pos_direction"):
        ax.text(x1, y + 0.03, f"{route['pos_direction']} \u25b6", fontsize=pt(8), color="#475569", ha="right")

    stats = f"{route['total_miles']:.1f} miles  \u2022  {n_pages} map page{'s' if n_pages != 1 else ''}  \u2022  Mile 0 at {route.get('zero_label', 'Start')}"
    fig.text(0.5, 0.36, stats, fontsize=pt(10), color="#334155", ha="center")
    _now = datetime.now(timezone.utc)
    date_str = f"{_now.strftime('%B')} {_now.day}, {_now.year}"
    fig.text(0.5, 0.08, f"Generated {date_str}  \u2022  Map data \u00a9 OpenStreetMap contributors",
             fontsize=pt(7.5), color="#94A3B8", ha="center")
    return fig


def _render_page(route, page, settings, markers, figsize, landscape, n_pages, C=COLORS):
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

    built = build_page(route, page, settings, markers)
    items, crowded = built["items"], built["crowded"]

    if landscape:
        m0, m1 = 0.07, 0.93
        line_u = 0.5

        def xy_lin(t, u):
            return m0 + t * (m1 - m0), line_u + u
        ha_rot = 0
    else:
        m0, m1 = 0.88, 0.12
        line_u = 0.5

        def xy_lin(t, u):
            return line_u + u / aspect * 0.75, m0 + t * (m1 - m0)
        ha_rot = 0

    path = built.get("path")
    if path and len(path) > 1:
        pix = []
        for p_ in path:
            X, Y = xy_lin(p_["x"], p_["y"])
            pix.append((X * w, Y * h))
        u_scale = h if landscape else w * 0.75 / aspect
        n_path = len(path)

        def xy(t, u):
            ft = max(0.0, min(1.0, t)) * (n_path - 1)
            i0 = min(n_path - 2, int(ft))
            f = ft - i0
            a, b = pix[i0], pix[i0 + 1]
            px = a[0] + f * (b[0] - a[0])
            py = a[1] + f * (b[1] - a[1])
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = (dx * dx + dy * dy) ** 0.5 or 1.0
            nx, ny = -dy / ln, dx / ln
            return (px + u * u_scale * nx) / w, (py + u * u_scale * ny) / h
    else:
        xy = xy_lin

    # header
    fig.text(0.05, 0.965, route["road_name"], fontsize=pt(15), fontweight="bold", color="#0F172A")
    lo, hi = sorted([page["start_mile"], page["end_mile"]])
    sub = f"Page {page['page_num']} of {n_pages}  \u2022  {page['direction']}  \u2022  Mile {abs(page['start_mile']):.1f} \u2192 {abs(page['end_mile']):.1f}"
    fig.text(0.05, 0.935, sub, fontsize=pt(9), color="#475569")
    fig.text(0.95, 0.965, route.get("region", ""), fontsize=pt(9), color="#64748B", ha="right")

    # route line
    if path and len(path) > 1:
        line_xy = [xy_lin(p_["x"], p_["y"]) for p_ in path]
        ax.plot([q[0] for q in line_xy], [q[1] for q in line_xy], color=C["line"], lw=5 * sc,
                solid_capstyle="round", solid_joinstyle="round", zorder=2)
    else:
        p_start, p_end = xy(0, 0), xy(1, 0)
        ax.plot([p_start[0], p_end[0]], [p_start[1], p_end[1]], color=C["line"], lw=5 * sc,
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
            draw_perp(t, -0.012, 0.012, C["mile_marker"], lw=1.2 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(6), color=C["mile_marker"], ha=ha, va=va)
            continue
        if kind == "zero":
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=130 * sc * sc, facecolor="white", edgecolor=C["line"], lw=2.2 * sc, zorder=5)
            draw_perp(t, 0, u_lab * 0.82, C["line"], lw=0.9 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(8.5), fontweight="bold", color="#0F172A", ha=ha, va=va)
            continue
        if kind == "pin":
            c = "#DC2626" if it.get("pin") == "end" else "#059669"
            px, py = xy(t, 0)
            hx, hy = xy(t, 0.03)
            draw_perp(t, 0, u_lab * 0.82, c, lw=0.9 * sc)
            ax.plot([px, hx], [py, hy], color=c, lw=2.4 * sc, zorder=5, solid_capstyle="round")
            ax.scatter([hx], [hy], s=170 * sc * sc, facecolor=c, edgecolor="white", lw=1.6 * sc, zorder=6)
            ax.scatter([hx], [hy], s=26 * sc * sc, facecolor="white", edgecolor="none", zorder=7)
            ax.text(lx, ly, it["label"], fontsize=pt(8.5), fontweight="bold", color=c, ha=ha, va=va)
            continue
        if kind == "intersection":
            c = C["intersection"]
            px, py = xy(t, 0)
            sz = 60 if it.get("major") else 34
            ax.scatter([px], [py], s=sz * sc * sc, facecolor="white", edgecolor=c, lw=1.6 * sc, zorder=4)
            if lane > 0 or True:
                draw_perp(t, 0.012, u_lab * 0.88, c, lw=0.6 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(7 if it.get("major") else 6.2), color=c,
                    fontweight="bold" if it.get("major") else "normal", ha=ha, va=va)
        elif kind == "stream":
            c = C["stream"]
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=30 * sc * sc, marker="D", facecolor=c, edgecolor="white", lw=0.8 * sc, zorder=4)
            draw_perp(t, 0.012, u_lab * 0.88, c, lw=0.6 * sc, ls=(0, (2, 2)))
            ax.text(lx, ly, it["label"], fontsize=pt(6.2), color=c, style="italic", ha=ha, va=va)
        elif kind == "speed":
            c = C["speed"]
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=36 * sc * sc, marker="s", facecolor=c, edgecolor="white", lw=0.8 * sc, zorder=4)
            draw_perp(t, -0.012, u_lab * 0.88, c, lw=0.6 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(6.4), color=c, fontweight="bold", ha=ha, va=va)
        elif kind == "asset":
            c = C["asset"]
            off = min(it.get("offset_miles", 0) or 0, 1.0)
            u_pt = sgn * (0.02 + off * 0.035) if off > 0.05 else 0
            px, py = xy(t, u_pt)
            draw_perp(t, 0, u_pt, c, lw=0.8 * sc, ls=(0, (2, 2)))
            ax.scatter([px], [py], s=70 * sc * sc, facecolor=c, edgecolor="white", lw=1.0 * sc, zorder=4)
            ax.text(px, py, ASSET_GLYPH.get(it.get("subtype"), "A"), fontsize=pt(5.5), color="white",
                    ha="center", va="center", fontweight="bold", zorder=5)
            draw_perp(t, u_pt + sgn * 0.012, u_lab * 0.9, c, lw=0.5 * sc)
            ax.text(lx, ly, it["label"], fontsize=pt(6.2), color=c, ha=ha, va=va)
        elif kind == "inset":
            c = "#64748B"
            px, py = xy(t, 0)
            ax.scatter([px], [py], s=52 * sc * sc, marker="s", facecolor="white", edgecolor=c,
                       lw=1.2 * sc, zorder=4)
            draw_perp(t, -0.014, u_lab * 0.88, c, lw=0.6 * sc, ls=(0, (2, 2)))
            ax.text(lx, ly, it["label"], fontsize=pt(6.2), color=c, style="italic", ha=ha, va=va)
        elif kind == "marker":
            c = it.get("color") or C["marker"]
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
            ax.text(lx, ly, it["label"], fontsize=pt(6.6),
                    color=it.get("color") or C["marker_label"], fontweight="bold", ha=ha, va=va)

    for zi, z in enumerate(built.get("zooms") or []):
        _draw_zoom(ax, z, xy, landscape, sc, C, zi)
    _draw_legend(fig, ax, landscape, sc, C, settings.get("legend_note", ""), built.get("glyph_lines"))
    if built.get("bearing") is not None:
        _draw_compass(ax, built["bearing"], landscape, sc, w, h)
    if built.get("elevation"):
        _draw_elevation(ax, built["elevation"], xy_lin, sc)
    if built.get("footnotes"):
        _draw_footnotes(ax, built["footnotes"], landscape, sc, C)
    if built.get("caption"):
        fig.text(0.5, 0.034, built["caption"], fontsize=pt(7.2), color="#334155",
                 ha="center", style="italic")
    if crowded:
        fig.text(0.5, 0.015, "Dense page \u2014 consider increasing the page count for readability.",
                 fontsize=pt(6.5), color="#B45309", ha="center", style="italic")
    return fig


def _draw_zoom(ax, zoom, xy, landscape, sc, C, idx):
    gray = "#64748B"
    if landscape:
        bx0, by0, bw, bh = (0.055 if idx == 0 else 0.52), 0.735, 0.40, 0.165
    else:
        bx0, by0, bw, bh = 0.535, 0.775 - idx * 0.155, 0.42, 0.135
    for t in (zoom["t0"], zoom["t1"]):
        a, b = xy(t, -0.02), xy(t, 0.02)
        ax.plot([a[0], b[0]], [a[1], b[1]], color=gray, lw=1.4 * sc, zorder=6)
    mid = (zoom["t0"] + zoom["t1"]) / 2
    lp = xy(mid, 0.028)
    tp = (bx0 + bw / 2, by0) if landscape else (bx0, by0 + bh / 2)
    ax.plot([lp[0], tp[0]], [lp[1], tp[1]], color=gray, lw=0.7 * sc, ls=(0, (3, 3)), zorder=6)
    ax.add_patch(plt.Rectangle((bx0, by0), bw, bh, facecolor="white", edgecolor=gray,
                               lw=1.1 * sc, zorder=7))
    title = zoom.get("label") or f"DETAIL \u2022 MILE {abs(zoom['start_mile']):.1f} \u2013 {abs(zoom['end_mile']):.1f}"
    ax.text(bx0 + 0.012, by0 + bh - 0.024, title.upper()[:48], fontsize=6 * sc,
            fontweight="bold", color="#334155", zorder=9)
    lx0, lx1 = bx0 + 0.02, bx0 + bw - 0.02
    ly = by0 + bh * 0.42
    ax.plot([lx0, lx1], [ly, ly], color=C["line"], lw=3 * sc, solid_capstyle="round", zorder=8)

    def zx(t):
        return lx0 + max(0.0, min(1.0, t)) * (lx1 - lx0)

    for it in zoom["items"]:
        x = zx(it["t"])
        sgn = 1 if it["side"] == "above" else -1
        lane = min(it.get("lane", 0), 2)
        yl = ly + sgn * (0.026 + lane * 0.018)
        va = "bottom" if sgn > 0 else "top"
        kind = it["kind"]
        if kind == "mile_marker":
            ax.plot([x, x], [ly - 0.005, ly + 0.005], color=C["mile_marker"], lw=1.0 * sc, zorder=9)
            ax.text(x, yl, it["label"], fontsize=4.8 * sc, color=C["mile_marker"],
                    ha="center", va=va, zorder=9)
            continue
        if kind == "zero":
            ax.scatter([x], [ly], s=60 * sc * sc, facecolor="white", edgecolor=C["line"],
                       lw=1.6 * sc, zorder=10)
            ax.text(x, yl, it["label"], fontsize=5.2 * sc, fontweight="bold", color="#0F172A",
                    ha="center", va=va, zorder=10)
            continue
        if kind == "pin":
            c = "#DC2626" if it.get("pin") == "end" else "#059669"
            ax.scatter([x], [ly], s=60 * sc * sc, facecolor=c, edgecolor="white", lw=1.2 * sc, zorder=10)
            ax.text(x, yl, it["label"], fontsize=5.2 * sc, fontweight="bold", color=c,
                    ha="center", va=va, zorder=10)
            continue
        color = {"intersection": C["intersection"], "stream": C["stream"], "speed": C["speed"],
                 "asset": C["asset"]}.get(kind, it.get("color") or C["marker"])
        ax.plot([x, x], [ly + sgn * 0.007, yl - sgn * 0.004], color=color, lw=0.5 * sc, zorder=8)
        if kind == "marker":
            ax.scatter([x], [ly], s=46 * sc * sc, facecolor=color, edgecolor="white", lw=0.9 * sc, zorder=10)
            ax.text(x, ly, ICON_GLYPH.get(it.get("icon"), "\u2605"), fontsize=4 * sc, color="white",
                    ha="center", va="center", fontweight="bold", zorder=11)
        elif kind == "speed":
            ax.scatter([x], [ly], s=24 * sc * sc, marker="s", facecolor=color, edgecolor="white",
                       lw=0.6 * sc, zorder=10)
        elif kind == "stream":
            ax.scatter([x], [ly], s=20 * sc * sc, marker="D", facecolor=color, edgecolor="white",
                       lw=0.6 * sc, zorder=10)
        else:
            ax.scatter([x], [ly], s=24 * sc * sc, facecolor="white", edgecolor=color,
                       lw=1.1 * sc, zorder=10)
        ax.text(x, yl, str(it.get("label", ""))[:26], fontsize=4.8 * sc, color=color,
                fontweight="bold" if kind == "marker" else "normal", ha="center", va=va, zorder=9)


def _draw_compass(ax, bearing, landscape, sc, w, h):
    import math
    bp = bearing if landscape else bearing - 90  # paper angle of north, CCW from +x (y-up)
    rad = math.radians(bp)
    cx, cy = 0.955, 0.875
    half = 0.17  # inches
    dx, dy = half * math.cos(rad) / w, half * math.sin(rad) / h
    from matplotlib.patches import Ellipse
    r_in = 0.26
    ax.add_patch(Ellipse((cx, cy), 2 * r_in / w, 2 * r_in / h, facecolor="white",
                         edgecolor="#CBD5E1", lw=0.8 * sc, zorder=8))
    ax.annotate("", xy=(cx + dx, cy + dy), xytext=(cx - dx, cy - dy),
                arrowprops=dict(arrowstyle="-|>", color="#334155", lw=1.1 * sc,
                                mutation_scale=9 * sc), zorder=9)
    nx, ny = cx + (half + 0.1) * math.cos(rad) / w, cy + (half + 0.1) * math.sin(rad) / h
    ax.text(nx, ny, "N", fontsize=6.5 * sc, fontweight="bold", color="#334155",
            ha="center", va="center", zorder=9)


def _draw_elevation(ax, elevation, xy, sc):
    pts_e = elevation["points"]
    mn, mx = elevation["min_ft"], elevation["max_ft"]
    rng = max(1.0, mx - mn)
    top, bot = -0.175, -0.255

    def u_of(ft):
        return bot + (ft - mn) / rng * (top - bot)

    line_pts = [xy(p["t"], u_of(p["ft"])) for p in pts_e]
    poly = line_pts + [xy(pts_e[-1]["t"], bot), xy(pts_e[0]["t"], bot)]
    ax.fill([p[0] for p in poly], [p[1] for p in poly], color="#94A3B8", alpha=0.30, zorder=1)
    ax.plot([p[0] for p in line_pts], [p[1] for p in line_pts], color="#64748B", lw=1.0 * sc, zorder=2)
    tx, ty = xy(0.998, top + 0.012)
    ax.text(tx, ty, f"ELEVATION  \u2022  {mn:,} \u2013 {mx:,} ft", fontsize=5.6 * sc, color="#64748B",
            ha="right")
    for s in elevation.get("steep", []):
        px, py = xy(s["t"], top + 0.022)
        arrow = "\u25b2" if s["up"] else "\u25bc"
        ax.text(px, py, f"{arrow} {s['grade']:.0f}% grade", fontsize=5.8 * sc, color="#B45309",
                ha="center", fontweight="bold")
        qx, qy = xy(s["t"], top + 0.006)
        rx, ry = xy(s["t"], bot)
        ax.plot([qx, rx], [qy, ry], color="#B45309", lw=0.6 * sc, ls=(0, (2, 2)), zorder=3)


def _draw_footnotes(ax, footnotes, landscape, sc, C):
    notes = footnotes[:6]
    row_h = 0.026 if landscape else 0.021
    bh = 0.034 + len(notes) * row_h
    x0, bw = (0.60, 0.355) if landscape else (0.53, 0.425)
    y0 = 0.045 if landscape else 0.035
    ax.add_patch(plt.Rectangle((x0, y0), bw, bh, facecolor="white", edgecolor="#CBD5E1",
                               lw=0.8 * sc, zorder=8))
    ax.text(x0 + 0.012, y0 + bh - 0.020, "NOTES", fontsize=6.5 * sc, fontweight="bold",
            color="#0F172A", zorder=9)
    for i, fn in enumerate(notes):
        txt = f"{fn['num']}. {fn['label']} \u2014 {fn['note']}"
        if len(txt) > 95:
            txt = txt[:92] + "\u2026"
        ax.text(x0 + 0.012, y0 + bh - 0.040 - i * row_h, txt, fontsize=5.4 * sc,
                color="#334155", zorder=9)


def _draw_legend(fig, ax, landscape, sc=1.0, C=COLORS, note="", extra_lines=None):
    note = (note or "").strip()[:90]
    lines = [(l, False) for l in (extra_lines or [])]
    if note:
        lines.append((note, True))
    def pt(x):
        return x * sc

    entries = [
        (C["mile_marker"], "Mile Markers"),
        (C["speed"], "MPH Changes"),
        (C["intersection"], "Named Roads / Intersections"),
        (C["stream"], "Water Crossings"),
        (C["asset"], "Airports / Hospitals / Parks"),
        (C["marker"], "Custom Markers"),
    ]
    x0, y0 = (0.045, 0.045) if landscape else (0.045, 0.035)
    bw, bh = (0.26, 0.145) if landscape else (0.42, 0.115)
    row_h = 0.024 if landscape else 0.02
    bh += row_h * len(lines)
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
    for i, (txt, italic) in enumerate(lines):
        y = y0 + 0.014 + (len(lines) - 1 - i) * row_h
        ax.text(x0 + 0.012, y, txt, fontsize=pt(5.2), color="#64748B",
                style="italic" if italic else "normal", zorder=9)
