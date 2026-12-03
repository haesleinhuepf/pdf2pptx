"""Ask a vision-language model (Anthropic Claude) to redraw a slide as SVG."""
import base64
import json
import re

DEFAULT_MODEL = "claude-sonnet-5-5"

PROMPT = """You are given an image of a presentation slide and text spans extracted from the source PDF (JSON, coordinates in points).
Recreate the slide as a single SVG of width="{w}" height="{h}" viewBox="0 0 {w} {h}".
Rules: use only <rect>, <circle>, <ellipse>, <line>, <polygon>, <path> (simple), <text> and <image>. Use editable <text> elements
(x,y = baseline start; font-size, fill, font-weight, font-family, text-anchor) with the exact text from the PDF. Draw backgrounds and shapes
with fill/stroke attributes. Use <image href="PLACEHOLDER_IMAGE"> with x,y,width,height for photos/plots you cannot draw.
Answer with the SVG only.

Extracted text spans:
{spans}
"""


def extract_svg(text):
    m = re.search(r"<svg\b.*?</svg>", text, re.S | re.I)
    if not m:
        raise ValueError("VLM response did not contain an SVG")
    return m.group(0)


def ask_vlm(png, width, height, spans, model=DEFAULT_MODEL, client=None, base_url=None, api_key=None):
    if client is None:
        from anthropic import Anthropic
        client = Anthropic(base_url=base_url, api_key=api_key)
    prompt = PROMPT.format(w=round(width, 2), h=round(height, 2), spans=json.dumps(spans))
    b64 = base64.standard_b64encode(png).decode()
    response = client.messages.create(
        model=model,
        max_tokens=16000,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
            {"type": "text", "text": prompt},
        ]}],
    )
    text = "".join(b.text for b in response.content if getattr(b, "type", "") == "text")
    return extract_svg(text)
