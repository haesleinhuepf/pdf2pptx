"""Convert a (simple) SVG into native PowerPoint shapes."""
import base64
import io
import re
import xml.etree.ElementTree as ET

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Pt, Emu

_NAMED = {"black": "000000", "white": "ffffff", "red": "ff0000", "green": "008000", "blue": "0000ff",
          "gray": "808080", "grey": "808080", "yellow": "ffff00", "orange": "ffa500",
          "purple": "800080", "cyan": "00ffff", "magenta": "ff00ff"}


def _local(tag):
    return tag.split("}")[-1]


def _num(v, default=0.0):
    if v is None:
        return default
    m = re.match(r"\s*(-?[\d.]+(?:e-?\d+)?)", str(v))
    return float(m.group(1)) if m else default


def _style(el, inherited):
    st = dict(inherited)
    for k, v in el.attrib.items():
        st[_local(k)] = v
    for part in el.attrib.get("style", "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            st[k.strip()] = v.strip()
    return st


def parse_color(value):
    """Return RGBColor or None (for none/unsupported)."""
    if not value or value in ("none", "transparent") or value.startswith("url("):
        return None
    v = value.strip().lower()
    if v in _NAMED:
        v = "#" + _NAMED[v]
    if v.startswith("#"):
        h = v[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) == 6:
            try:
                return RGBColor.from_string(h.upper())
            except ValueError:
                return None
    m = re.match(r"rgb\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)", v)
    if m:
        return RGBColor(*[min(255, int(float(x))) for x in m.groups()])
    return None


def _apply(shape, st):
    fill = parse_color(st.get("fill", "black"))
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    stroke = parse_color(st.get("stroke"))
    if stroke is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = stroke
        shape.line.width = Pt(_num(st.get("stroke-width"), 1) * 1.0)


def add_svg_to_slide(slide, svg, slide_width, slide_height, images=None):
    """Add elements of ``svg`` (string) to ``slide``, scaled to the slide size (EMU).

    ``images`` maps href placeholders (e.g. "PLACEHOLDER_IMAGE") to PNG bytes.
    """
    images = images or {}
    root = ET.fromstring(svg)
    vb = root.attrib.get("viewBox")
    if vb:
        _, _, vw, vh = [float(x) for x in vb.replace(",", " ").split()]
    else:
        vw, vh = _num(root.attrib.get("width"), 960), _num(root.attrib.get("height"), 540)
    sx, sy = slide_width / vw, slide_height / vh
    X = lambda v: Emu(int(v * sx))
    Y = lambda v: Emu(int(v * sy))
    shapes = slide.shapes

    def walk(el, inherited):
        for child in el:
            tag = _local(child.tag)
            st = _style(child, inherited)
            if tag in ("g", "svg"):
                walk(child, st)
            elif tag == "rect":
                x, y, w, h = (_num(child.get(k)) for k in ("x", "y", "width", "height"))
                rx = _num(child.get("rx"))
                kind = MSO_SHAPE.ROUNDED_RECTANGLE if rx else MSO_SHAPE.RECTANGLE
                s = shapes.add_shape(kind, X(x), Y(y), X(w), Y(h))
                if rx and min(w, h) > 0:
                    s.adjustments[0] = min(0.5, rx / min(w, h))
                _apply(s, st)
            elif tag in ("circle", "ellipse"):
                cx, cy = _num(child.get("cx")), _num(child.get("cy"))
                rx = _num(child.get("r")) if tag == "circle" else _num(child.get("rx"))
                ry = rx if tag == "circle" else _num(child.get("ry"))
                s = shapes.add_shape(MSO_SHAPE.OVAL, X(cx - rx), Y(cy - ry), X(2 * rx), Y(2 * ry))
                _apply(s, st)
            elif tag == "line":
                x1, y1, x2, y2 = (_num(child.get(k)) for k in ("x1", "y1", "x2", "y2"))
                c = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, X(x1), Y(y1), X(x2), Y(y2))
                col = parse_color(st.get("stroke", "black"))
                if col is not None:
                    c.line.color.rgb = col
                c.line.width = Pt(_num(st.get("stroke-width"), 1))
            elif tag in ("polygon", "polyline", "path"):
                pts = _points(child, tag)
                if len(pts) >= 2:
                    closed = tag == "polygon" or (tag == "path" and "z" in child.get("d", "").lower())
                    fb = shapes.build_freeform(X(pts[0][0]), Y(pts[0][1]))
                    fb.add_line_segments([(X(a), Y(b)) for a, b in pts[1:]], close=closed)
                    s = fb.convert_to_shape()
                    _apply(s, st if closed else {**st, "fill": "none"})
            elif tag == "text":
                _text(child, st)
            elif tag == "image":
                _image(child)

    def _text(el, st):
        parts = [(el, st)] + [(t, _style(t, st)) for t in el if _local(t.tag) == "tspan"]
        runs = []
        for node, nst in parts:
            if node.text:
                runs.append((node.text, nst))
        full = "".join(t for t, _ in runs).strip()
        if not full:
            return
        x, y = _num(el.get("x")), _num(el.get("y"))
        size = _num(st.get("font-size"), 16)
        anchor = st.get("text-anchor", "start")
        width = max(len(full) * size * 0.65, size)
        left = {"start": x, "middle": x - width / 2, "end": x - width}.get(anchor, x)
        top = y - size * 1.0
        tb = shapes.add_textbox(X(left), Y(top), X(width), Y(size * 1.3))
        tf = tb.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.word_wrap = False
        tf.vertical_anchor = MSO_ANCHOR.TOP
        p = tf.paragraphs[0]
        p.alignment = {"start": PP_ALIGN.LEFT, "middle": PP_ALIGN.CENTER, "end": PP_ALIGN.RIGHT}.get(anchor, PP_ALIGN.LEFT)
        for txt, nst in runs:
            r = p.add_run()
            r.text = txt
            f = r.font
            f.size = Pt(_num(nst.get("font-size"), size) * sy / 12700)
            f.bold = str(nst.get("font-weight", "")).lower() in ("bold", "600", "700", "800", "900")
            f.italic = nst.get("font-style") == "italic"
            fam = nst.get("font-family")
            if fam:
                f.name = fam.split(",")[0].strip(" '\"")
            col = parse_color(nst.get("fill", "black"))
            if col is not None:
                f.color.rgb = col

    def _image(el):
        href = el.get("href") or el.get("{http://www.w3.org/1999/xlink}href") or ""
        data = None
        if href in images:
            data = images[href]
        elif href.startswith("data:") and "," in href:
            data = base64.b64decode(href.split(",", 1)[1])
        if data is None:
            return
        x, y, w, h = (_num(el.get(k)) for k in ("x", "y", "width", "height"))
        if not w or not h:
            w, h = vw - x, vh - y
        shapes.add_picture(io.BytesIO(data), X(x), Y(y), X(w), Y(h))

    walk(root, {})


def _points(el, tag):
    if tag == "path":
        nums = re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", el.get("d", ""))
        cmds = re.findall(r"[A-Za-z]", el.get("d", ""))
        if any(c in "CcSsQqTtAa" for c in cmds):
            return []  # curves unsupported
        if any(c.islower() and c not in "z" for c in cmds):
            return []
        v = [float(n) for n in nums]
        return list(zip(v[0::2], v[1::2]))
    v = [float(n) for n in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", el.get("points", ""))]
    return list(zip(v[0::2], v[1::2]))
