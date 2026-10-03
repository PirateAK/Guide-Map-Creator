import base64
import io
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

from pdf_render import PAGE_SIZES, FONT_FAMILIES, _emit_project
from area_render import emit_area_page

TEXT_PT = {"title": 26, "heading": 15, "body": 9.5}


class _CountingPdf:
    def __init__(self, pdf):
        self.pdf = pdf
        self.n = 0

    def savefig(self, fig):
        self.pdf.savefig(fig)
        self.n += 1


def _wrap(text, w_frac, page_w_in, fontsize):
    max_chars = max(8, int(w_frac * page_w_in * 72 / (0.52 * fontsize)))
    lines = []
    for ln in (text or "").split("\n"):
        lines.extend(textwrap.wrap(ln, max_chars) or [""])
    return "\n".join(lines)


def _emit_blocks(pdf, blocks, figsize):
    fig = plt.figure(figsize=figsize)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_autoscale_on(False)
    for b in blocks or []:
        try:
            x = float(b.get("x", 0.1))
            y = float(b.get("y", 0.1))
            w = float(b.get("w", 0.8))
        except (TypeError, ValueError):
            continue
        if b.get("kind") == "qr" and (b.get("url") or "").strip():
            try:
                from PIL import Image
                from matplotlib.patches import FancyBboxPatch
                from qr_stamp import qr_png_bytes
                qr_img = Image.open(io.BytesIO(qr_png_bytes(b["url"].strip())))
                figw, figh = figsize
                qr_h = w * figw / figh
                caption = (b.get("caption") or "").strip()
                cap_fs = 7.5
                cap_h = 0.0
                cap_text = ""
                if caption:
                    cap_text = _wrap(caption, w, figw, cap_fs)
                    cap_h = (cap_text.count("\n") + 1) * cap_fs * 1.3 / (figh * 72)
                pad_x = 0.018 * (6.0 / figw)
                pad_y = pad_x * figw / figh
                top = 1 - y
                ax.add_patch(FancyBboxPatch(
                    (x - pad_x, top - qr_h - cap_h - pad_y), w + 2 * pad_x, qr_h + cap_h + 2 * pad_y,
                    boxstyle="round,pad=0.004", facecolor="white", edgecolor="#CBD5E1",
                    linewidth=0.8, zorder=1, mutation_aspect=figw / figh))
                ax.imshow(qr_img, extent=(x, x + w, top - qr_h, top), aspect="auto", zorder=2)
                if cap_text:
                    ax.text(x + w / 2, top - qr_h - 0.003, cap_text, fontsize=cap_fs, color="#475569",
                            ha="center", va="top", linespacing=1.25, zorder=2)
            except Exception:
                continue
        elif b.get("kind") == "image" and b.get("data"):
            try:
                from PIL import Image
                raw = base64.b64decode(b["data"].split(",", 1)[1])
                img = Image.open(io.BytesIO(raw))
                h = float(b.get("h", 0.3))
                ax.imshow(img, extent=(x, x + w, 1 - y - h, 1 - y), aspect="auto", zorder=1)
            except Exception:
                continue
        elif b.get("kind") == "text" and (b.get("text") or "").strip():
            fs = TEXT_PT.get(b.get("size"), 9.5)
            ha = "center" if b.get("align") == "center" else "left"
            tx = x + w / 2 if ha == "center" else x
            ax.text(tx, 1 - y, _wrap(b["text"], w, figsize[0], fs), fontsize=fs,
                    color=b.get("color") or "#0F172A", ha=ha, va="top",
                    fontweight="bold" if b.get("size") == "title" else "normal",
                    linespacing=1.35, zorder=2)
    pdf.savefig(fig)
    plt.close(fig)


def _blank(pdf, figsize):
    fig = plt.figure(figsize=figsize)
    fig.gca().axis("off")
    pdf.savefig(fig)
    plt.close(fig)


def render_book_pdf(book, items, mode="digital"):
    """items: resolved pages [{kind: 'blocks'|'strip'|'area'|'missing', ...}]."""
    size = PAGE_SIZES.get(book.get("page_size", "book"), PAGE_SIZES["book"])
    figsize = size
    fam = FONT_FAMILIES.get(book.get("font"), "DejaVu Sans")
    buf = io.BytesIO()
    map_pages = []
    with plt.rc_context({"font.family": fam}), PdfPages(buf) as raw:
        pdf = _CountingPdf(raw)
        _emit_blocks(pdf, (book.get("front_cover") or {}).get("blocks"), figsize)
        for it in items:
            n0 = pdf.n
            if it["kind"] == "blocks":
                _emit_blocks(pdf, it["blocks"], figsize)
            elif it["kind"] == "area":
                emit_area_page(pdf, it["area"], it["settings"], it["markers"])
            elif it["kind"] == "strip":
                _emit_project(pdf, it["route"], it["settings"], it["markers"])
            else:
                _emit_blocks(pdf, [{"kind": "text", "x": 0.1, "y": 0.45, "w": 0.8, "size": "body",
                                    "align": "center", "color": "#B45309",
                                    "text": "This map page refers to a saved project that no longer exists."}],
                             figsize)
            if it["kind"] in ("area", "strip"):
                map_pages.extend(range(n0, pdf.n))
        if mode == "print" and (pdf.n + 1) % 2 == 1:
            _blank(pdf, figsize)
        back_idx = pdf.n
        _emit_blocks(pdf, (book.get("back_cover") or {}).get("blocks"), figsize)
    buf.seek(0)
    data = buf.read()
    qr = book.get("qr") or {}
    url = (qr.get("url") or "").strip()
    if url:
        targets = []
        if qr.get("on_front"):
            targets.append(0)
        if qr.get("on_maps"):
            targets.extend(map_pages)
        if qr.get("on_back"):
            targets.append(back_idx)
        if targets:
            from qr_stamp import stamp_qr
            data = stamp_qr(data, url, targets, qr.get("corner", "br"))
    return data
