# pdf2pptx

Convert slides in PDF format to PPTX. Page images and text/layout from the PDF are given to a
vision-language model (Anthropic Claude Sonnet), which redraws each slide as SVG; the SVG is then
converted to native, editable PowerPoint shapes and text.

```
pip install .
export ANTHROPIC_API_KEY=...
pdf2pptx slides.pdf slides.pptx [--model claude-sonnet-5-5] [--base-url URL]
pdf2pptx slides.pdf --refine-steps 2   # render the PPTX and let the VLM compare it to the PDF page and improve the SVG (needs LibreOffice, see render-pptx)
pdf2pptx slides.pdf --no-vlm     # PDF information only (text over page image)
```

```python
from pdf2pptx import convert
convert("slides.pdf", "slides.pptx")
```

Supported SVG elements: rect, circle, ellipse, line, polygon, polyline, straight-line path, text/tspan, image, g.
