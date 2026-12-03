"""PDF -> SVG (via VLM or PDF information only) -> PPTX."""
import io

from pptx import Presentation
from pptx.util import Emu

from ._pdf import open_pdf, render_page_png, extract_text_spans, png_data_uri
from ._svg import add_svg_to_slide
from ._vlm import ask_vlm, refine_svg, DEFAULT_MODEL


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


def render_svg_png(svg, png, w, h):
    """Build a single-slide PPTX from ``svg``, render it with render-pptx and return PNG bytes."""
    from render_pptx import render_slide

    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(int(w * 12700)), Emu(int(h * 12700))
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_svg_to_slide(slide, svg, prs.slide_width, prs.slide_height, {"PLACEHOLDER_IMAGE": png})
    buf = io.BytesIO()
    render_slide(prs, 0).convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def pdf_to_svgs(pdf_path, use_vlm=True, model=DEFAULT_MODEL, dpi=150, client=None, base_url=None, api_key=None,
                refine_steps=1):
    """Yield (svg, png_bytes, width_pt, height_pt) per page.

    With a VLM, the SVG is rendered via a PPTX and refined ``refine_steps`` times by comparing
    the rendering with the original page image.
    """
    doc = open_pdf(pdf_path)
    for page in doc:
        w, h = page.rect.width, page.rect.height
        png = render_page_png(page, dpi)
        spans = extract_text_spans(page)
        if use_vlm:
            svg = ask_vlm(png, w, h, spans, model=model, client=client, base_url=base_url, api_key=api_key)
            for _ in range(refine_steps):
                rendered = render_svg_png(svg, png, w, h)
                svg = refine_svg(png, rendered, svg, w, h, model=model, client=client, base_url=base_url,
                                 api_key=api_key)
        else:
            svg = fallback_svg(round(w, 2), round(h, 2), spans, png)
        yield svg, png, w, h


def convert(pdf_path, pptx_path, use_vlm=True, model=DEFAULT_MODEL, dpi=150, client=None, base_url=None, api_key=None,
            refine_steps=1):
    """Convert a PDF to a PPTX file. Returns pptx_path."""
    prs = Presentation()
    blank = prs.slide_layouts[6]
    for i, (svg, png, w, h) in enumerate(
            pdf_to_svgs(pdf_path, use_vlm, model, dpi, client, base_url, api_key, refine_steps)):
        if i == 0:
            prs.slide_width = Emu(int(w * 12700))
            prs.slide_height = Emu(int(h * 12700))
        slide = prs.slides.add_slide(blank)
        add_svg_to_slide(slide, svg, prs.slide_width, prs.slide_height, {"PLACEHOLDER_IMAGE": png})
    prs.save(pptx_path)
    return pptx_path
