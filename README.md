# pdf2pptx

Convert slides in PDF format to PPTX. Page images and text/layout from the PDF are given to a
vision-language model (any OpenAI-compatible API), which redraws each slide as SVG; the SVG is then
converted to native, editable PowerPoint shapes and text.

```
pip install .
export OPENAI_API_KEY=...
pdf2pptx slides.pdf slides.pptx [--model gpt-4o] [--base-url URL]
pdf2pptx slides.pdf --no-vlm     # PDF information only (text over page image)
```

```python
from pdf2pptx import convert
convert("slides.pdf", "slides.pptx")
```

Supported SVG elements: rect, circle, ellipse, line, polygon, polyline, straight-line path, text/tspan, image, g.
