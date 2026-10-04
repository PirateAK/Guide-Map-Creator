"""QR code generation + stamping onto rendered book PDFs."""
import io

import qrcode
import pymupdf as fitz


def _safe_fill(color):
    try:
        c = (color or "#000000").lstrip("#")
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    except Exception:
        return "#000000"
    while (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.45:
        r, g, b = int(r * 0.8), int(g * 0.8), int(b * 0.8)
    return f"#{r:02x}{g:02x}{b:02x}"


def qr_png_bytes(url, box_size=12, border=2, fill="#000000"):
    q = qrcode.QRCode(box_size=box_size, border=border, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(url)
    q.make(fit=True)
    img = q.make_image(fill_color=_safe_fill(fill), back_color="white").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def stamp_qr(pdf_bytes, url, page_indices, corner="br", size_pt=64.8, margin_pt=18.0):
    png = qr_png_bytes(url)
    doc = fitz.open("pdf", pdf_bytes)
    for i in sorted(set(page_indices)):
        if i < 0 or i >= doc.page_count:
            continue
        page = doc[i]
        W, H = page.rect.width, page.rect.height
        x0 = margin_pt if "l" in corner else W - margin_pt - size_pt
        y0 = margin_pt if corner.startswith("t") else H - margin_pt - size_pt
        page.insert_image(fitz.Rect(x0, y0, x0 + size_pt, y0 + size_pt), stream=png)
    out = doc.tobytes()
    doc.close()
    return out
