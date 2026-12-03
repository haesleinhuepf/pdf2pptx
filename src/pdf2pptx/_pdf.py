"""Extract page images and text/layout information from a PDF."""
import base64


def open_pdf(path):
    import pymupdf as fitz
    return fitz.open(path)


def render_page_png(page, dpi=150):
    return page.get_pixmap(dpi=dpi).tobytes("png")


def extract_text_spans(page):
    """Return list of dicts with text, bbox (x0,y0,x1,y1), size, color, bold, font."""
    spans = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for s in line["spans"]:
                if not s["text"].strip():
                    continue
                spans.append({
                    "text": s["text"],
                    "bbox": tuple(s["bbox"]),
                    "size": s["size"],
                    "color": "#%06x" % s["color"],
                    "bold": bool(s["flags"] & 16),
                    "italic": bool(s["flags"] & 2),
                    "font": s["font"],
                })
    return spans


def png_data_uri(png):
    return "data:image/png;base64," + base64.b64encode(png).decode()
