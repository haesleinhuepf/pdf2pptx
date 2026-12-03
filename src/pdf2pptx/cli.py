import argparse

from ._converter import convert
from ._vlm import DEFAULT_MODEL


def main(argv=None):
    p = argparse.ArgumentParser(prog="pdf2pptx", description="Convert a PDF slide deck to PPTX.")
    p.add_argument("pdf")
    p.add_argument("pptx", nargs="?", help="output file (default: input name with .pptx)")
    p.add_argument("--model", default=DEFAULT_MODEL, help="vision-language model name")
    p.add_argument("--base-url", default=None, help="Anthropic API endpoint")
    p.add_argument("--no-vlm", action="store_true", help="use PDF information only, no VLM")
    p.add_argument("--refine-steps", type=int, default=1, help="render-and-improve rounds per slide (0 disables)")
    p.add_argument("--dpi", type=int, default=150)
    a = p.parse_args(argv)
    out = a.pptx or (a.pdf[:-4] if a.pdf.lower().endswith(".pdf") else a.pdf) + ".pptx"
    convert(a.pdf, out, use_vlm=not a.no_vlm, model=a.model, dpi=a.dpi, base_url=a.base_url,
            refine_steps=a.refine_steps)
    print("Wrote", out)
