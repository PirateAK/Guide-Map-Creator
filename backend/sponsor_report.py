"""One-page printable sponsor scan report PDF."""
import io
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from PIL import Image

from qr_stamp import qr_png_bytes

SLATE, DARK, BLUE = "#64748B", "#0F172A", "#2563EB"


def _fmt(ts):
    if not ts:
        return "—"
    try:
        return datetime.fromisoformat(ts).strftime("%b %d, %Y  %H:%M UTC")
    except Exception:
        return str(ts)


def render_report(link, scan_url):
    log = link.get("log") or []
    now = datetime.now(timezone.utc)

    def count_since(days):
        cutoff = now - timedelta(days=days)
        n = 0
        for ts in log:
            try:
                t = datetime.fromisoformat(ts)
                if t.tzinfo is None:
                    t = t.replace(tzinfo=timezone.utc)
                if t >= cutoff:
                    n += 1
            except Exception:
                continue
        return n

    total = link.get("scans", 0)
    host = urlparse(link.get("url", "")).netloc or link.get("url", "")
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(8.5, 11))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.text(0.08, 0.945, "Sponsor Scan Report", fontsize=22, fontweight="bold", color=DARK, va="top")
        ax.text(0.08, 0.912, f"Prepared {now.strftime('%B %d, %Y')}  ·  Guide Map Creator", fontsize=9, color=SLATE, va="top")
        ax.plot([0.08, 0.92], [0.895, 0.895], color="#E2E8F0", lw=1)

        ax.text(0.08, 0.86, link.get("label") or host, fontsize=16, fontweight="bold", color=DARK, va="top")
        ax.text(0.08, 0.832, f"Destination: {link.get('url', '')}", fontsize=9, color=SLATE, va="top")
        ax.text(0.08, 0.812, f"Tracking link: {scan_url}", fontsize=9, color=SLATE, va="top")

        try:
            img = Image.open(io.BytesIO(qr_png_bytes(scan_url)))
            ax.imshow(img, extent=(0.72, 0.92, 0.72, 0.72 + 0.2 * (8.5 / 11)), aspect="auto", zorder=2)
            ax.text(0.82, 0.705, "As printed in the guide", fontsize=7, color=SLATE, ha="center", va="top")
        except Exception:
            pass

        stats = [(str(total), "Total scans"), (str(count_since(30)), "Last 30 days"), (str(count_since(7)), "Last 7 days")]
        for i, (num, label) in enumerate(stats):
            x0 = 0.08 + i * 0.205
            ax.add_patch(plt.Rectangle((x0, 0.63), 0.185, 0.12, facecolor="#F1F5F9", edgecolor="#E2E8F0", lw=1))
            ax.text(x0 + 0.0925, 0.712, num, fontsize=24, fontweight="bold", color=BLUE, ha="center", va="center")
            ax.text(x0 + 0.0925, 0.655, label, fontsize=9, color=SLATE, ha="center", va="center")

        rows = [("First scan", _fmt(log[0] if log else None)),
                ("Most recent scan", _fmt(link.get("last_scan"))),
                ("Tracking since", _fmt(link.get("created_at")))]
        yr = 0.585
        for label, val in rows:
            ax.text(0.08, yr, label, fontsize=10, fontweight="bold", color=DARK, va="top")
            ax.text(0.35, yr, val, fontsize=10, color=SLATE, va="top")
            yr -= 0.032

        ax.text(0.08, 0.44, "Pricing / renewal notes", fontsize=11, fontweight="bold", color=DARK, va="top")
        for i in range(6):
            y = 0.40 - i * 0.045
            ax.plot([0.08, 0.92], [y, y], color="#CBD5E1", lw=0.8)

        ax.text(0.5, 0.06, "Scans are counted every time someone points a phone camera at the printed QR code.",
                fontsize=8, color=SLATE, ha="center")
        pdf.savefig(fig)
        plt.close(fig)
    buf.seek(0)
    return buf.read()
