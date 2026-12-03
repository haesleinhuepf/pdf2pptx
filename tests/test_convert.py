import pymupdf as fitz
from pptx import Presentation

from pdf2pptx import convert, add_svg_to_slide
from pdf2pptx._vlm import extract_svg


def _pdf(path):
    d = fitz.open()
    p = d.new_page(width=400, height=300)
    p.insert_text((50, 100), "Hello slide", fontsize=24)
    d.save(path)


def test_no_vlm(tmp_path):
    _pdf(str(tmp_path / "a.pdf"))
    convert(str(tmp_path / "a.pdf"), str(tmp_path / "a.pptx"), use_vlm=False)
    prs = Presentation(str(tmp_path / "a.pptx"))
    texts = [s.text_frame.text for s in prs.slides[0].shapes if s.has_text_frame]
    assert "Hello slide" in texts


def test_svg_shapes():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="1" y="1" width="50" height="20" fill="#ff0000"/>'
           '<circle cx="50" cy="50" r="10" fill="blue"/><line x1="0" y1="0" x2="10" y2="10" stroke="black"/>'
           '<polygon points="0,0 10,0 5,10" fill="green"/><text x="5" y="90" font-size="10">Hi</text></svg>')
    add_svg_to_slide(slide, svg, prs.slide_width, prs.slide_height)
    assert len(slide.shapes) == 5


def test_extract_svg():
    assert extract_svg("x ```<svg a></svg>``` y") == "<svg a></svg>"


def test_ask_vlm_claude():
    from types import SimpleNamespace
    from pdf2pptx._vlm import ask_vlm

    calls = []

    def create(**kw):
        calls.append(kw)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="ok <svg a></svg>")])

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    assert ask_vlm(b"png", 10, 10, [], client=client) == "<svg a></svg>"
    assert calls[0]["messages"][0]["content"][0]["type"] == "image"


def test_refine(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import pdf2pptx._converter as c

    _pdf(str(tmp_path / "a.pdf"))
    monkeypatch.setattr(c, "render_svg_png", lambda svg, png, w, h: b"rendered")
    prompts = []

    def create(**kw):
        content = kw["messages"][0]["content"]
        prompts.append(sum(b["type"] == "image" for b in content))
        return SimpleNamespace(content=[SimpleNamespace(
            type="text", text='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><rect x="0" y="0" width="5" height="5"/></svg>')])

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    convert(str(tmp_path / "a.pdf"), str(tmp_path / "a.pptx"), client=client)
    assert prompts == [1, 2]
