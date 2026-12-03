"""PDF -> SVG (via VLM or PDF information only) -> PPTX."""
from pptx import Presentation
from pptx.util import Emu

from ._pdf import open_pdf, render_page_png, extract_text_spans, png_data_uri
from ._svg import add_svg_to_slide
from ._vlm import ask_vlm, DEFAULT_MODEL


def _esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fallback_svg(width, height, spans, png=None):
    """Build an SVG from PDF information only: editable text over a page image."""
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">']
    if png is not None:
        parts.append(f'<image x="0" y="0" width="{width}" height="{height}" href="PLACEHOLDER_IMAGE"/>')
    for s in spans:
        x0, y0, x1, y1 = s["bbox"]
        parts.append(
            f'<text x="{x0:.2f}" y="{y1 - s["size"] * 0.2:.2f}" font-size="{s["size"]:.2f}" fill="{s["color"]}" '
            f'font-weight="{"bold" if s["bold"] else "normal"}" font-style="{"italic" if s["italic"] else "normal"}" '
            f'font-family="{_esc(s["font"].split("-")[0])}">{_esc(s["text"])}</text>')
    parts.append("</svg>")
    return "".join(parts)


def pdf_to_svgs(pdf_path, use_vlm=True, model=DEFAULT_MODEL, dpi=150, client=None, base_url=None, api_key=None):
    """Yield (svg, png_bytes, width_pt, height_pt) per page."""
    doc = open_pdf(pdf_path)
    for page in doc:
        w, h = page.rect.width, page.rect.height
        png = render_page_png(page, dpi)
        spans = extract_text_spans(page)
        if use_vlm:
            svg = ask_vlm(png, w, h, spans, model=model, client=client, base_url=base_url, api_key=api_key)
        else:
            svg = fallback_svg(round(w, 2), round(h, 2), spans, png)
        yield svg, png, w, h


def convert(pdf_path, pptx_path, use_vlm=True, model=DEFAULT_MODEL, dpi=150, client=None, base_url=None, api_key=None):
    """Convert a PDF to a PPTX file. Returns pptx_path."""
    prs = Presentation()
    blank = prs.slide_layouts[6]
    for i, (svg, png, w, h) in enumerate(pdf_to_svgs(pdf_path, use_vlm, model, dpi, client, base_url, api_key)):
        if i == 0:
            prs.slide_width = Emu(int(w * 12700))
            prs.slide_height = Emu(int(h * 12700))
        slide = prs.slides.add_slide(blank)
        add_svg_to_slide(slide, svg, prs.slide_width, prs.slide_height, {"PLACEHOLDER_IMAGE": png})
    prs.save(pptx_path)
    return pptx_path
