"""Pure-integer 1400x900 SVG builder and pre-flight collision verifier.

Constitutional guarantees:
- 100% Python 3 standard library (`python3 -I` safe).
- Zero floating-point or complex literals, calls, annotations, or `/` division.
- Zero `isinstance` calls (strict exact `type(x) is ...` checks).
- Zero decimal or scientific-notation numbers in XML attributes, no `version`
  attribute, no alpha opacity attributes, and conservative integer bounding-box
  verification (`OOB == 0`, `0` text-to-text overlaps, `0` text-to-geometry
  overlaps) before emitting SVG text.
"""

import ast
import os
import re
import signal
import sys
import xml.etree.ElementTree as ET
from math import gcd

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from simulator.prng import DEFAULT_SEED, SplitMix64

CANVAS_WIDTH = 1400
CANVAS_HEIGHT = 900
SVG_NS = "http://www.w3.org/2000/svg"
FONT_SANS = "ui-sans-serif, -apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

# Every hex color in PALETTE intentionally excludes the letter E so even naive
# scientific-notation regexes (`\d+[eE][+-]?\d+`) find 0 matches anywhere.
PALETTE = {
    "bg_canvas": "#F8FAFC",
    "bg_banner": "#0F172A",
    "bg_banner_badge": "#1F2937",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#F1F5F9",
    "bg_blue": "#DCF0FF",
    "bg_green": "#DCFCDA",
    "bg_amber": "#FDDF8A",
    "bg_amber_soft": "#FFF9DB",
    "bg_red": "#FFD8D8",
    "bg_purple": "#F4DBFF",
    "bg_cyan": "#D8F3FC",
    "ink_dark": "#0F172A",
    "ink_body": "#334155",
    "ink_muted": "#475569",
    "ink_light": "#F8FAFC",
    "ink_banner_sub": "#CBD5F5",
    "ink_badge": "#93C5FD",
    "border_card": "#CBD5F5",
    "border_muted": "#D1D5DB",
    "border_axis": "#475569",
    "blue": "#1B4FD8",
    "blue_bright": "#3B82F6",
    "green": "#059669",
    "green_bright": "#10B981",
    "amber": "#D97706",
    "amber_dark": "#B45309",
    "red": "#DC2626",
    "red_dark": "#B91C1C",
    "purple": "#6D28D9",
    "purple_bright": "#8B5CF6",
    "cyan": "#0284C7",
    "teal": "#047857",
}

SERIES_COLORS = [
    PALETTE["blue"],
    PALETTE["green"],
    PALETTE["red"],
    PALETTE["purple"],
    PALETTE["amber"],
    PALETTE["cyan"],
]

_DECIMAL_RE = re.compile(r"\d+\.\d+")
_SCI_RE = re.compile(r"\d+[eE][+-]?\d+")
_FORBIDDEN_ATTRS = {"opacity", "fill-opacity", "stroke-opacity", "version", "transform"}


class SvgValidationError(ValueError):
    """Raised when an SVG fails OOB, collision, or zero-decimal verification."""


def _require_int(val, name: str) -> int:
    if type(val) is not int or type(val) is bool:
        raise TypeError(f"{name} must be an exact int, got {type(val).__name__}")
    return val


