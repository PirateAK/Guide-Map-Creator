"""QR code generation + stamping onto rendered book PDFs."""
import io

import qrcode
import pymupdf as fitz


def qr_png_bytes(url, box_size=12, border=2):
    img = qrcode.make(url, box_size=box_size, border=border)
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