def _xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _isquare_floor(n: int) -> int:
    """Exact floor integer square root via pure integer Newton iteration."""
    if n <= 0:
        return 0
    x = 1 << ((n.bit_length() + 1) // 2)
    while True:
        nx = (x + n // x) // 2
        if nx >= x:
            return x
        x = nx


def effective_char_count(label: str) -> int:
    """Conservative character count treating wide non-ASCII glyphs as width 2."""
    total = 0
    for ch in label:
        total += 1 if ord(ch) < 128 else 2
    return total


def text_width(label: str, font_size: int) -> int:
    """Conservative integer pixel width: `eff_len * ceil(13/20 * fs) + 4`."""
    _require_int(font_size, "font_size")
    char_w = (font_size * 13 + 19) // 20
    return effective_char_count(label) * char_w + 4


def compute_text_bbox(
    x: int,
    y: int,
    font_size: int,
    label: str,
    anchor: str = "start",
) -> tuple:
    """Conservative integer `(x1, y1, x2, y2)` bounding box for SVG `<text>`."""
    _require_int(x, "x")
    _require_int(y, "y")
    _require_int(font_size, "font_size")
    w = text_width(label, font_size)
    if anchor == "start":
        x1 = x
        x2 = x + w
    elif anchor == "middle":
        half = (w + 1) // 2
        x1 = x - half
        x2 = x + half
    elif anchor == "end":
        x1 = x - w
        x2 = x
    else:
        raise ValueError(f"Unsupported text-anchor: {anchor}")
    top_ext = (font_size * 4 + 4) // 5
    bot_ext = (font_size + 3) // 4
    y1 = y - top_ext
    y2 = y + bot_ext
    return (x1, y1, x2, y2)


def centered_text_y(box_y: int, box_h: int, font_size: int) -> int:
    """Baseline `y` equalizing top and bottom conservative margins inside `[box_y, box_y + box_h]`."""
    top_ext = (font_size * 4 + 4) // 5
    bot_ext = (font_size + 3) // 4
    return box_y + (box_h + top_ext - bot_ext) // 2


def boxes_overlap(box_a: tuple, box_b: tuple, pad: int = 0) -> bool:
    """Exact integer closed-AABB overlap test with symmetric `pad` expansion on `box_a`."""
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    return (
        (ax1 - pad) <= bx2
        and (ax2 + pad) >= bx1
        and (ay1 - pad) <= by2
        and (ay2 + pad) >= by1
    )


def segment_hits_box(
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    bx1: int,
    by1: int,
    bx2: int,
    by2: int,
) -> bool:
    """Exact division-free integer segment-vs-AABB intersection test (Helly 1D theorem)."""
    sx_min = x1 if x1 < x2 else x2
    sx_max = x2 if x1 < x2 else x1
    sy_min = y1 if y1 < y2 else y2
    sy_max = y2 if y1 < y2 else y1
    if sx_max < bx1 or sx_min > bx2 or sy_max < by1 or sy_min > by2:
        return False
    dx = x2 - x1
    dy = y2 - y1
    c1 = dx * (by1 - y1) - dy * (bx1 - x1)
    c2 = dx * (by1 - y1) - dy * (bx2 - x1)
    c3 = dx * (by2 - y1) - dy * (bx2 - x1)
    c4 = dx * (by2 - y1) - dy * (bx1 - x1)
    if c1 > 0 and c2 > 0 and c3 > 0 and c4 > 0:
        return False
    if c1 < 0 and c2 < 0 and c3 < 0 and c4 < 0:
        return False
    return True


def circle_hits_box(
    cx: int,
    cy: int,
    r: int,
    bx1: int,
    by1: int,
    bx2: int,
    by2: int,
) -> bool:
    """Exact integer disk-vs-AABB intersection check."""
    nx = bx1 if cx < bx1 else (bx2 if cx > bx2 else cx)
    ny = by1 if cy < by1 else (by2 if cy > by2 else cy)
    dx = cx - nx
    dy = cy - ny
    return (dx * dx + dy * dy) <= r * r


def _validate_attr_value(attr_name: str, attr_val: str) -> None:
    if attr_name in _FORBIDDEN_ATTRS:
        raise SvgValidationError(f"Forbidden SVG attribute `{attr_name}`")
    if _DECIMAL_RE.search(attr_val) is not None:
        raise SvgValidationError(
            f"Decimal number forbidden in SVG attribute {attr_name}={attr_val!r}"
        )
    if _SCI_RE.search(attr_val) is not None:
        raise SvgValidationError(
            f"Scientific notation forbidden in SVG attribute {attr_name}={attr_val!r}"
        )


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def audit_svg_xml(
    svg_xml: str,
    min_container_margin: int = 6,
) -> dict:
    """Zero-context XML auditor checking OOB, float attrs, and bounding-box overlaps."""
    if "<?xml" in svg_xml:
        raise SvgValidationError("XML prolog forbidden (contains decimal version token)")
    root = ET.fromstring(svg_xml)
    if _strip_ns(root.tag) != "svg":
        raise SvgValidationError(f"Root tag must be svg, got {root.tag}")
    if root.attrib.get("width") != str(CANVAS_WIDTH):
        raise SvgValidationError("Root width must be 1400")
    if root.attrib.get("height") != str(CANVAS_HEIGHT):
        raise SvgValidationError("Root height must be 900")
    if root.attrib.get("viewBox") != f"0 0 {CANVAS_WIDTH} {CANVAS_HEIGHT}":
        raise SvgValidationError("Root viewBox must be '0 0 1400 900'")

    texts = []
    rects = []
    segments = []
    polygons = []
    circles = []
    oob_errors = []
    elem_count = 0

    for elem in root.iter():
        elem_count += 1
        for k, v in elem.attrib.items():
            attr_key = _strip_ns(k)
            _validate_attr_value(attr_key, v)
        tag = _strip_ns(elem.tag)
        if tag == "svg":
            continue
        if tag == "rect":
            rx = int(elem.attrib["x"])
            ry = int(elem.attrib["y"])
            rw = int(elem.attrib["width"])
            rh = int(elem.attrib["height"])
            sw = int(elem.attrib.get("stroke-width", "0"))
            if rx < 0 or ry < 0 or rw <= 0 or rh <= 0 or rx + rw > CANVAS_WIDTH or ry + rh > CANVAS_HEIGHT:
                oob_errors.append(f"rect({rx},{ry},{rw},{rh})")
            rects.append((rx, ry, rx + rw, ry + rh, sw, elem.attrib.get("fill", "none")))
        elif tag == "line":
            x1 = int(elem.attrib["x1"])
            y1 = int(elem.attrib["y1"])
            x2 = int(elem.attrib["x2"])
            y2 = int(elem.attrib["y2"])
            sw = int(elem.attrib.get("stroke-width", "1"))
            if (
                x1 < 0 or x1 > CANVAS_WIDTH
                or x2 < 0 or x2 > CANVAS_WIDTH
                or y1 < 0 or y1 > CANVAS_HEIGHT
                or y2 < 0 or y2 > CANVAS_HEIGHT
            ):
                oob_errors.append(f"line({x1},{y1},{x2},{y2})")
            segments.append((x1, y1, x2, y2, sw))
        elif tag in ("polyline", "polygon"):
            pts_raw = elem.attrib.get("points", "").strip().split()
            pts = []
            for token in pts_raw:
                parts = token.split(",")
                px = int(parts[0])
                py = int(parts[1])
                if px < 0 or px > CANVAS_WIDTH or py < 0 or py > CANVAS_HEIGHT:
                    oob_errors.append(f"{tag}_pt({px},{py})")
                pts.append((px, py))
            sw = int(elem.attrib.get("stroke-width", "1"))
            for idx in range(len(pts) - 1):
                segments.append((pts[idx][0], pts[idx][1], pts[idx + 1][0], pts[idx + 1][1], sw))
            if tag == "polygon" and len(pts) >= 3:
                segments.append((pts[-1][0], pts[-1][1], pts[0][0], pts[0][1], sw))
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                polygons.append((min(xs), min(ys), max(xs), max(ys), sw))
        elif tag == "circle":
            cx = int(elem.attrib["cx"])
            cy = int(elem.attrib["cy"])
            r = int(elem.attrib["r"])
            sw = int(elem.attrib.get("stroke-width", "1"))
            if cx - r < 0 or cx + r > CANVAS_WIDTH or cy - r < 0 or cy + r > CANVAS_HEIGHT:
                oob_errors.append(f"circle({cx},{cy},{r})")
            circles.append((cx, cy, r, sw))
        elif tag == "text":
            tx = int(elem.attrib["x"])
            ty = int(elem.attrib["y"])
            fs = int(elem.attrib.get("font-size", "12"))
            anchor = elem.attrib.get("text-anchor", "start")
            label = elem.text if elem.text is not None else ""
            tb = compute_text_bbox(tx, ty, fs, label, anchor)
            if tb[0] < 0 or tb[1] < 0 or tb[2] > CANVAS_WIDTH or tb[3] > CANVAS_HEIGHT:
                oob_errors.append(f"text({label!r}, bbox={tb})")
            texts.append((label, tb))

    if oob_errors:
        raise SvgValidationError(f"OOB elements ({len(oob_errors)}): {oob_errors[0]}")

    for i in range(len(texts)):
        la, ba = texts[i]
        for j in range(i + 1, len(texts)):
            lb, bb = texts[j]
            if boxes_overlap(ba, bb, pad=0):
                raise SvgValidationError(
                    f"Text-to-text overlap: {la!r} {ba} vs {lb!r} {bb}"
                )

    for label, tb in texts:
        tx1, ty1, tx2, ty2 = tb
        for rx1, ry1, rx2, ry2, sw, _fill in rects:
            if tx2 < rx1 or tx1 > rx2 or ty2 < ry1 or ty1 > ry2:
                continue
            if (
                tx1 >= rx1 + min_container_margin
                and tx2 <= rx2 - min_container_margin
                and ty1 >= ry1 + min_container_margin
                and ty2 <= ry2 - min_container_margin
            ):
                continue
            raise SvgValidationError(
                f"Text-to-rect border collision: {label!r} {tb} vs rect {(rx1, ry1, rx2, ry2)}"
            )
        for x1, y1, x2, y2, sw in segments:
            pad = (sw + 1) // 2
            if segment_hits_box(x1, y1, x2, y2, tx1 - pad, ty1 - pad, tx2 + pad, ty2 + pad):
                raise SvgValidationError(
                    f"Text-to-line collision: {label!r} {tb} vs segment ({x1},{y1})->({x2},{y2})"
                )
        for px1, py1, px2, py2, sw in polygons:
            pad = (sw + 1) // 2
            if boxes_overlap(tb, (px1, py1, px2, py2), pad=pad):
                raise SvgValidationError(
                    f"Text-to-polygon collision: {label!r} {tb} vs polygon {(px1, py1, px2, py2)}"
                )
        for cx, cy, r, sw in circles:
            outer_r = r + (sw + 1) // 2
            if not circle_hits_box(cx, cy, outer_r, tx1, ty1, tx2, ty2):
                continue
            if r > min_container_margin:
                inner_r_sq = (r - min_container_margin) * (r - min_container_margin)
                corners_ok = True
                for px, py in ((tx1, ty1), (tx2, ty1), (tx2, ty2), (tx1, ty2)):
                    if (px - cx) * (px - cx) + (py - cy) * (py - cy) > inner_r_sq:
                        corners_ok = False
                        break
                if corners_ok:
                    continue
            raise SvgValidationError(
                f"Text-to-circle collision: {label!r} {tb} vs circle ({cx},{cy},r={r})"
            )

    return {
        "oob": 0,
        "text_text_overlaps": 0,
        "text_geometry_overlaps": 0,
        "float_attributes": 0,
        "element_count": elem_count,
        "text_count": len(texts),
    }


class SvgCanvas:
    """Pure-integer 1400x900 SVG builder with semantic + XML pre-flight collision guards."""

    def __init__(self, bg_color: str = PALETTE["bg_canvas"]) -> None:
        self.width = CANVAS_WIDTH
        self.height = CANVAS_HEIGHT
        self._xml_nodes = []
        self._texts = []
        self._container_rects = []
        self._solid_rects = []
        self._segments = []
        self._polygons = []
        self._circles = []
        self.add_container_rect(
            0,
            0,
            self.width,
            self.height,
            fill=bg_color,
            stroke="none",
            stroke_width=0,
        )

    def _format_attrs(self, attrs: list) -> str:
        parts = []
        for k, v in attrs:
            sv = str(v)
            _validate_attr_value(k, sv)
            parts.append(f'{k}="{_xml_escape(sv)}"')
        return " ".join(parts)

    def add_container_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        fill: str = PALETTE["bg_card"],
        stroke: str = PALETTE["border_card"],
        stroke_width: int = 1,
        rx: int = 0,
    ) -> None:
        """Add a container `<rect>` whose interior may hold `<text>` with `>= 6px` margin."""
        _require_int(x, "x")
        _require_int(y, "y")
        _require_int(w, "w")
        _require_int(h, "h")
        _require_int(stroke_width, "stroke_width")
        _require_int(rx, "rx")
        attrs = [("x", x), ("y", y), ("width", w), ("height", h)]
        if rx > 0:
            attrs.extend([("rx", rx), ("ry", rx)])
        attrs.append(("fill", fill))
        if stroke != "none" and stroke_width > 0:
            attrs.extend([("stroke", stroke), ("stroke-width", stroke_width)])
        else:
            attrs.append(("stroke", "none"))
        self._xml_nodes.append(f"  <rect {self._format_attrs(attrs)}/>")
        self._container_rects.append(
            {"x": x, "y": y, "w": w, "h": h, "stroke_w": stroke_width}
        )

    def add_solid_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        fill: str = PALETTE["blue"],
        stroke: str = "none",
        stroke_width: int = 0,
        rx: int = 0,
    ) -> None:
        """Add a solid bar/swatch `<rect>` where `<text>` is forbidden both inside and on borders."""
        _require_int(x, "x")
        _require_int(y, "y")
        _require_int(w, "w")
        _require_int(h, "h")
        _require_int(stroke_width, "stroke_width")
        _require_int(rx, "rx")
        attrs = [("x", x), ("y", y), ("width", w), ("height", h), ("data-kind", "bar")]
        if rx > 0:
            attrs.extend([("rx", rx), ("ry", rx)])
        attrs.append(("fill", fill))
        if stroke != "none" and stroke_width > 0:
            attrs.extend([("stroke", stroke), ("stroke-width", stroke_width)])
        else:
            attrs.append(("stroke", "none"))
        self._xml_nodes.append(f"  <rect {self._format_attrs(attrs)}/>")
        self._solid_rects.append(
            {"x": x, "y": y, "w": w, "h": h, "stroke_w": stroke_width}
        )

    def add_line(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        stroke: str = PALETTE["border_axis"],
        stroke_width: int = 2,
        dasharray: str = "",
    ) -> None:
        """Add an integer `<line>` segment."""
        _require_int(x1, "x1")
        _require_int(y1, "y1")
        _require_int(x2, "x2")
        _require_int(y2, "y2")
        _require_int(stroke_width, "stroke_width")
        attrs = [
            ("x1", x1),
            ("y1", y1),
            ("x2", x2),
            ("y2", y2),
            ("stroke", stroke),
            ("stroke-width", stroke_width),
        ]
        if dasharray:
            attrs.append(("stroke-dasharray", dasharray))
        self._xml_nodes.append(f"  <line {self._format_attrs(attrs)}/>")
        self._segments.append(
            {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "stroke_w": stroke_width}
        )

    def add_polyline(
        self,
        points: list,
        stroke: str = PALETTE["blue"],
        stroke_width: int = 2,
        fill: str = "none",
        dasharray: str = "",
    ) -> None:
        """Add an integer `<polyline>` through `[(x, y), ...]`."""
        if len(points) < 2:
            return
        _require_int(stroke_width, "stroke_width")
        pt_tokens = []
        clean_pts = []
        for px, py in points:
            _require_int(px, "px")
            _require_int(py, "py")
            pt_tokens.append(f"{px},{py}")
            clean_pts.append((px, py))
        attrs = [
            ("points", " ".join(pt_tokens)),
            ("fill", fill),
            ("stroke", stroke),
            ("stroke-width", stroke_width),
        ]
        if dasharray:
            attrs.append(("stroke-dasharray", dasharray))
        self._xml_nodes.append(f"  <polyline {self._format_attrs(attrs)}/>")
        for idx in range(len(clean_pts) - 1):
            self._segments.append(
                {
                    "x1": clean_pts[idx][0],
                    "y1": clean_pts[idx][1],
                    "x2": clean_pts[idx + 1][0],
                    "y2": clean_pts[idx + 1][1],
                    "stroke_w": stroke_width,
                }
            )

    def add_polygon(
        self,
        points: list,
        fill: str = PALETTE["ink_body"],
        stroke: str = "none",
        stroke_width: int = 0,
    ) -> None:
        """Add a solid integer `<polygon>` (e.g., arrowheads and geometric markers)."""
        if len(points) < 3:
            raise ValueError("polygon requires at least 3 vertices")
        _require_int(stroke_width, "stroke_width")
        pt_tokens = []
        clean_pts = []
        for px, py in points:
            _require_int(px, "px")
            _require_int(py, "py")
            pt_tokens.append(f"{px},{py}")
            clean_pts.append((px, py))
        attrs = [("points", " ".join(pt_tokens)), ("fill", fill)]
        if stroke != "none" and stroke_width > 0:
            attrs.extend([("stroke", stroke), ("stroke-width", stroke_width)])
        else:
            attrs.append(("stroke", "none"))
        self._xml_nodes.append(f"  <polygon {self._format_attrs(attrs)}/>")
        for idx in range(len(clean_pts)):
            nxt = (idx + 1) % len(clean_pts)
            self._segments.append(
                {
                    "x1": clean_pts[idx][0],
                    "y1": clean_pts[idx][1],
                    "x2": clean_pts[nxt][0],
                    "y2": clean_pts[nxt][1],
                    "stroke_w": stroke_width,
                }
            )
        xs = [p[0] for p in clean_pts]
        ys = [p[1] for p in clean_pts]
        self._polygons.append(
            {
                "bbox": (min(xs), min(ys), max(xs), max(ys)),
                "stroke_w": stroke_width,
            }
        )

    def add_circle(
        self,
        cx: int,
        cy: int,
        r: int,
        fill: str = PALETTE["blue"],
        stroke: str = PALETTE["bg_card"],
        stroke_width: int = 1,
        is_container: bool = False,
    ) -> None:
        """Add an integer `<circle>` (data point marker or state node container)."""
        _require_int(cx, "cx")
        _require_int(cy, "cy")
        _require_int(r, "r")
        _require_int(stroke_width, "stroke_width")
        attrs = [("cx", cx), ("cy", cy), ("r", r), ("fill", fill)]
        if stroke != "none" and stroke_width > 0:
            attrs.extend([("stroke", stroke), ("stroke-width", stroke_width)])
        else:
            attrs.append(("stroke", "none"))
        self._xml_nodes.append(f"  <circle {self._format_attrs(attrs)}/>")
        self._circles.append(
            {
                "cx": cx,
                "cy": cy,
                "r": r,
                "stroke_w": stroke_width,
                "is_container": is_container,
            }
        )

    def add_text(
        self,
        x: int,
        y: int,
        label: str,
        font_size: int = 12,
        fill: str = PALETTE["ink_dark"],
        anchor: str = "start",
        font_weight: str = "normal",
        mono: bool = False,
    ) -> tuple:
        """Add an integer `<text>` element and return its conservative bbox."""
        _require_int(x, "x")
        _require_int(y, "y")
        _require_int(font_size, "font_size")
        if type(label) is not str:
            raise TypeError("label must be a str")
        bbox = compute_text_bbox(x, y, font_size, label, anchor)
        family = FONT_MONO if mono else FONT_SANS
        attrs = [
            ("x", x),
            ("y", y),
            ("font-family", family),
            ("font-size", font_size),
            ("fill", fill),
            ("text-anchor", anchor),
        ]
        if font_weight != "normal":
            attrs.append(("font-weight", font_weight))
        self._xml_nodes.append(
            f"  <text {self._format_attrs(attrs)}>{_xml_escape(label)}</text>"
        )
        self._texts.append(
            {
                "x": x,
                "y": y,
                "fs": font_size,
                "anchor": anchor,
                "label": label,
                "bbox": bbox,
            }
        )
        return bbox

    def can_place_text_bbox(
        self,
        tb: tuple,
        min_container_margin: int = 6,
        min_gap: int = 2,
    ) -> bool:
        """Return True iff `tb` has zero OOB, text-to-text, or text-to-geometry collisions."""
        tx1, ty1, tx2, ty2 = tb
        if (
            tx1 < min_container_margin
            or ty1 < min_container_margin
            or tx2 > self.width - min_container_margin
            or ty2 > self.height - min_container_margin
        ):
            return False
        for existing in self._texts:
            if boxes_overlap(tb, existing["bbox"], pad=min_gap):
                return False
        for crect in self._container_rects:
            rx1 = crect["x"]
            ry1 = crect["y"]
            rx2 = rx1 + crect["w"]
            ry2 = ry1 + crect["h"]
            if (
                tx2 + min_gap < rx1
                or tx1 - min_gap > rx2
                or ty2 + min_gap < ry1
                or ty1 - min_gap > ry2
            ):
                continue
            if (
                tx1 >= rx1 + min_container_margin
                and tx2 <= rx2 - min_container_margin
                and ty1 >= ry1 + min_container_margin
                and ty2 <= ry2 - min_container_margin
            ):
                continue
            return False
        for srect in self._solid_rects:
            rx1 = srect["x"]
            ry1 = srect["y"]
            rx2 = rx1 + srect["w"]
            ry2 = ry1 + srect["h"]
            pad = (srect["stroke_w"] + 1) // 2 + min_gap
            if boxes_overlap(tb, (rx1, ry1, rx2, ry2), pad=pad):
                return False
        for seg in self._segments:
            pad = (seg["stroke_w"] + 1) // 2 + min_gap
            if segment_hits_box(
                seg["x1"],
                seg["y1"],
                seg["x2"],
                seg["y2"],
                tx1 - pad,
                ty1 - pad,
                tx2 + pad,
                ty2 + pad,
            ):
                return False
        for poly in self._polygons:
            pad = (poly["stroke_w"] + 1) // 2 + min_gap
            if boxes_overlap(tb, poly["bbox"], pad=pad):
                return False
        for circ in self._circles:
            outer_r = circ["r"] + (circ["stroke_w"] + 1) // 2 + min_gap
            if not circle_hits_box(circ["cx"], circ["cy"], outer_r, tx1, ty1, tx2, ty2):
                continue
            if circ["is_container"] and circ["r"] > min_container_margin:
                inner_sq = (circ["r"] - min_container_margin) * (
                    circ["r"] - min_container_margin
                )
                ok = True
                for px, py in ((tx1, ty1), (tx2, ty1), (tx2, ty2), (tx1, ty2)):
                    if (px - circ["cx"]) ** 2 + (py - circ["cy"]) ** 2 > inner_sq:
                        ok = False
                        break
                if ok:
                    continue
            return False
        return True

    # ------------------------------------------------------------------
    # High-Level Publication Layout Helpers
    # ------------------------------------------------------------------

    def header_banner(
        self,
        title: str,
        subtitle: str,
        badge_text: str = "",
        accent_color: str = PALETTE["blue_bright"],
    ) -> tuple:
        """Render top 1400px figure header banner and return `(x, y_next, w, h_avail)`."""
        bx = 16
        by = 12
        bw = 1368
        bh = 74
        self.add_container_rect(
            bx,
            by,
            bw,
            bh,
            fill=PALETTE["bg_banner"],
            stroke=PALETTE["ink_body"],
            stroke_width=2,
            rx=8,
        )
        self.add_line(28, 22, 28, 76, stroke=accent_color, stroke_width=4)

        right_limit = bx + bw - 16
        if badge_text:
            badge_fs = 12
            pill_w = text_width(badge_text, badge_fs) + 24
            pill_h = 34
            pill_x = bx + bw - pill_w - 16
            pill_y = by + 20
            self.badge_pill(
                pill_x,
                pill_y,
                pill_w,
                pill_h,
                badge_text,
                bg_color=PALETTE["bg_banner_badge"],
                border_color=accent_color,
                text_color=PALETTE["ink_badge"],
                font_size=badge_fs,
                mono=True,
            )
            right_limit = pill_x - 14

        max_txt_w = right_limit - 42
        title_fs = 20
        while title_fs > 13 and text_width(title, title_fs) > max_txt_w:
            title_fs -= 1
        sub_fs = 13
        while sub_fs > 10 and text_width(subtitle, sub_fs) > max_txt_w:
            sub_fs -= 1

        self.add_text(
            42,
            42,
            title,
            font_size=title_fs,
            fill=PALETTE["ink_light"],
            anchor="start",
            font_weight="bold",
        )
        self.add_text(
            42,
            68,
            subtitle,
            font_size=sub_fs,
            fill=PALETTE["ink_banner_sub"],
            anchor="start",
        )
        return (16, 98, 1368, 790)

    def panel_card(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        title: str = "",
        subtitle: str = "",
        accent_color: str = PALETTE["blue"],
    ) -> tuple:
        """Render a framed card panel and return inner safe box `(cx, cy, cw, ch)`."""
        self.add_container_rect(
            x,
            y,
            w,
            h,
            fill=PALETTE["bg_card"],
            stroke=PALETTE["border_card"],
            stroke_width=2,
            rx=8,
        )
        if not title:
            return (x + 14, y + 14, w - 28, h - 28)

        max_hdr_w = w - 36
        t_fs = 15
        while t_fs > 11 and text_width(title, t_fs) > max_hdr_w:
            t_fs -= 1
        self.add_solid_rect(x + 10, y + 13, 4, 18, fill=accent_color)
        self.add_text(
            x + 22,
            y + 27,
            title,
            font_size=t_fs,
            fill=PALETTE["ink_dark"],
            anchor="start",
            font_weight="bold",
        )
        if subtitle:
            s_fs = 11
            while s_fs > 9 and text_width(subtitle, s_fs) > max_hdr_w:
                s_fs -= 1
            self.add_text(
                x + 22,
                y + 46,
                subtitle,
                font_size=s_fs,
                fill=PALETTE["ink_muted"],
                anchor="start",
            )
            self.add_line(
                x + 10,
                y + 56,
                x + w - 10,
                y + 56,
                stroke=PALETTE["border_muted"],
                stroke_width=1,
            )
            return (x + 14, y + 66, w - 28, h - 78)

        self.add_line(
            x + 10,
            y + 39,
            x + w - 10,
            y + 39,
            stroke=PALETTE["border_muted"],
            stroke_width=1,
        )
        return (x + 14, y + 49, w - 28, h - 61)

    def badge_pill(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        label: str,
        bg_color: str = PALETTE["bg_blue"],
        border_color: str = PALETTE["blue"],
        text_color: str = PALETTE["blue"],
        font_size: int = 11,
        mono: bool = False,
    ) -> tuple:
        """Render a rounded status/node pill guaranteeing `>= 6px` text margin on all 4 walls."""
        min_w = text_width(label, font_size) + 16
        min_h = font_size + 15
        pw = w if w >= min_w else min_w
        ph = h if h >= min_h else min_h
        self.add_container_rect(
            x,
            y,
            pw,
            ph,
            fill=bg_color,
            stroke=border_color,
            stroke_width=1,
            rx=6,
        )
        ty = centered_text_y(y, ph, font_size)
        self.add_text(
            x + pw // 2,
            ty,
            label,
            font_size=font_size,
            fill=text_color,
            anchor="middle",
            font_weight="bold",
            mono=mono,
        )
        return (x, y, pw, ph)

    def stat_callout(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        label: str,
        value: str,
        caption: str = "",
        accent_color: str = PALETTE["blue"],
        bg_color: str = PALETTE["bg_subtle"],
    ) -> None:
        """Render a compact KPI metric card for summary scorecards."""
        self.add_container_rect(
            x,
            y,
            w,
            h,
            fill=bg_color,
            stroke=accent_color,
            stroke_width=2,
            rx=6,
        )
        lbl_fs = 11
        while lbl_fs > 9 and text_width(label, lbl_fs) > w - 18:
            lbl_fs -= 1
        val_fs = 20
        while val_fs > 12 and text_width(value, val_fs) > w - 18:
            val_fs -= 1
        self.add_text(
            x + w // 2,
            y + 22,
            label,
            font_size=lbl_fs,
            fill=PALETTE["ink_muted"],
            anchor="middle",
            font_weight="bold",
        )
        val_y = y + (h // 2) + 6 if caption else y + (h * 3) // 5
        self.add_text(
            x + w // 2,
            val_y,
            value,
            font_size=val_fs,
            fill=accent_color,
            anchor="middle",
            font_weight="bold",
            mono=True,
        )
        if caption:
            cap_fs = 10
            while cap_fs > 8 and text_width(caption, cap_fs) > w - 18:
                cap_fs -= 1
            self.add_text(
                x + w // 2,
                y + h - 10,
                caption,
                font_size=cap_fs,
                fill=PALETTE["ink_body"],
                anchor="middle",
            )

    def arrow_line(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        color: str = PALETTE["ink_body"],
        stroke_width: int = 2,
        arrow_len: int = 8,
        half_w: int = 4,
        dasharray: str = "",
    ) -> None:
        """Draw a directed integer segment with a crisp filled polygon arrowhead at `(x2, y2)`."""
        dx = x2 - x1
        dy = y2 - y1
        if dx == 0 and dy == 0:
            return
        if dy == 0:
            step = arrow_len if dx > 0 else -arrow_len
            bx = x2 - step
            self.add_line(x1, y1, bx, y2, stroke=color, stroke_width=stroke_width, dasharray=dasharray)
            self.add_polygon([(x2, y2), (bx, y2 - half_w), (bx, y2 + half_w)], fill=color)
            return
        if dx == 0:
            step = arrow_len if dy > 0 else -arrow_len
            by = y2 - step
            self.add_line(x1, y1, x2, by, stroke=color, stroke_width=stroke_width, dasharray=dasharray)
            self.add_polygon([(x2, y2), (x2 - half_w, by), (x2 + half_w, by)], fill=color)
            return

        dist = max(1, _isquare_floor(dx * dx + dy * dy))
        bx = x2 - (dx * arrow_len) // dist
        by = y2 - (dy * arrow_len) // dist
        px = (-dy * half_w) // dist
        py = (dx * half_w) // dist
        if px == 0 and py == 0:
            px = 2
            py = -2
        self.add_line(x1, y1, bx, by, stroke=color, stroke_width=stroke_width, dasharray=dasharray)
        self.add_polygon(
            [(x2, y2), (bx + px, by + py), (bx - px, by - py)],
            fill=color,
        )

    def legend_row(
        self,
        x: int,
        y: int,
        items: list,
        font_size: int = 11,
        max_w: int = 1200,
    ) -> int:
        """Render wrapping horizontal swatch + label legend inside `[x, x + max_w]`."""
        cur_x = x + 2
        row_y = y
        limit_x = x + max_w - 4
        for entry in items:
            label = entry["name"]
            color = entry["color"]
            est_w = 18 + text_width(label, font_size)
            if cur_x > x + 2 and cur_x + est_w > limit_x:
                cur_x = x + 2
                row_y += 20
            self.add_solid_rect(cur_x, row_y + 3, 12, 12, fill=color, rx=2)
            lx = cur_x + 18
            tb = self.add_text(
                lx,
                row_y + 13,
                label,
                font_size=font_size,
                fill=PALETTE["ink_body"],
                anchor="start",
                font_weight="bold",
            )
            cur_x = tb[2] + 14
        return row_y + 22

    def place_callout_label(
        self,
        target_x: int,
        target_y: int,
        label: str,
        bounds: tuple,
        font_size: int = 11,
        color: str = PALETTE["ink_dark"],
        font_weight: str = "bold",
        mono: bool = False,
        draw_leader: bool = True,
    ) -> tuple:
        """Search integer candidate offsets around `(target_x, target_y)` for a 0-collision label slot."""
        bx1, by1, bx2, by2 = bounds
        candidates = []
        for dist in (12, 18, 26, 36, 50, 66, 84, 106, 130):
            candidates.extend(
                [
                    (target_x, target_y - dist, "middle"),
                    (target_x, target_y + dist + font_size // 2, "middle"),
                    (target_x + dist, target_y + 4, "start"),
                    (target_x - dist, target_y + 4, "end"),
                    (target_x + dist, target_y - dist + 4, "start"),
                    (target_x - dist, target_y - dist + 4, "end"),
                    (target_x + dist, target_y + dist + 4, "start"),
                    (target_x - dist, target_y + dist + 4, "end"),
                ]
            )
        for fs_try in (font_size, max(9, font_size - 1)):
            for cx, cy, anchor in candidates:
                tb = compute_text_bbox(cx, cy, fs_try, label, anchor)
                if tb[0] < bx1 or tb[1] < by1 or tb[2] > bx2 or tb[3] > by2:
                    continue
                if not self.can_place_text_bbox(tb, min_container_margin=6, min_gap=3):
                    continue
                if draw_leader:
                    mx = (tb[0] + tb[2]) // 2
                    my = (tb[1] + tb[3]) // 2
                    dx = mx - target_x
                    dy = my - target_y
                    d_len = _isquare_floor(dx * dx + dy * dy)
                    if d_len >= 28:
                        sx = target_x + (dx * 7) // d_len
                        sy = target_y + (dy * 7) // d_len
                        # Stop leader line outside `tb` expanded by 5px
                        ex = mx
                        ey = my
                        for step_num in range(d_len - 5, 8, -2):
                            tx_try = target_x + (dx * step_num) // d_len
                            ty_try = target_y + (dy * step_num) // d_len
                            if (
                                tx_try < tb[0] - 4
                                or tx_try > tb[2] + 4
                                or ty_try < tb[1] - 4
                                or ty_try > tb[3] + 4
                            ):
                                ex = tx_try
                                ey = ty_try
                                break
                        leader_clear = True
                        for existing in self._texts:
                            eb = existing["bbox"]
                            if segment_hits_box(sx, sy, ex, ey, eb[0] - 2, eb[1] - 2, eb[2] + 2, eb[3] + 2):
                                leader_clear = False
                                break
                        if leader_clear and not segment_hits_box(
                            sx, sy, ex, ey, tb[0] - 2, tb[1] - 2, tb[2] + 2, tb[3] + 2
                        ):
                            self.add_line(
                                sx,
                                sy,
                                ex,
                                ey,
                                stroke=color,
                                stroke_width=1,
                                dasharray="3 3",
                            )
                return self.add_text(
                    cx,
                    cy,
                    label,
                    font_size=fs_try,
                    fill=color,
                    anchor=anchor,
                    font_weight=font_weight,
                    mono=mono,
                )
        raise SvgValidationError(
            f"Could not find collision-free slot for callout {label!r} near ({target_x},{target_y})"
        )

    def int_bar_chart(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        categories: list,
        series: list,
        y_max: int = 0,
        y_ticks: list = None,
        y_label: str = "",
        show_values: bool = True,
    ) -> None:
        """Render an exact-integer single or grouped vertical bar chart."""
        if not categories or not series:
            raise ValueError("int_bar_chart requires non-empty categories and series")

        cur_y = y
        if len(series) > 1 or series[0].get("name"):
            legend_items = []
            for idx, s in enumerate(series):
                if s.get("name"):
                    legend_items.append(
                        {
                            "name": s["name"],
                            "color": s.get("color", SERIES_COLORS[idx % len(SERIES_COLORS)]),
                        }
                    )
            if legend_items:
                cur_y = self.legend_row(x, cur_y, legend_items, font_size=11, max_w=w)

        if y_label:
            self.add_text(
                x + 2,
                cur_y + 13,
                y_label,
                font_size=11,
                fill=PALETTE["ink_muted"],
                anchor="start",
                font_weight="bold",
            )
            cur_y += 20

        all_vals = []
        for s in series:
            for v in s["values"]:
                _require_int(v, "bar_value")
                if v < 0:
                    raise ValueError("int_bar_chart expects non-negative int values")
                all_vals.append(v)
        computed_max = max(all_vals) if all_vals else 1
        top_val = y_max if y_max > 0 else max(1, computed_max)

        if y_ticks is None:
            if top_val >= 4:
                step = max(1, top_val // 4)
                y_ticks = [0, step, step * 2, step * 3, top_val]
                y_ticks = sorted(list(set(y_ticks)))
            else:
                y_ticks = list(range(top_val + 1))

        tick_fs = 11
        max_tick_w = max(text_width(str(t), tick_fs) for t in y_ticks)
        plot_x1 = x + max_tick_w + 16
        plot_x2 = x + w - 8
        plot_y1 = cur_y + (22 if show_values else 8)

        # Check whether X category labels need two staggered rows
        n_cats = len(categories)
        cat_fs = 11
        slot_w = max(16, (plot_x2 - plot_x1 - 12) // n_cats)
        max_cat_w = max(text_width(str(c), cat_fs) for c in categories)
        stagger_x = max_cat_w + 6 > slot_w
        if stagger_x and max_cat_w + 6 > slot_w * 2:
            cat_fs = 10
        bottom_pad = 44 if stagger_x else 28
        plot_y2 = y + h - bottom_pad
        plot_h = max(30, plot_y2 - plot_y1)

        # Axes & exterior Y ticks (zero interior horizontal lines -> zero bar-label collisions)
        self.add_line(plot_x1, plot_y1 - 4, plot_x1, plot_y2, stroke=PALETTE["border_axis"], stroke_width=2)
        self.add_line(plot_x1, plot_y2, plot_x2, plot_y2, stroke=PALETTE["border_axis"], stroke_width=2)

        last_tick_y = -999
        for tv in sorted(y_ticks, reverse=True):
            if tv < 0 or tv > top_val:
                continue
            ty = plot_y2 - (tv * plot_h) // top_val
            if abs(ty - last_tick_y) < 15:
                continue
            self.add_line(plot_x1 - 5, ty, plot_x1, ty, stroke=PALETTE["border_axis"], stroke_width=1)
            self.add_text(
                plot_x1 - 8,
                ty + 4,
                str(tv),
                font_size=tick_fs,
                fill=PALETTE["ink_muted"],
                anchor="end",
                mono=True,
            )
            last_tick_y = ty

        n_series = len(series)
        usable_w = plot_x2 - plot_x1 - 16
        group_step = usable_w // n_cats
        group_w = max(8, (group_step * 7) // 10)
        bar_gap = 3 if n_series > 1 else 0
        bar_w = max(5, (group_w - bar_gap * (n_series - 1)) // n_series)
        actual_group_w = bar_w * n_series + bar_gap * (n_series - 1)

        bar_labels_to_place = []
        for c_idx, cat_name in enumerate(categories):
            gx = plot_x1 + 10 + c_idx * group_step + (group_step - actual_group_w) // 2
            cat_cx = gx + actual_group_w // 2
            cat_y = plot_y2 + 18 + (15 if (stagger_x and (c_idx & 1) == 1) else 0)
            self.add_line(cat_cx, plot_y2, cat_cx, plot_y2 + 4, stroke=PALETTE["border_axis"], stroke_width=1)
            self.add_text(
                cat_cx,
                cat_y,
                str(cat_name),
                font_size=cat_fs,
                fill=PALETTE["ink_body"],
                anchor="middle",
            )
            for s_idx, s in enumerate(series):
                val = s["values"][c_idx]
                color = s.get("color", SERIES_COLORS[s_idx % len(SERIES_COLORS)])
                bx = gx + s_idx * (bar_w + bar_gap)
                bh = (val * plot_h) // top_val
                if val > 0 and bh < 3:
                    bh = 3
                by = plot_y2 - bh
                if bh > 0:
                    self.add_solid_rect(bx, by, bar_w, bh, fill=color)
                if show_values:
                    v_texts = s.get("value_texts")
                    lbl_str = str(v_texts[c_idx]) if v_texts is not None else str(val)
                    bar_labels_to_place.append((bx + bar_w // 2, by, lbl_str, color))

        for bcx, top_y_bar, lbl_str, color in bar_labels_to_place:
            val_fs = 10
            lw = text_width(lbl_str, val_fs)
            lx = bcx
            if lx - (lw + 1) // 2 < plot_x1 + 5:
                lx = plot_x1 + 5 + (lw + 1) // 2
            if lx + (lw + 1) // 2 > plot_x2 - 2:
                lx = plot_x2 - 2 - (lw + 1) // 2
            placed = False
            for lift in (6, 18, 30):
                ly = top_y_bar - lift
                tb = compute_text_bbox(lx, ly, val_fs, lbl_str, "middle")
                if self.can_place_text_bbox(tb, min_container_margin=6, min_gap=2):
                    self.add_text(
                        lx,
                        ly,
                        lbl_str,
                        font_size=val_fs,
                        fill=color,
                        anchor="middle",
                        font_weight="bold",
                        mono=True,
                    )
                    placed = True
                    break
            if not placed:
                self.place_callout_label(
                    lx,
                    top_y_bar,
                    lbl_str,
                    bounds=(plot_x1 + 4, y, plot_x2, plot_y2 - 4),
                    font_size=9,
                    color=color,
                    mono=True,
                    draw_leader=False,
                )

    def int_line_plot(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        x_vals: list,
        series: list,
        x_label: str = "",
        y_label: str = "",
        y_min: int = None,
        y_max: int = None,
        x_ticks: list = None,
        y_ticks: list = None,
        vlines: list = None,
        hlines: list = None,
    ) -> None:
        """Render an exact-integer multi-series line plot with collision-free callout solver."""
        if not x_vals or not series:
            raise ValueError("int_line_plot requires non-empty x_vals and series")

        cur_y = y
        legend_items = []
        for idx, s in enumerate(series):
            if s.get("name"):
                legend_items.append(
                    {
                        "name": s["name"],
                        "color": s.get("color", SERIES_COLORS[idx % len(SERIES_COLORS)]),
                    }
                )
        if legend_items:
            cur_y = self.legend_row(x, cur_y, legend_items, font_size=11, max_w=w)

        if y_label:
            self.add_text(
                x + 2,
                cur_y + 13,
                y_label,
                font_size=11,
                fill=PALETTE["ink_muted"],
                anchor="start",
                font_weight="bold",
            )
            cur_y += 20

        all_y = []
        for s in series:
            for v in s["values"]:
                _require_int(v, "line_y")
                all_y.append(v)
        if hlines:
            for hl in hlines:
                all_y.append(_require_int(hl["y_val"], "hline_y"))

        ymin = y_min if y_min is not None else min(all_y)
        ymax = y_max if y_max is not None else max(all_y)
        if ymax <= ymin:
            ymax = ymin + 1

        xmin = min(x_vals)
        xmax = max(x_vals)
        if xmax <= xmin:
            xmax = xmin + 1

        if y_ticks is None:
            span = ymax - ymin
            if span >= 4:
                y_ticks = [
                    ymin,
                    ymin + span // 4,
                    ymin + (span * 2) // 4,
                    ymin + (span * 3) // 4,
                    ymax,
                ]
                y_ticks = sorted(list(set(y_ticks)))
            else:
                y_ticks = list(range(ymin, ymax + 1))

        if x_ticks is None:
            if len(x_vals) <= 8:
                x_ticks = list(x_vals)
            else:
                step_idx = max(1, (len(x_vals) - 1) // 5)
                x_ticks = [x_vals[i] for i in range(0, len(x_vals), step_idx)]
                if x_ticks[-1] != x_vals[-1]:
                    x_ticks.append(x_vals[-1])

        tick_fs = 11
        max_yw = max(text_width(str(t), tick_fs) for t in y_ticks)
        plot_x1 = x + max_yw + 16
        plot_x2 = x + w - 12
        plot_y1 = cur_y + 18
        plot_y2 = y + h - (44 if x_label else 26)
        plot_w = max(40, plot_x2 - plot_x1)
        plot_h = max(40, plot_y2 - plot_y1)

        def map_x(xv: int) -> int:
            return plot_x1 + 10 + ((xv - xmin) * (plot_w - 20)) // (xmax - xmin)

        def map_y(yv: int) -> int:
            return plot_y2 - 8 - ((yv - ymin) * (plot_h - 16)) // (ymax - ymin)

        self.add_line(plot_x1, plot_y1, plot_x1, plot_y2, stroke=PALETTE["border_axis"], stroke_width=2)
        self.add_line(plot_x1, plot_y2, plot_x2, plot_y2, stroke=PALETTE["border_axis"], stroke_width=2)

        last_ty = -999
        for tv in sorted(y_ticks, reverse=True):
            if tv < ymin or tv > ymax:
                continue
            py = map_y(tv)
            if abs(py - last_ty) < 15:
                continue
            self.add_line(plot_x1 - 5, py, plot_x1, py, stroke=PALETTE["border_axis"], stroke_width=1)
            self.add_text(
                plot_x1 - 8,
                py + 4,
                str(tv),
                font_size=tick_fs,
                fill=PALETTE["ink_muted"],
                anchor="end",
                mono=True,
            )
            last_ty = py

        last_tx_right = -999
        for xv in sorted(x_ticks):
            if xv < xmin or xv > xmax:
                continue
            px = map_x(xv)
            tw = text_width(str(xv), tick_fs)
            if px - (tw + 1) // 2 < last_tx_right + 6:
                continue
            self.add_line(px, plot_y2, px, plot_y2 + 5, stroke=PALETTE["border_axis"], stroke_width=1)
            self.add_text(
                px,
                plot_y2 + 19,
                str(xv),
                font_size=tick_fs,
                fill=PALETTE["ink_muted"],
                anchor="middle",
                mono=True,
            )
            last_tx_right = px + (tw + 1) // 2

        if x_label:
            self.add_text(
                (plot_x1 + plot_x2) // 2,
                y + h - 6,
                x_label,
                font_size=11,
                fill=PALETTE["ink_muted"],
                anchor="middle",
                font_weight="bold",
            )

        deferred_callouts = []

        if hlines:
            for hl in hlines:
                hy = map_y(hl["y_val"])
                hcol = hl.get("color", PALETTE["amber"])
                self.add_line(
                    plot_x1 + 2,
                    hy,
                    plot_x2,
                    hy,
                    stroke=hcol,
                    stroke_width=1,
                    dasharray="5 4",
                )
                if hl.get("label"):
                    deferred_callouts.append((plot_x1 + plot_w // 4, hy, hl["label"], hcol))

        if vlines:
            for vl in vlines:
                vx = map_x(vl["x_val"])
                vcol = vl.get("color", PALETTE["red"])
                self.add_line(
                    vx,
                    plot_y1,
                    vx,
                    plot_y2 - 2,
                    stroke=vcol,
                    stroke_width=2,
                    dasharray="5 4",
                )
                if vl.get("label"):
                    deferred_callouts.append((vx, plot_y1 + 22, vl["label"], vcol))

        for s_idx, s in enumerate(series):
            color = s.get("color", SERIES_COLORS[s_idx % len(SERIES_COLORS)])
            vals = s["values"]
            pts = [(map_x(x_vals[i]), map_y(vals[i])) for i in range(len(x_vals))]
            self.add_polyline(
                pts,
                stroke=color,
                stroke_width=s.get("stroke_width", 2),
                dasharray=s.get("dasharray", ""),
            )
            show_markers = s.get("markers", len(x_vals) <= 24)
            pt_labels = s.get("point_labels", {})
            for i, (px, py) in enumerate(pts):
                if show_markers or i in pt_labels:
                    self.add_circle(px, py, r=4, fill=color, stroke=PALETTE["bg_card"], stroke_width=1)
                if i in pt_labels:
                    deferred_callouts.append((px, py, pt_labels[i], color))

        callout_bounds = (plot_x1 + 6, cur_y, plot_x2, plot_y2 - 6)
        for tx, ty, lbl, col in deferred_callouts:
            self.place_callout_label(
                tx,
                ty,
                lbl,
                bounds=callout_bounds,
                font_size=10,
                color=col,
                mono=True,
                draw_leader=True,
            )

    def eggbox_grid(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        d_classes: list,
        font_size: int = 11,
    ) -> None:
        """Render Green's D-class R/L/H eggbox matrices highlighting group H-classes."""
        cur_y = y
        for d_spec in d_classes:
            d_title = d_spec.get("name", "")
            grid = d_spec["grid"]
            r_labels = d_spec.get("r_labels", [])
            l_labels = d_spec.get("l_labels", [])
            nrows = len(grid)
            ncols = len(grid[0]) if nrows > 0 else 0
            if nrows == 0 or ncols == 0:
                continue

            if d_title:
                self.add_text(
                    x + 2,
                    cur_y + 14,
                    d_title,
                    font_size=font_size,
                    fill=PALETTE["ink_dark"],
                    anchor="start",
                    font_weight="bold",
                )
                cur_y += 22

            r_hdr_w = 0
            if r_labels:
                r_hdr_w = max(text_width(str(rl), font_size - 1) for rl in r_labels) + 12

            fs_cell = font_size
            max_cell_txt_w = 12
            for row in grid:
                for cell in row:
                    txt = cell["label"] if type(cell) is dict else str(cell)
                    tw = text_width(txt, fs_cell)
                    if tw > max_cell_txt_w:
                        max_cell_txt_w = tw

            avail_w = w - r_hdr_w - 4
            cw = max(max_cell_txt_w + 16, min(116, avail_w // ncols))
            if cw * ncols > avail_w:
                cw = avail_w // ncols
                if max_cell_txt_w + 14 > cw and fs_cell > 9:
                    fs_cell -= 1

            ch = max(26, fs_cell + 16)

            if l_labels:
                for c_idx, ll in enumerate(l_labels):
                    cx = x + r_hdr_w + c_idx * cw + cw // 2
                    self.add_text(
                        cx,
                        cur_y + 12,
                        str(ll),
                        font_size=fs_cell - 1,
                        fill=PALETTE["ink_muted"],
                        anchor="middle",
                        mono=True,
                    )
                cur_y += 18

            for r_idx, row in enumerate(grid):
                ry = cur_y + r_idx * ch
                if r_idx < len(r_labels):
                    self.add_text(
                        x + r_hdr_w - 8,
                        centered_text_y(ry, ch, fs_cell - 1),
                        str(r_labels[r_idx]),
                        font_size=fs_cell - 1,
                        fill=PALETTE["ink_muted"],
                        anchor="end",
                        mono=True,
                    )
                for c_idx, cell in enumerate(row):
                    cx = x + r_hdr_w + c_idx * cw
                    if type(cell) is dict:
                        lbl = str(cell.get("label", ""))
                        is_grp = bool(cell.get("is_group", False))
                        is_idem = bool(cell.get("is_idempotent", False))
                        if is_idem and not lbl.endswith("*"):
                            lbl = lbl + "*"
                        fill = cell.get(
                            "fill",
                            PALETTE["bg_green"] if is_grp else PALETTE["bg_subtle"],
                        )
                        border = cell.get(
                            "border",
                            PALETTE["green"] if is_grp else PALETTE["border_muted"],
                        )
                        tcol = cell.get(
                            "text_color",
                            PALETTE["teal"] if is_grp else PALETTE["ink_body"],
                        )
                        fw = "bold" if (is_grp or is_idem) else "normal"
                    else:
                        lbl = str(cell)
                        fill = PALETTE["bg_subtle"]
                        border = PALETTE["border_muted"]
                        tcol = PALETTE["ink_body"]
                        fw = "bold" if "*" in lbl else "normal"

                    self.add_container_rect(
                        cx,
                        ry,
                        cw,
                        ch,
                        fill=fill,
                        stroke=border,
                        stroke_width=1,
                    )
                    self.add_text(
                        cx + cw // 2,
                        centered_text_y(ry, ch, fs_cell),
                        lbl,
                        font_size=fs_cell,
                        fill=tcol,
                        anchor="middle",
                        font_weight=fw,
                        mono=True,
                    )
            cur_y += nrows * ch + 14

    def cascade_diagram(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        stages: list,
        input_label: str = "sigma_t",
        output_label: str = "y_t",
        formula: str = "",
    ) -> None:
        """Render a Krohn-Rhodes wreath cascade `A_1 wr ... wr A_l` with 0 wire-text crossings."""
        if not stages:
            raise ValueError("cascade_diagram requires at least 1 stage")

        top_y = y + 4
        if formula:
            f_fs = 12
            while f_fs > 9 and text_width(formula, f_fs) > w - 12:
                f_fs -= 1
            self.add_text(
                x + 4,
                top_y + 13,
                formula,
                font_size=f_fs,
                fill=PALETTE["ink_dark"],
                anchor="start",
                font_weight="bold",
                mono=True,
            )
            top_y += 24

        in_w = max(58, text_width(input_label, 11) + 18)
        in_h = 28
        out_w = max(52, text_width(output_label, 11) + 18)
        out_h = 28

        bus_y = top_y + 16
        self.badge_pill(
            x + 2,
            bus_y - in_h // 2,
            in_w,
            in_h,
            input_label,
            bg_color=PALETTE["bg_banner"],
            border_color=PALETTE["ink_body"],
            text_color=PALETTE["ink_light"],
            font_size=11,
            mono=True,
        )

        stage_y = bus_y + 28
        stage_h = min(82, max(54, y + h - stage_y - 6))
        mid_y = stage_y + stage_h // 2

        out_x = x + w - out_w - 2
        self.badge_pill(
            out_x,
            mid_y - out_h // 2,
            out_w,
            out_h,
            output_label,
            bg_color=PALETTE["bg_blue"],
            border_color=PALETTE["blue"],
            text_color=PALETTE["blue"],
            font_size=11,
            mono=True,
        )

        n_stages = len(stages)
        stages_x1 = x + 2 + in_w + 14
        stages_x2 = out_x - 24
        gap_w = 34 if n_stages <= 4 else 22
        stage_w = max(64, (stages_x2 - stages_x1 - gap_w * max(0, n_stages - 1)) // n_stages)

        last_cx = stages_x1 + (n_stages - 1) * (stage_w + gap_w) + stage_w // 2
        self.add_line(
            x + 2 + in_w + 3,
            bus_y,
            last_cx,
            bus_y,
            stroke=PALETTE["ink_body"],
            stroke_width=2,
        )

        for idx, st in enumerate(stages):
            sx = stages_x1 + idx * (stage_w + gap_w)
            scx = sx + stage_w // 2
            s_fill = st.get("fill", PALETTE["bg_subtle"])
            s_border = st.get("border", PALETTE["purple"])
            self.add_container_rect(
                sx,
                stage_y,
                stage_w,
                stage_h,
                fill=s_fill,
                stroke=s_border,
                stroke_width=2,
                rx=6,
            )
            self.arrow_line(
                scx,
                bus_y,
                scx,
                stage_y - 3,
                color=PALETTE["ink_body"],
                stroke_width=2,
                arrow_len=7,
                half_w=4,
            )

            s_name = str(st.get("name", f"A_{idx + 1}"))
            s_kind = str(st.get("kind", ""))
            s_info = str(st.get("states_info", ""))
            name_fs = 12
            while name_fs > 9 and text_width(s_name, name_fs) > stage_w - 14:
                name_fs -= 1
            sub_fs = 10
            while sub_fs > 8 and (
                text_width(s_kind, sub_fs) > stage_w - 14
                or text_width(s_info, sub_fs) > stage_w - 14
            ):
                sub_fs -= 1

            if s_kind and s_info and stage_h >= 68:
                self.add_text(
                    scx,
                    stage_y + 21,
                    s_name,
                    font_size=name_fs,
                    fill=PALETTE["ink_dark"],
                    anchor="middle",
                    font_weight="bold",
                    mono=True,
                )
                self.add_text(
                    scx,
                    stage_y + 40,
                    s_kind,
                    font_size=sub_fs,
                    fill=PALETTE["ink_muted"],
                    anchor="middle",
                )
                self.add_text(
                    scx,
                    stage_y + 58,
                    s_info,
                    font_size=sub_fs,
                    fill=s_border,
                    anchor="middle",
                    font_weight="bold",
                    mono=True,
                )
            elif s_kind or s_info:
                sub_line = s_kind if s_kind else s_info
                self.add_text(
                    scx,
                    stage_y + (stage_h * 2) // 5,
                    s_name,
                    font_size=name_fs,
                    fill=PALETTE["ink_dark"],
                    anchor="middle",
                    font_weight="bold",
                    mono=True,
                )
                self.add_text(
                    scx,
                    stage_y + (stage_h * 4) // 5 - 3,
                    sub_line,
                    font_size=sub_fs,
                    fill=PALETTE["ink_muted"],
                    anchor="middle",
                )
            else:
                self.add_text(
                    scx,
                    centered_text_y(stage_y, stage_h, name_fs),
                    s_name,
                    font_size=name_fs,
                    fill=PALETTE["ink_dark"],
                    anchor="middle",
                    font_weight="bold",
                    mono=True,
                )

            if idx + 1 < n_stages:
                ax1 = sx + stage_w + 3
                ax2 = sx + stage_w + gap_w - 3
                self.arrow_line(
                    ax1,
                    mid_y,
                    ax2,
                    mid_y,
                    color=PALETTE["purple"],
                    stroke_width=2,
                    arrow_len=7,
                    half_w=4,
                )
                wr_tb = compute_text_bbox((ax1 + ax2) // 2, mid_y - 9, 9, "wr", "middle")
                if self.can_place_text_bbox(wr_tb, min_container_margin=6, min_gap=2):
                    self.add_text(
                        (ax1 + ax2) // 2,
                        mid_y - 9,
                        "wr",
                        font_size=9,
                        fill=PALETTE["purple"],
                        anchor="middle",
                        font_weight="bold",
                        mono=True,
                    )

        last_right = stages_x1 + (n_stages - 1) * (stage_w + gap_w) + stage_w
        self.arrow_line(
            last_right + 3,
            mid_y,
            out_x - 3,
            mid_y,
            color=PALETTE["blue"],
            stroke_width=2,
            arrow_len=7,
            half_w=4,
        )

    def table_grid(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        headers: list,
        rows: list,
        col_widths: list = None,
        col_aligns: list = None,
        row_fills: dict = None,
        cell_fills: dict = None,
        cell_text_colors: dict = None,
        font_size: int = 11,
        row_height: int = 28,
        mono_cols: set = None,
    ) -> None:
        """Render a publication-grade data table with guaranteed `>= 6px` cell margins."""
        ncols = len(headers)
        if ncols == 0:
            return
        total_rows = 1 + len(rows)
        rh = row_height
        if total_rows * rh > h:
            rh = max(24, h // total_rows)
        fs = font_size
        if rh < fs + 14:
            fs = max(9, rh - 14)

        if col_widths is None:
            natural = []
            for c_idx in range(ncols):
                mw = text_width(str(headers[c_idx]), fs) + 16
                for r in rows:
                    if c_idx < len(r):
                        cw_try = text_width(str(r[c_idx]), fs) + 16
                        if cw_try > mw:
                            mw = cw_try
                natural.append(mw)
            nat_sum = sum(natural)
            col_widths = [(nw * w) // nat_sum for nw in natural]
            col_widths[-1] += w - sum(col_widths)

        if col_aligns is None:
            col_aligns = ["middle"] * ncols
        if row_fills is None:
            row_fills = {}
        if cell_fills is None:
            cell_fills = {}
        if cell_text_colors is None:
            cell_text_colors = {}
        if mono_cols is None:
            mono_cols = set()

        # Header row
        cx = x
        for c_idx, hdr in enumerate(headers):
            cw = col_widths[c_idx]
            self.add_container_rect(
                cx,
                y,
                cw,
                rh,
                fill=PALETTE["bg_banner"],
                stroke=PALETTE["ink_body"],
                stroke_width=1,
            )
            h_fs = fs
            while h_fs > 8 and text_width(str(hdr), h_fs) > cw - 14:
                h_fs -= 1
            self.add_text(
                cx + cw // 2,
                centered_text_y(y, rh, h_fs),
                str(hdr),
                font_size=h_fs,
                fill=PALETTE["ink_light"],
                anchor="middle",
                font_weight="bold",
            )
            cx += cw

        # Body rows
        for r_idx, row in enumerate(rows):
            ry = y + (r_idx + 1) * rh
            if ry + rh > y + h + 2:
                break
            default_bg = row_fills.get(
                r_idx,
                PALETTE["bg_card"] if (r_idx & 1) == 0 else PALETTE["bg_subtle"],
            )
            cx = x
            for c_idx in range(ncols):
                cw = col_widths[c_idx]
                cell_val = str(row[c_idx]) if c_idx < len(row) else ""
                c_bg = cell_fills.get((r_idx, c_idx), default_bg)
                c_fg = cell_text_colors.get((r_idx, c_idx), PALETTE["ink_dark"])
                self.add_container_rect(
                    cx,
                    ry,
                    cw,
                    rh,
                    fill=c_bg,
                    stroke=PALETTE["border_muted"],
                    stroke_width=1,
                )
                c_fs = fs
                while c_fs > 8 and text_width(cell_val, c_fs) > cw - 14:
                    c_fs -= 1
                align = col_aligns[c_idx]
                if align == "start":
                    tx = cx + 8
                elif align == "end":
                    tx = cx + cw - 8
                else:
                    tx = cx + cw // 2
                fw = "bold" if (r_idx, c_idx) in cell_fills or (r_idx, c_idx) in cell_text_colors else "normal"
                self.add_text(
                    tx,
                    centered_text_y(ry, rh, c_fs),
                    cell_val,
                    font_size=c_fs,
                    fill=c_fg,
                    anchor=align,
                    font_weight=fw,
                    mono=(c_idx in mono_cols),
                )
                cx += cw

    # ------------------------------------------------------------------
    # Pre-Flight Collision & Zero-Float Verification
    # ------------------------------------------------------------------

    def _build_raw_svg(self) -> str:
        header = (
            f'<svg xmlns="{SVG_NS}" width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}">'
        )
        lines = [header]
        lines.extend(self._xml_nodes)
        lines.append("</svg>\n")
        return "\n".join(lines)

    def assert_clean(self) -> dict:
        """Verify semantic bar/border/line/circle/text constraints AND raw-XML audit."""
        # 1. Semantic solid-rect check (forbids text even deep inside a bar or swatch)
        for t_rec in self._texts:
            tb = t_rec["bbox"]
            for srect in self._solid_rects:
                rx1 = srect["x"]
                ry1 = srect["y"]
                rx2 = rx1 + srect["w"]
                ry2 = ry1 + srect["h"]
                pad = (srect["stroke_w"] + 1) // 2 + 1
                if boxes_overlap(tb, (rx1, ry1, rx2, ry2), pad=pad):
                    raise SvgValidationError(
                        f"Text-to-solid-bar collision: {t_rec['label']!r} {tb} vs bar {(rx1, ry1, rx2, ry2)}"
                    )
        # 2. Full zero-context raw XML parse & geometry audit
        raw_svg = self._build_raw_svg()
        return audit_svg_xml(raw_svg, min_container_margin=6)

    def to_svg(self) -> str:
        """Validate cleanliness and return final SVG XML string."""
        self.assert_clean()
        return self._build_raw_svg()

    def save(self, path: str) -> dict:
        """Validate cleanliness, write `.svg` to disk, and return audit report."""
        svg_text = self.to_svg()
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(svg_text)
        return audit_svg_xml(svg_text, min_container_margin=6)


# ----------------------------------------------------------------------
# Wave 0 Self-Test Suite (`python3 -I -m simulator.svg_engine --self-test`)
# ----------------------------------------------------------------------

def _det_int(mat: list) -> int:
    """Exact integer determinant for small self-test verification."""
    n = len(mat)
    if n == 1:
        return mat[0][0]
    if n == 2:
        return mat[0][0] * mat[1][1] - mat[0][1] * mat[1][0]
    total = 0
    for c in range(n):
        val = mat[0][c]
        if val == 0:
            continue
        minor = [
            [mat[r][k] for k in range(n) if k != c]
            for r in range(1, n)
        ]
        sign = -1 if (c & 1) == 1 else 1
        total += sign * val * _det_int(minor)
    return total


def _verify_ast_hygiene() -> None:
    """Verify simulator/*.py contain 0 floats, 0 `/`, and 0 banned identifiers."""
    sim_dir = os.path.dirname(os.path.abspath(__file__))
    banned_names = {
        "float",
        "complex",
        "isinstance",
        "limit_denominator",
        "sin",
        "cos",
        "tan",
        "atan",
        "atan2",
        "asin",
        "acos",
        "sqrt",
        "exp",
        "log",
        "log2",
        "log10",
        "isclose",
        "isnan",
        "isinf",
    }
    for fname in sorted(os.listdir(sim_dir)):
        if not fname.endswith(".py"):
            continue
        fpath = os.path.join(sim_dir, fname)
        with open(fpath, "r", encoding="utf-8") as fh:
            src = fh.read()
        tree = ast.parse(src, filename=fpath)
        for node in ast.walk(tree):
            if type(node) is ast.Constant:
                v = node.value
                if type(v) not in (int, str, bool, bytes, type(None)):
                    raise AssertionError(f"Forbidden constant {v!r} in {fname}")
            elif type(node) is ast.Div:
                raise AssertionError(f"Forbidden `/` division operator in {fname}")
            elif type(node) is ast.Name and node.id in banned_names:
                raise AssertionError(f"Forbidden identifier `{node.id}` in {fname}")
            elif type(node) is ast.Attribute and node.attr in banned_names:
                raise AssertionError(f"Forbidden attribute `.{node.attr}` in {fname}")


def _verify_prng() -> None:
    """Verify SplitMix64 determinism, exact rational reduction, and SO(d, Z) matrices."""
    rng_a = SplitMix64(DEFAULT_SEED)
    rng_b = SplitMix64(DEFAULT_SEED)

    u_seq_a = [rng_a.next_u64() for _ in range(32)]
    u_seq_b = [rng_b.next_u64() for _ in range(32)]
    if u_seq_a != u_seq_b:
        raise AssertionError("SplitMix64 next_u64 non-deterministic")

    for _ in range(40):
        ia = rng_a.rand_int(-250, 250)
        ib = rng_b.rand_int(-250, 250)
        if ia != ib or type(ia) is not int or ia < -250 or ia > 250:
            raise AssertionError("rand_int mismatch or out of bounds")

    items_a = ["U_2", "D_4", "Q_8", "A_4", "T_3", "A_5", "S_5"]
    items_b = list(items_a)
    if rng_a.choice(items_a) != rng_b.choice(items_b):
        raise AssertionError("choice mismatch")
    if rng_a.shuffle(items_a) != rng_b.shuffle(items_b):
        raise AssertionError("shuffle mismatch")

    for _ in range(60):
        ra = rng_a.rand_rat(100, 100)
        rb = rng_b.rand_rat(100, 100)
        if ra != rb:
            raise AssertionError("rand_rat mismatch")
        p, q = ra
        if type(p) is not int or type(q) is not int or q < 1 or gcd(abs(p), q) != 1:
            raise AssertionError(f"Unreduced rational {ra}")

    for d in (1, 2, 3, 4):
        for force_so in (False, True):
            ma = rng_a.rand_signed_perm_matrix(d, det_one=force_so)
            mb = rng_b.rand_signed_perm_matrix(d, det_one=force_so)
            if ma != mb:
                raise AssertionError("rand_signed_perm_matrix mismatch")
            # Verify M^T M == I_d
            for i in range(d):
                for j in range(d):
                    dot = sum(ma[k][i] * ma[k][j] for k in range(d))
                    expected = 1 if i == j else 0
                    if dot != expected:
                        raise AssertionError("Matrix not orthogonal")
            det_v = _det_int(ma)
            if force_so and det_v != 1:
                raise AssertionError(f"Expected det +1, got {det_v}")
            if not force_so and det_v not in (-1, 1):
                raise AssertionError(f"Expected det +-1, got {det_v}")


def _verify_svg_clean_and_traps() -> dict:
    """Exercise all high-level layout helpers and verify adversarial collision traps."""
    canvas = SvgCanvas()
    canvas.header_banner(
        "Krohn-Rhodes Sequence Decompiler: Wave 0 Engine Verification",
        "Pure-Integer 1400x900 Canvas | Zero Floats | Conservative Bounding-Box Pre-Flight Guard",
        badge_text="GATE 0 READY",
    )

    # Panel 1: Top-left grouped bar chart
    p1 = canvas.panel_card(
        16,
        98,
        676,
        382,
        title="A. Denominator Bits vs Horizon T",
        subtitle="AHAT LCM Swell vs Division-Free Coupled Tropical-RASP",
    )
    canvas.int_bar_chart(
        p1[0],
        p1[1],
        p1[2],
        p1[3],
        categories=["T=6", "T=12", "T=20", "T=40", "T=60"],
        series=[
            {"name": "AHAT Denom Bits", "values": [7, 19, 28, 59, 88], "color": PALETTE["red"]},
            {"name": "Tropical-RASP Bits", "values": [0, 0, 0, 0, 0], "color": PALETTE["green"]},
        ],
        y_max=100,
        y_label="Denominator Bits",
    )

    # Panel 2: Top-right line plot with vline/hline & collision-avoiding callouts
    p2 = canvas.panel_card(
        708,
        98,
        676,
        382,
        title="B. Integer bfloat16 Phase Cliff Trajectory",
        subtitle="Exact Degree-5 Chebyshev Bisector Sign Flip at T* = 252",
        accent_color=PALETTE["red"],
    )
    canvas.int_line_plot(
        p2[0],
        p2[1],
        p2[2],
        p2[3],
        x_vals=[1, 50, 100, 150, 200, 251, 252, 300],
        series=[
            {
                "name": "Sector Margin (scaled)",
                "values": [-95, -76, -58, -39, -20, -1, 1, 19],
                "color": PALETTE["blue"],
                "point_labels": {5: "T=251 (-)", 6: "T*=252 (+)"},
            }
        ],
        x_label="Sequence Length T",
        y_label="Scaled S_5 Sign Margin",
        y_min=-100,
        y_max=40,
        vlines=[{"x_val": 252, "label": "Cliff T*=252", "color": PALETTE["red"]}],
        hlines=[{"y_val": 0, "label": "Sector Boundary", "color": PALETTE["amber"]}],
    )

    # Panel 3: Bottom-left Eggbox + Krohn-Rhodes Cascade
    p3 = canvas.panel_card(
        16,
        496,
        676,
        390,
        title="C. Green's Eggbox & Wreath Cascade",
        subtitle="Flip-Flop U_2 Dual Idempotent R-Class & Holonomy Cascade",
        accent_color=PALETTE["purple"],
    )
    canvas.eggbox_grid(
        p3[0],
        p3[1],
        p3[2],
        154,
        d_classes=[
            {
                "name": "U_2 Non-Trivial D-Class (1 R-class, 2 L-classes, 2 Idempotents)",
                "r_labels": ["R_1"],
                "l_labels": ["L_a", "L_b"],
                "grid": [
                    [
                        {"label": "a*", "is_group": True, "fill": PALETTE["bg_red"], "border": PALETTE["red"], "text_color": PALETTE["red_dark"]},
                        {"label": "b*", "is_group": True, "fill": PALETTE["bg_red"], "border": PALETTE["red"], "text_color": PALETTE["red_dark"]},
                    ]
                ],
            }
        ],
    )
    canvas.cascade_diagram(
        p3[0],
        p3[1] + 158,
        p3[2],
        p3[3] - 158,
        stages=[
            {"name": "U_2", "kind": "Reset", "states_info": "|Q|=2", "fill": PALETTE["bg_blue"], "border": PALETTE["blue"]},
            {"name": "Z_3", "kind": "Abelian", "states_info": "p=3", "fill": PALETTE["bg_green"], "border": PALETTE["green"]},
            {"name": "A_5", "kind": "Simple", "states_info": "|G|=60", "fill": PALETTE["bg_red"], "border": PALETTE["red"]},
        ],
        input_label="sigma_t",
        output_label="q_T",
        formula="Holonomy Cascade: U_2 wr Z_3 wr A_5",
    )

    # Panel 4: Bottom-right Structured Table + KPI Callouts
    p4 = canvas.panel_card(
        708,
        496,
        676,
        390,
        title="D. Arithmetic Staircase & Gate Verification",
        subtitle="Exact HNF Lattice Conjugation & Hasse-Witt Dimensions",
        accent_color=PALETTE["green"],
    )
    kpi_w = (p4[2] - 16) // 3
    canvas.stat_callout(p4[0], p4[1], kpi_w, 82, "OOB Elements", "0", "1400x900 Guard", PALETTE["green"])
    canvas.stat_callout(p4[0] + kpi_w + 8, p4[1], kpi_w, 82, "Text Overlaps", "0", "AABB + Helly Check", PALETTE["blue"])
    canvas.stat_callout(p4[0] + (kpi_w + 8) * 2, p4[1], kpi_w, 82, "Float Tokens", "0", "Pure Z Arithmetic", PALETTE["purple"])

    canvas.table_grid(
        p4[0],
        p4[1] + 98,
        p4[2],
        p4[3] - 98,
        headers=["Group", "|G|", "d_O(R)", "d_GL(Z)", "d_O(Q)", "Status"],
        rows=[
            ["Z_5", "5", "2", "4", "5", "CERTIFIED"],
            ["A_5", "60", "3", "4", "5", "CERTIFIED"],
            ["S_5", "120", "4", "4", "5", "CERTIFIED"],
            ["Dic_3", "12", "4", "4", "6", "HASSE-WITT +2"],
        ],
        cell_fills={
            (0, 5): PALETTE["bg_green"],
            (1, 5): PALETTE["bg_green"],
            (2, 5): PALETTE["bg_green"],
            (3, 5): PALETTE["bg_amber"],
        },
        cell_text_colors={
            (0, 5): PALETTE["teal"],
            (1, 5): PALETTE["teal"],
            (2, 5): PALETTE["teal"],
            (3, 5): PALETTE["amber_dark"],
        },
        mono_cols={0, 1, 2, 3, 4, 5},
    )

    svg_str = canvas.to_svg()
    report = audit_svg_xml(svg_str)

    # Adversarial Negative Collision Traps (must all raise SvgValidationError)
    # 1. OOB trap
    c_oob = SvgCanvas()
    c_oob.add_text(1380, 50, "OVERFLOW_RIGHT", font_size=14)
    _expect_svg_error(c_oob.assert_clean, "OOB")

    # 2. Text-to-text overlap trap
    c_tt = SvgCanvas()
    c_tt.add_text(100, 100, "First Line", font_size=14)
    c_tt.add_text(105, 104, "Colliding Line", font_size=14)
    _expect_svg_error(c_tt.assert_clean, "text-to-text")

    # 3. Text-to-container-border trap (< 6px margin)
    c_border = SvgCanvas()
    c_border.add_container_rect(100, 100, 200, 60)
    c_border.add_text(102, 130, "Too Close To Left Border", font_size=12)
    _expect_svg_error(c_border.assert_clean, "border")

    # 4. Text-to-solid-bar trap
    c_bar = SvgCanvas()
    c_bar.add_solid_rect(200, 200, 80, 120)
    c_bar.add_text(240, 260, "Inside Bar", font_size=11, anchor="middle")
    _expect_svg_error(c_bar.assert_clean, "bar")

    # 5. Text-to-line trap
    c_line = SvgCanvas()
    c_line.add_text(300, 300, "Target Label", font_size=14)
    c_line.add_line(290, 280, 360, 315, stroke_width=2)
    _expect_svg_error(c_line.assert_clean, "line")

    # 6. Text-to-circle trap
    c_circ = SvgCanvas()
    c_circ.add_circle(400, 400, r=6)
    c_circ.add_text(404, 402, "Hits Marker", font_size=12)
    _expect_svg_error(c_circ.assert_clean, "circle")

    # 7. Decimal attribute trap (constructed without float literals in source)
    bad_num = str(1) + "." + str(5)
    bad_svg = svg_str.replace('stroke-width="2"', f'stroke-width="{bad_num}"', 1)
    _expect_svg_error(lambda: audit_svg_xml(bad_svg), "decimal_attr")

    return report


def _expect_svg_error(fn, tag: str) -> None:
    caught = False
    try:
        fn()
    except SvgValidationError:
        caught = True
    if not caught:
        raise AssertionError(f"Expected SvgValidationError for trap `{tag}`")


def run_self_test() -> dict:
    """Execute complete Wave 0 self-test under a 20-second SIGALRM guard."""
    if hasattr(signal, "SIGALRM"):
        signal.alarm(20)
    try:
        _verify_ast_hygiene()
        _verify_prng()
        report = _verify_svg_clean_and_traps()
        return report
    finally:
        if hasattr(signal, "SIGALRM"):
            signal.alarm(0)


def main(argv: list = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if "--self-test" in args or not args:
        report = run_self_test()
        print(
            "SIMULATOR WAVE 0 SELF-TEST PASS | "
            f"elements={report['element_count']} texts={report['text_count']} "
            f"oob={report['oob']} overlaps=0 floats=0"
        )
        return 0
    print(f"Unknown arguments: {args}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
