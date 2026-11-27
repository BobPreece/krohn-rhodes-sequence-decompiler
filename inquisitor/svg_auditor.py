"""Constitutional Zero-Float Integer SVG Geometric & Overlap Auditor (1400x900).

Enforces across all rendered `1400x900` SVG figures:
1. Exact root `<svg>` canvas attributes: `viewBox="0 0 1400 900"`, `width="1400"`, `height="900"`.
2. Zero floating-point or scientific-notation numbers in SVG attributes.
3. Zero Out-Of-Bounds (`OOB == 0`): every primitive and conservative `<text>` bounding box
   satisfies `0 <= x1 <= x2 <= 1400` and `0 <= y1 <= y2 <= 900`.
4. Zero Text-to-Text overlaps (`text_text_overlaps == 0`): every pair of `<text>` runs
   satisfies `max(a.x1, b.x1) >= min(a.x2, b.x2) or max(a.y1, b.y1) >= min(a.y2, b.y2)`.
5. Zero Text-to-Geometry overlaps (`text_geom_overlaps == 0`): `<text>` bounding boxes
   never intersect `<line>`, `<polyline>`, `<polygon>`, `<path>` strokes, `<rect>` border
   strokes, bars/swatches, or unenclosed `<circle>`/`<ellipse>` primitives.

EXACT CONSERVATIVE INTEGER `<text>` BOUNDING-BOX FORMULA (SHARED WITH `@simulator`):
-----------------------------------------------------------------------------------
For stripped text string `s` (`n = len(s) >= 1`) at integer anchor `(x, y)` with integer
`font_size >= 1` (default `12`), `text_anchor` in `{"start", "middle", "end"}` (default `"start"`),
and `dominant_baseline` in `{"alphabetic", "auto", "middle", "central", "hanging"}`
(default `"alphabetic"`):

    char_w  = (font_size * 3 + 4) // 5        # ceil(3/5 * font_size) per character
    width   = len(s) * char_w
    ascent  = (font_size * 4 + 4) // 5        # ceil(4/5 * font_size)
    descent = (font_size + 4) // 5            # ceil(1/5 * font_size)
    total_h = ascent + descent

Horizontal `[lx1, lx2]`:
  - `text-anchor="start"` : `[x, x + width]`
  - `text-anchor="middle"`: `[x - width // 2, x + (width - width // 2)]`
  - `text-anchor="end"`   : `[x - width, x]`

Vertical `[ly1, ly2]`:
  - `dominant-baseline="alphabetic"` (default): `[y - ascent, y + descent]`
  - `dominant-baseline="middle"|"central"`    : `[y - total_h // 2, y + (total_h - total_h // 2)]`
  - `dominant-baseline="hanging"`             : `[y, y + total_h]`

Transformed through any ancestor/element integer `translate(dx, dy)` and `rotate(k*90[, cx, cy])`.
"""

import argparse
from dataclasses import dataclass, field
import os
import re
import signal
import sys
from typing import Dict, FrozenSet, List, Optional, Sequence, Tuple
import xml.etree.ElementTree as ET

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from inquisitor.ast_scanner import scan_svg_source

STAGE_ALARM_SECONDS = 20
CANVAS_WIDTH = 1400
CANVAS_HEIGHT = 900

NON_RENDERED_TAGS: FrozenSet[str] = frozenset({
    "defs",
    "clipPath",
    "mask",
    "marker",
    "pattern",
    "linearGradient",
    "radialGradient",
    "style",
    "title",
    "desc",
    "metadata",
    "symbol",
    "filter",
})

# Exact 2D integer affine matrix: ((a, b, tx), (c, d, ty))
Affine2D = Tuple[Tuple[int, int, int], Tuple[int, int, int]]
IDENTITY_AFFINE: Affine2D = ((1, 0, 0), (0, 1, 0))

_TRANSFORM_OP_RE = re.compile(r"([A-Za-z]+)\s*\(([^)]*)\)")
_INT_SPLIT_RE = re.compile(r"[\s,]+")
_PATH_TOKEN_RE = re.compile(
    r"[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?"
)
_STRICT_INT_RE = re.compile(r"^[+-]?\d+$")


def _start_stage_alarm(seconds: int = STAGE_ALARM_SECONDS) -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(seconds)


def _clear_stage_alarm() -> None:
    if hasattr(signal, "SIGALRM"):
        signal.alarm(0)


def _strip_ns(tag_or_attr: str) -> str:
    if tag_or_attr.startswith("{"):
        idx = tag_or_attr.find("}")
        if idx != -1:
            return tag_or_attr[idx + 1 :]
    return tag_or_attr


@dataclass(frozen=True)
class BBox:
    x1: int
    y1: int
    x2: int
    y2: int

    def is_within_canvas(self, w: int = CANVAS_WIDTH, h: int = CANVAS_HEIGHT) -> bool:
        return 0 <= self.x1 <= self.x2 <= w and 0 <= self.y1 <= self.y2 <= h


@dataclass(frozen=True)
class TextRun:
    bbox: BBox
    text: str
    line_no: int


@dataclass(frozen=True)
class SegmentPrim:
    px: int
    py: int
    qx: int
    qy: int
    half_sw: int
    label: str
    line_no: int


@dataclass(frozen=True)
class RectPrim:
    bbox: BBox
    fill: str
    stroke: str
    stroke_width: int
    data_role: str
    data_kind: str
    line_no: int


@dataclass(frozen=True)
class CirclePrim:
    cx: int
    cy: int
    r: int
    fill: str
    stroke: str
    stroke_width: int
    data_role: str
    line_no: int


@dataclass(frozen=True)
class EllipsePrim:
    cx: int
    cy: int
    rx: int
    ry: int
    fill: str
    stroke: str
    stroke_width: int
    data_role: str
    line_no: int


@dataclass(frozen=True)
class SvgIssue:
    file_path: str
    line: int
    category: str
    message: str

    def format_line(self) -> str:
        return f"{self.file_path}:{self.line}: [{self.category}] {self.message}"


@dataclass
class SvgAuditResult:
    file_path: str
    text_count: int = 0
    geom_count: int = 0
    oob_count: int = 0
    text_text_overlaps: int = 0
    text_geom_overlaps: int = 0
    structural_errors: int = 0
    issues: List[SvgIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return (
            self.oob_count == 0
            and self.text_text_overlaps == 0
            and self.text_geom_overlaps == 0
            and self.structural_errors == 0
            and len(self.issues) == 0
        )


def _compose_affine(m1: Affine2D, m2: Affine2D) -> Affine2D:
    (a1, b1, tx1), (c1, d1, ty1) = m1
    (a2, b2, tx2), (c2, d2, ty2) = m2
    return (
        (a1 * a2 + b1 * c2, a1 * b2 + b1 * d2, a1 * tx2 + b1 * ty2 + tx1),
        (c1 * a2 + d1 * c2, c1 * b2 + d1 * d2, c1 * tx2 + d1 * ty2 + ty1),
    )


def _apply_affine_pt(m: Affine2D, x: int, y: int) -> Tuple[int, int]:
    (a, b, tx), (c, d, ty) = m
    return (a * x + b * y + tx, c * x + d * y + ty)


def _apply_affine_bbox(m: Affine2D, box: BBox) -> BBox:
    corners = [
        _apply_affine_pt(m, box.x1, box.y1),
        _apply_affine_pt(m, box.x2, box.y1),
        _apply_affine_pt(m, box.x1, box.y2),
        _apply_affine_pt(m, box.x2, box.y2),
    ]
    xs = [pt[0] for pt in corners]
    ys = [pt[1] for pt in corners]
    return BBox(min(xs), min(ys), max(xs), max(ys))


def _parse_int_px(raw_val: Optional[str], default: int) -> Optional[int]:
    if raw_val is None:
        return default
    s = raw_val.strip()
    if s.endswith("px"):
        s = s[:-2].strip()
    if not _STRICT_INT_RE.match(s):
        return None
    return int(s)


def _parse_style_dict(style_str: Optional[str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if not style_str:
        return out
    for part in style_str.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def _parse_transform(
    transform_str: Optional[str],
    filename: str,
    line_no: int,
    issues: List[SvgIssue],
) -> Tuple[Affine2D, int]:
    """Parse integer `translate(dx[, dy])` and `rotate(k*90[, cx, cy])` transforms."""
    if not transform_str or not transform_str.strip():
        return IDENTITY_AFFINE, 0

    cur = IDENTITY_AFFINE
    err_count = 0
    pos = 0
    s = transform_str.strip()
    for match in _TRANSFORM_OP_RE.finditer(s):
        gap = s[pos : match.start()].strip(", \t\r\n")
        if gap:
            issues.append(
                SvgIssue(
                    file_path=filename,
                    line=line_no,
                    category="UNSUPPORTED_TRANSFORM",
                    message=f"Malformed transform syntax near {gap!r} in {transform_str!r}",
                )
            )
            err_count += 1
        pos = match.end()
        op_name = match.group(1)
        arg_tokens = [t for t in _INT_SPLIT_RE.split(match.group(2).strip()) if t]
        int_args: List[int] = []
        bad_arg = False
        for tok in arg_tokens:
            if not _STRICT_INT_RE.match(tok):
                issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=line_no,
                        category="NON_INTEGER_TRANSFORM",
                        message=f"Non-integer transform argument {tok!r} in {transform_str!r}",
                    )
                )
                err_count += 1
                bad_arg = True
                break
            int_args.append(int(tok))
        if bad_arg:
            continue

        if op_name == "translate":
            if len(int_args) == 1:
                dx, dy = int_args[0], 0
            elif len(int_args) == 2:
                dx, dy = int_args[0], int_args[1]
            else:
                issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=line_no,
                        category="UNSUPPORTED_TRANSFORM",
                        message=f"Invalid translate() arg count in {transform_str!r}",
                    )
                )
                err_count += 1
                continue
            cur = _compose_affine(cur, ((1, 0, dx), (0, 1, dy)))
        elif op_name == "rotate":
            if len(int_args) not in (1, 3):
                issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=line_no,
                        category="UNSUPPORTED_TRANSFORM",
                        message=f"Invalid rotate() arg count in {transform_str!r}",
                    )
                )
                err_count += 1
                continue
            deg = int_args[0]
            if deg % 90 != 0:
                issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=line_no,
                        category="UNSUPPORTED_TRANSFORM",
                        message=(
                            f"Only orthogonal 90-degree integer rotations supported in zero-float SVG; "
                            f"got rotate({deg})"
                        ),
                    )
                )
                err_count += 1
                continue
            cx = int_args[1] if len(int_args) == 3 else 0
            cy = int_args[2] if len(int_args) == 3 else 0
            q = (deg % 360) // 90
            if q == 0:
                rot_m: Affine2D = ((1, 0, 0), (0, 1, 0))
            elif q == 1:
                rot_m = ((0, -1, 0), (1, 0, 0))
            elif q == 2:
                rot_m = ((-1, 0, 0), (0, -1, 0))
            else:
                rot_m = ((0, 1, 0), (-1, 0, 0))
            step_m = _compose_affine(
                ((1, 0, cx), (0, 1, cy)),
                _compose_affine(rot_m, ((1, 0, -cx), (0, 1, -cy))),
            )
            cur = _compose_affine(cur, step_m)
        else:
            issues.append(
                SvgIssue(
                    file_path=filename,
                    line=line_no,
                    category="UNSUPPORTED_TRANSFORM",
                    message=f"Unsupported SVG transform '{op_name}(...)' in {transform_str!r}",
                )
            )
            err_count += 1

    trailing = s[pos:].strip(", \t\r\n")
    if trailing:
        issues.append(
            SvgIssue(
                file_path=filename,
                line=line_no,
                category="UNSUPPORTED_TRANSFORM",
                message=f"Trailing transform syntax {trailing!r} in {transform_str!r}",
            )
        )
        err_count += 1

    return cur, err_count


def compute_text_bbox(
    x: int,
    y: int,
    text: str,
    font_size: int = 12,
    text_anchor: str = "start",
    dominant_baseline: str = "alphabetic",
) -> BBox:
    """Compute exact conservative integer bounding box for an SVG `<text>` run."""
    fs = max(1, font_size)
    n_chars = len(text)
    char_w = (fs * 3 + 4) // 5
    width = n_chars * char_w

    anchor = text_anchor.strip().lower()
    if anchor == "middle":
        half_left = width // 2
        lx1 = x - half_left
        lx2 = x + (width - half_left)
    elif anchor == "end":
        lx1 = x - width
        lx2 = x
    else:
        lx1 = x
        lx2 = x + width

    ascent = (fs * 4 + 4) // 5
    descent = (fs + 4) // 5
    total_h = ascent + descent

    baseline = dominant_baseline.strip().lower()
    if baseline in ("middle", "central"):
        half_up = total_h // 2
        ly1 = y - half_up
        ly2 = y + (total_h - half_up)
    elif baseline == "hanging":
        ly1 = y
        ly2 = y + total_h
    else:
        ly1 = y - ascent
        ly2 = y + descent

    return BBox(lx1, ly1, lx2, ly2)


def boxes_overlap_interior(a: BBox, b: BBox) -> bool:
    """Return True iff closed integer boxes have positive-area overlap (`max < min` on both axes)."""
    return max(a.x1, b.x1) < min(a.x2, b.x2) and max(a.y1, b.y1) < min(a.y2, b.y2)


def box_strictly_inside(inner: BBox, outer: BBox, pad: int = 1) -> bool:
    """Return True iff `inner` sits strictly inside `outer` with integer margin `pad`."""
    return (
        outer.x1 + pad <= inner.x1
        and inner.x2 <= outer.x2 - pad
        and outer.y1 + pad <= inner.y1
        and inner.y2 <= outer.y2 - pad
    )


def segment_intersects_box(
    px: int,
    py: int,
    qx: int,
    qy: int,
    box: BBox,
    half_sw: int = 0,
) -> bool:
    """Exact zero-float integer segment-vs-AABB intersection (inflated by `half_sw`)."""
    rx1 = box.x1 - half_sw
    ry1 = box.y1 - half_sw
    rx2 = box.x2 + half_sw
    ry2 = box.y2 + half_sw

    ux1 = max(min(px, qx), rx1)
    ux2 = min(max(px, qx), rx2)
    if ux1 > ux2:
        return False

    uy1 = max(min(py, qy), ry1)
    uy2 = min(max(py, qy), ry2)
    if uy1 > uy2:
        return False

    dx = qx - px
    dy = qy - py
    c1 = dx * (uy1 - py) - dy * (ux1 - px)
    c2 = dx * (uy1 - py) - dy * (ux2 - px)
    c3 = dx * (uy2 - py) - dy * (ux1 - px)
    c4 = dx * (uy2 - py) - dy * (ux2 - px)

    min_c = min(c1, c2, c3, c4)
    max_c = max(c1, c2, c3, c4)
    return min_c <= 0 <= max_c


@dataclass(frozen=True)
class InheritedStyle:
    font_size: int = 12
    text_anchor: str = "start"
    dominant_baseline: str = "alphabetic"
    fill: str = "#000000"
    stroke: str = "none"
    stroke_width: int = 1


def _resolve_style(
    elem: ET.Element,
    parent_style: InheritedStyle,
    filename: str,
    line_no: int,
    issues: List[SvgIssue],
) -> Tuple[InheritedStyle, int]:
    inline_css = _parse_style_dict(elem.attrib.get("style"))
    err_count = 0

    def get_prop(name: str) -> Optional[str]:
        if name in inline_css:
            return inline_css[name]
        return elem.attrib.get(name)

    fs_raw = get_prop("font-size")
    if fs_raw is not None:
        fs_val = _parse_int_px(fs_raw, parent_style.font_size)
        if fs_val is None or fs_val <= 0:
            issues.append(
                SvgIssue(
                    file_path=filename,
                    line=line_no,
                    category="INVALID_FONT_SIZE",
                    message=f"Invalid integer font-size={fs_raw!r}",
                )
            )
            err_count += 1
            font_size = parent_style.font_size
        else:
            font_size = fs_val
    else:
        font_size = parent_style.font_size

    sw_raw = get_prop("stroke-width")
    if sw_raw is not None:
        sw_val = _parse_int_px(sw_raw, parent_style.stroke_width)
        if sw_val is None or sw_val < 0:
            issues.append(
                SvgIssue(
                    file_path=filename,
                    line=line_no,
                    category="INVALID_STROKE_WIDTH",
                    message=f"Invalid integer stroke-width={sw_raw!r}",
                )
            )
            err_count += 1
            stroke_width = parent_style.stroke_width
        else:
            stroke_width = sw_val
    else:
        stroke_width = parent_style.stroke_width

    text_anchor = get_prop("text-anchor") or parent_style.text_anchor
    dominant_baseline = get_prop("dominant-baseline") or parent_style.dominant_baseline
    fill = get_prop("fill") or parent_style.fill
    stroke = get_prop("stroke") or parent_style.stroke

    return (
        InheritedStyle(
            font_size=font_size,
            text_anchor=text_anchor,
            dominant_baseline=dominant_baseline,
            fill=fill,
            stroke=stroke,
            stroke_width=stroke_width,
        ),
        err_count,
    )


def _parse_points_list(
    points_str: str,
    filename: str,
    line_no: int,
    issues: List[SvgIssue],
) -> Tuple[List[Tuple[int, int]], int]:
    tokens = [t for t in _INT_SPLIT_RE.split(points_str.strip()) if t]
    if len(tokens) % 2 != 0:
        issues.append(
            SvgIssue(
                file_path=filename,
                line=line_no,
                category="INVALID_POINTS",
                message=f"Odd number of coordinate tokens in points={points_str!r}",
            )
        )
        return [], 1
    pts: List[Tuple[int, int]] = []
    for i in range(0, len(tokens), 2):
        tx, ty = tokens[i], tokens[i + 1]
        if not (_STRICT_INT_RE.match(tx) and _STRICT_INT_RE.match(ty)):
            issues.append(
                SvgIssue(
                    file_path=filename,
                    line=line_no,
                    category="NON_INTEGER_COORDINATE",
                    message=f"Non-integer coordinate ({tx!r}, {ty!r}) in points attribute",
                )
            )
            return [], 1
        pts.append((int(tx), int(ty)))
    return pts, 0


def _parse_path_segments(
    d_str: str,
    affine: Affine2D,
    half_sw: int,
    filename: str,
    line_no: int,
    issues: List[SvgIssue],
) -> Tuple[List[SegmentPrim], Optional[BBox], int]:
    """Parse integer SVG `<path d='...'>` into exact transformed chord segments & bbox."""
    tokens = _PATH_TOKEN_RE.findall(d_str)
    if not tokens:
        return [], None, 0

    segments: List[SegmentPrim] = []
    all_pts: List[Tuple[int, int]] = []
    idx = 0
    n = len(tokens)
    cur_x, cur_y = 0, 0
    start_x, start_y = 0, 0
    prev_ctrl_x, prev_ctrl_y = 0, 0
    prev_cmd = ""
    cmd = ""

    def read_int() -> Optional[int]:
        nonlocal idx
        if idx >= n:
            return None
        tok = tokens[idx]
        idx += 1
        if not _STRICT_INT_RE.match(tok):
            return None
        return int(tok)

    def has_next_num() -> bool:
        return idx < n and tokens[idx] not in "MmLlHhVvCcSsQqTtAaZz"

    def record_pt(lx: int, ly: int) -> Tuple[int, int]:
        pt = _apply_affine_pt(affine, lx, ly)
        all_pts.append(pt)
        return pt

    def emit_seg(x0: int, y0: int, x1: int, y1: int) -> None:
        p0 = record_pt(x0, y0)
        p1 = record_pt(x1, y1)
        segments.append(
            SegmentPrim(
                px=p0[0],
                py=p0[1],
                qx=p1[0],
                qy=p1[1],
                half_sw=half_sw,
                label="path",
                line_no=line_no,
            )
        )

    while idx < n:
        if tokens[idx] in "MmLlHhVvCcSsQqTtAaZz":
            cmd = tokens[idx]
            idx += 1
        elif not cmd:
            issues.append(
                SvgIssue(
                    file_path=filename,
                    line=line_no,
                    category="INVALID_PATH",
                    message=f"Path must begin with a moveto command: {d_str!r}",
                )
            )
            return [], None, 1

        if cmd in ("Z", "z"):
            if (cur_x, cur_y) != (start_x, start_y):
                emit_seg(cur_x, cur_y, start_x, start_y)
            cur_x, cur_y = start_x, start_y
            prev_ctrl_x, prev_ctrl_y = cur_x, cur_y
            prev_cmd = cmd
            cmd = ""
            continue

        if cmd in ("M", "m"):
            first = True
            while has_next_num() or first:
                vx = read_int()
                vy = read_int()
                if vx is None or vy is None:
                    issues.append(
                        SvgIssue(
                            file_path=filename,
                            line=line_no,
                            category="INVALID_PATH",
                            message=f"Invalid integer moveto coordinate in d={d_str!r}",
                        )
                    )
                    return [], None, 1
                nx = vx if cmd == "M" else cur_x + vx
                ny = vy if cmd == "M" else cur_y + vy
                if first:
                    cur_x, cur_y = nx, ny
                    start_x, start_y = nx, ny
                    record_pt(cur_x, cur_y)
                    first = False
                else:
                    emit_seg(cur_x, cur_y, nx, ny)
                    cur_x, cur_y = nx, ny
                prev_ctrl_x, prev_ctrl_y = cur_x, cur_y
                prev_cmd = cmd
            continue

        if cmd in ("L", "l"):
            while has_next_num():
                vx = read_int()
                vy = read_int()
                if vx is None or vy is None:
                    issues.append(
                        SvgIssue(
                            file_path=filename,
                            line=line_no,
                            category="INVALID_PATH",
                            message=f"Invalid integer lineto coordinate in d={d_str!r}",
                        )
                    )
                    return [], None, 1
                nx = vx if cmd == "L" else cur_x + vx
                ny = vy if cmd == "L" else cur_y + vy
                emit_seg(cur_x, cur_y, nx, ny)
                cur_x, cur_y = nx, ny
                prev_ctrl_x, prev_ctrl_y = cur_x, cur_y
                prev_cmd = cmd
            continue

        if cmd in ("H", "h"):
            while has_next_num():
                vx = read_int()
                if vx is None:
                    issues.append(
                        SvgIssue(
                            file_path=filename,
                            line=line_no,
                            category="INVALID_PATH",
                            message=f"Invalid integer H coordinate in d={d_str!r}",
                        )
                    )
                    return [], None, 1
                nx = vx if cmd == "H" else cur_x + vx
                emit_seg(cur_x, cur_y, nx, cur_y)
                cur_x = nx
                prev_ctrl_x, prev_ctrl_y = cur_x, cur_y
                prev_cmd = cmd
            continue

        if cmd in ("V", "v"):
            while has_next_num():
                vy = read_int()
                if vy is None:
                    issues.append(
                        SvgIssue(
                            file_path=filename,
                            line=line_no,
                            category="INVALID_PATH",
                            message=f"Invalid integer V coordinate in d={d_str!r}",
                        )
                    )
                    return [], None, 1
                ny = vy if cmd == "V" else cur_y + vy
                emit_seg(cur_x, cur_y, cur_x, ny)
                cur_y = ny
                prev_ctrl_x, prev_ctrl_y = cur_x, cur_y
                prev_cmd = cmd
            continue

        if cmd in ("Q", "q", "T", "t"):
            while has_next_num():
                if cmd in ("Q", "q"):
                    cx_raw = read_int()
                    cy_raw = read_int()
                    ex_raw = read_int()
                    ey_raw = read_int()
                    if None in (cx_raw, cy_raw, ex_raw, ey_raw):
                        issues.append(
                            SvgIssue(
                                file_path=filename,
                                line=line_no,
                                category="INVALID_PATH",
                                message=f"Invalid integer Q Bezier args in d={d_str!r}",
                            )
                        )
                        return [], None, 1
                    assert cx_raw is not None and cy_raw is not None
                    assert ex_raw is not None and ey_raw is not None
                    ctrl_x = cx_raw if cmd == "Q" else cur_x + cx_raw
                    ctrl_y = cy_raw if cmd == "Q" else cur_y + cy_raw
                    end_x = ex_raw if cmd == "Q" else cur_x + ex_raw
                    end_y = ey_raw if cmd == "Q" else cur_y + ey_raw
                else:
                    ex_raw = read_int()
                    ey_raw = read_int()
                    if ex_raw is None or ey_raw is None:
                        issues.append(
                            SvgIssue(
                                file_path=filename,
                                line=line_no,
                                category="INVALID_PATH",
                                message=f"Invalid integer T Bezier args in d={d_str!r}",
                            )
                        )
                        return [], None, 1
                    if prev_cmd in ("Q", "q", "T", "t"):
                        ctrl_x = 2 * cur_x - prev_ctrl_x
                        ctrl_y = 2 * cur_y - prev_ctrl_y
                    else:
                        ctrl_x, ctrl_y = cur_x, cur_y
                    end_x = ex_raw if cmd == "T" else cur_x + ex_raw
                    end_y = ey_raw if cmd == "T" else cur_y + ey_raw

                px, py = cur_x, cur_y
                for step in range(1, 9):
                    u = 8 - step
                    sx = (u * u * cur_x + 2 * u * step * ctrl_x + step * step * end_x + 32) // 64
                    sy = (u * u * cur_y + 2 * u * step * ctrl_y + step * step * end_y + 32) // 64
                    emit_seg(px, py, sx, sy)
                    px, py = sx, sy
                prev_ctrl_x, prev_ctrl_y = ctrl_x, ctrl_y
                cur_x, cur_y = end_x, end_y
                prev_cmd = cmd
            continue

        if cmd in ("C", "c", "S", "s"):
            while has_next_num():
                if cmd in ("C", "c"):
                    c1x_r = read_int()
                    c1y_r = read_int()
                    c2x_r = read_int()
                    c2y_r = read_int()
                    ex_r = read_int()
                    ey_r = read_int()
                    if None in (c1x_r, c1y_r, c2x_r, c2y_r, ex_r, ey_r):
                        issues.append(
                            SvgIssue(
                                file_path=filename,
                                line=line_no,
                                category="INVALID_PATH",
                                message=f"Invalid integer C Bezier args in d={d_str!r}",
                            )
                        )
                        return [], None, 1
                    assert c1x_r is not None and c1y_r is not None
                    assert c2x_r is not None and c2y_r is not None
                    assert ex_r is not None and ey_r is not None
                    c1x = c1x_r if cmd == "C" else cur_x + c1x_r
                    c1y = c1y_r if cmd == "C" else cur_y + c1y_r
                    c2x = c2x_r if cmd == "C" else cur_x + c2x_r
                    c2y = c2y_r if cmd == "C" else cur_y + c2y_r
                    end_x = ex_r if cmd == "C" else cur_x + ex_r
                    end_y = ey_r if cmd == "C" else cur_y + ey_r
                else:
                    c2x_r = read_int()
                    c2y_r = read_int()
                    ex_r = read_int()
                    ey_r = read_int()
                    if None in (c2x_r, c2y_r, ex_r, ey_r):
                        issues.append(
                            SvgIssue(
                                file_path=filename,
                                line=line_no,
                                category="INVALID_PATH",
                                message=f"Invalid integer S Bezier args in d={d_str!r}",
                            )
                        )
                        return [], None, 1
                    assert c2x_r is not None and c2y_r is not None
                    assert ex_r is not None and ey_r is not None
                    if prev_cmd in ("C", "c", "S", "s"):
                        c1x = 2 * cur_x - prev_ctrl_x
                        c1y = 2 * cur_y - prev_ctrl_y
                    else:
                        c1x, c1y = cur_x, cur_y
                    c2x = c2x_r if cmd == "S" else cur_x + c2x_r
                    c2y = c2y_r if cmd == "S" else cur_y + c2y_r
                    end_x = ex_r if cmd == "S" else cur_x + ex_r
                    end_y = ey_r if cmd == "S" else cur_y + ey_r

                px, py = cur_x, cur_y
                for step in range(1, 9):
                    u = 8 - step
                    sx = (
                        u * u * u * cur_x
                        + 3 * u * u * step * c1x
                        + 3 * u * step * step * c2x
                        + step * step * step * end_x
                        + 256
                    ) // 512
                    sy = (
                        u * u * u * cur_y
                        + 3 * u * u * step * c1y
                        + 3 * u * step * step * c2y
                        + step * step * step * end_y
                        + 256
                    ) // 512
                    emit_seg(px, py, sx, sy)
                    px, py = sx, sy
                prev_ctrl_x, prev_ctrl_y = c2x, c2y
                cur_x, cur_y = end_x, end_y
                prev_cmd = cmd
            continue

        if cmd in ("A", "a"):
            while has_next_num():
                vals = [read_int() for _ in range(7)]
                if any(v is None for v in vals):
                    issues.append(
                        SvgIssue(
                            file_path=filename,
                            line=line_no,
                            category="INVALID_PATH",
                            message=f"Invalid integer A arc args in d={d_str!r}",
                        )
                    )
                    return [], None, 1
                ex_r = vals[5]
                ey_r = vals[6]
                assert ex_r is not None and ey_r is not None
                end_x = ex_r if cmd == "A" else cur_x + ex_r
                end_y = ey_r if cmd == "A" else cur_y + ey_r
                emit_seg(cur_x, cur_y, end_x, end_y)
                cur_x, cur_y = end_x, end_y
                prev_ctrl_x, prev_ctrl_y = cur_x, cur_y
                prev_cmd = cmd
            continue

        break

    if not all_pts:
        return segments, None, 0
    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    return segments, BBox(min(xs), min(ys), max(xs), max(ys)), 0


def audit_svg_string(svg_text: str, filename: str = "<memory>") -> SvgAuditResult:
    """Perform full zero-float, OOB, text-text, and text-geometry audit on an SVG string."""
    result = SvgAuditResult(file_path=filename)

    # 1. Structural & zero-float attribute check via ast_scanner.scan_svg_source
    struct_viols = scan_svg_source(svg_text, filename=filename)
    if struct_viols:
        for v in struct_viols:
            result.structural_errors += 1
            result.issues.append(
                SvgIssue(
                    file_path=filename,
                    line=v.line,
                    category=v.category,
                    message=v.message,
                )
            )
        if any(v.category in ("SVG_XML_ERROR", "SVG_EMPTY", "SVG_ROOT_TAG") for v in struct_viols):
            return result

    # 2. Parse XML with line map
    parser = ET.XMLPullParser(["start"])
    line_map: Dict[int, int] = {}
    root: Optional[ET.Element] = None
    for line_no, chunk in enumerate(svg_text.splitlines(keepends=True), start=1):
        parser.feed(chunk)
        for _event, elem in parser.read_events():
            if root is None:
                root = elem
            line_map[id(elem)] = line_no
    parser.close()
    for _event, elem in parser.read_events():
        if root is None:
            root = elem
        line_map[id(elem)] = 1

    if root is None:
        return result

    text_runs: List[TextRun] = []
    segments: List[SegmentPrim] = []
    rects: List[RectPrim] = []
    circles: List[CirclePrim] = []
    ellipses: List[EllipsePrim] = []
    solid_marker_boxes: List[Tuple[BBox, str, int]] = []

    def record_oob_if_needed(box: BBox, kind: str, line_no: int, detail: str = "") -> None:
        if not box.is_within_canvas(CANVAS_WIDTH, CANVAS_HEIGHT):
            result.oob_count += 1
            suffix = f" ({detail})" if detail else ""
            result.issues.append(
                SvgIssue(
                    file_path=filename,
                    line=line_no,
                    category="OOB_ELEMENT",
                    message=(
                        f"<{kind}>{suffix} bbox ({box.x1}, {box.y1}, {box.x2}, {box.y2}) "
                        f"outside [0, {CANVAS_WIDTH}]x[0, {CANVAS_HEIGHT}]"
                    ),
                )
            )

    def read_elem_int(elem: ET.Element, attr: str, default: int, line_no: int) -> Optional[int]:
        val = _parse_int_px(elem.attrib.get(attr), default)
        if val is None:
            result.structural_errors += 1
            result.issues.append(
                SvgIssue(
                    file_path=filename,
                    line=line_no,
                    category="NON_INTEGER_COORDINATE",
                    message=f"<{_strip_ns(elem.tag)}> attribute {attr}={elem.attrib.get(attr)!r} is not an integer",
                )
            )
        return val

    def extract_text_elem(elem: ET.Element, affine: Affine2D, style: InheritedStyle, line_no: int) -> None:
        x_base = read_elem_int(elem, "x", 0, line_no)
        y_base = read_elem_int(elem, "y", 0, line_no)
        dx_base = read_elem_int(elem, "dx", 0, line_no)
        dy_base = read_elem_int(elem, "dy", 0, line_no)
        if None in (x_base, y_base, dx_base, dy_base):
            return
        assert x_base is not None and y_base is not None
        assert dx_base is not None and dy_base is not None

        cur_x = x_base + dx_base
        cur_y = y_base + dy_base

        tspan_children = [ch for ch in list(elem) if _strip_ns(ch.tag) == "tspan"]
        has_positioned_tspan = any(
            any(k in ch.attrib for k in ("x", "y", "dx", "dy")) for ch in tspan_children
        )

        if not has_positioned_tspan:
            full_txt = "".join(elem.itertext()).strip()
            if not full_txt:
                return
            local_box = compute_text_bbox(
                x=cur_x,
                y=cur_y,
                text=full_txt,
                font_size=style.font_size,
                text_anchor=style.text_anchor,
                dominant_baseline=style.dominant_baseline,
            )
            world_box = _apply_affine_bbox(affine, local_box)
            text_runs.append(TextRun(bbox=world_box, text=full_txt, line_no=line_no))
            record_oob_if_needed(world_box, "text", line_no, repr(full_txt[:32]))
            return

        if elem.text and elem.text.strip():
            lead_txt = elem.text.strip()
            local_box = compute_text_bbox(
                x=cur_x,
                y=cur_y,
                text=lead_txt,
                font_size=style.font_size,
                text_anchor=style.text_anchor,
                dominant_baseline=style.dominant_baseline,
            )
            world_box = _apply_affine_bbox(affine, local_box)
            text_runs.append(TextRun(bbox=world_box, text=lead_txt, line_no=line_no))
            record_oob_if_needed(world_box, "text", line_no, repr(lead_txt[:32]))

        for ch in list(elem):
            if _strip_ns(ch.tag) != "tspan":
                continue
            ch_line = line_map.get(id(ch), line_no)
            ch_style, st_err = _resolve_style(ch, style, filename, ch_line, result.issues)
            result.structural_errors += st_err
            if "x" in ch.attrib:
                xv = read_elem_int(ch, "x", cur_x, ch_line)
                if xv is None:
                    continue
                cur_x = xv
            if "y" in ch.attrib:
                yv = read_elem_int(ch, "y", cur_y, ch_line)
                if yv is None:
                    continue
                cur_y = yv
            if "dx" in ch.attrib:
                dxv = read_elem_int(ch, "dx", 0, ch_line)
                if dxv is None:
                    continue
                cur_x += dxv
            if "dy" in ch.attrib:
                dyv = read_elem_int(ch, "dy", 0, ch_line)
                if dyv is None:
                    continue
                cur_y += dyv
            span_txt = "".join(ch.itertext()).strip()
            if span_txt:
                local_box = compute_text_bbox(
                    x=cur_x,
                    y=cur_y,
                    text=span_txt,
                    font_size=ch_style.font_size,
                    text_anchor=ch_style.text_anchor,
                    dominant_baseline=ch_style.dominant_baseline,
                )
                world_box = _apply_affine_bbox(affine, local_box)
                text_runs.append(TextRun(bbox=world_box, text=span_txt, line_no=ch_line))
                record_oob_if_needed(world_box, "tspan", ch_line, repr(span_txt[:32]))

    def walk(elem: ET.Element, parent_affine: Affine2D, parent_style: InheritedStyle) -> None:
        tag = _strip_ns(elem.tag)
        if tag in NON_RENDERED_TAGS:
            return
        if elem.attrib.get("display", "").strip().lower() == "none":
            return
        if elem.attrib.get("visibility", "").strip().lower() == "hidden":
            return

        line_no = line_map.get(id(elem), 1)
        local_affine, tr_err = _parse_transform(
            elem.attrib.get("transform"), filename, line_no, result.issues
        )
        result.structural_errors += tr_err
        cur_affine = _compose_affine(parent_affine, local_affine)

        cur_style, st_err = _resolve_style(elem, parent_style, filename, line_no, result.issues)
        result.structural_errors += st_err

        has_stroke = cur_style.stroke.strip().lower() != "none" and cur_style.stroke_width > 0
        half_sw = cur_style.stroke_width // 2 if has_stroke else 0

        if tag == "text":
            extract_text_elem(elem, cur_affine, cur_style, line_no)
            return

        if tag == "rect":
            rx = read_elem_int(elem, "x", 0, line_no)
            ry = read_elem_int(elem, "y", 0, line_no)
            rw = read_elem_int(elem, "width", 0, line_no)
            rh = read_elem_int(elem, "height", 0, line_no)
            if None in (rx, ry, rw, rh):
                return
            assert rx is not None and ry is not None and rw is not None and rh is not None
            if rw < 0 or rh < 0:
                result.structural_errors += 1
                result.issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=line_no,
                        category="NEGATIVE_DIMENSION",
                        message=f"<rect> negative width/height ({rw}, {rh})",
                    )
                )
                return
            world_box = _apply_affine_bbox(cur_affine, BBox(rx, ry, rx + rw, ry + rh))
            result.geom_count += 1
            record_oob_if_needed(world_box, "rect", line_no)

            is_full_canvas = (
                world_box.x1 == 0
                and world_box.y1 == 0
                and world_box.x2 == CANVAS_WIDTH
                and world_box.y2 == CANVAS_HEIGHT
            )
            data_role = elem.attrib.get("data-role", "").strip().lower()
            data_kind = elem.attrib.get("data-kind", "").strip().lower()
            if not is_full_canvas:
                rects.append(
                    RectPrim(
                        bbox=world_box,
                        fill=cur_style.fill.strip().lower(),
                        stroke=cur_style.stroke.strip().lower(),
                        stroke_width=cur_style.stroke_width,
                        data_role=data_role,
                        data_kind=data_kind,
                        line_no=line_no,
                    )
                )
                if has_stroke:
                    edges = [
                        (world_box.x1, world_box.y1, world_box.x2, world_box.y1),
                        (world_box.x2, world_box.y1, world_box.x2, world_box.y2),
                        (world_box.x2, world_box.y2, world_box.x1, world_box.y2),
                        (world_box.x1, world_box.y2, world_box.x1, world_box.y1),
                    ]
                    for px, py, qx, qy in edges:
                        segments.append(
                            SegmentPrim(
                                px=px,
                                py=py,
                                qx=qx,
                                qy=qy,
                                half_sw=half_sw,
                                label="rect-border",
                                line_no=line_no,
                            )
                        )

        elif tag == "circle":
            cx = read_elem_int(elem, "cx", 0, line_no)
            cy = read_elem_int(elem, "cy", 0, line_no)
            r = read_elem_int(elem, "r", 0, line_no)
            if None in (cx, cy, r):
                return
            assert cx is not None and cy is not None and r is not None
            if r < 0:
                result.structural_errors += 1
                result.issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=line_no,
                        category="NEGATIVE_DIMENSION",
                        message=f"<circle> negative radius r={r}",
                    )
                )
                return
            wc_x, wc_y = _apply_affine_pt(cur_affine, cx, cy)
            world_box = BBox(wc_x - r, wc_y - r, wc_x + r, wc_y + r)
            result.geom_count += 1
            record_oob_if_needed(world_box, "circle", line_no)
            circles.append(
                CirclePrim(
                    cx=wc_x,
                    cy=wc_y,
                    r=r,
                    fill=cur_style.fill.strip().lower(),
                    stroke=cur_style.stroke.strip().lower(),
                    stroke_width=cur_style.stroke_width if has_stroke else 0,
                    data_role=elem.attrib.get("data-role", "").strip().lower(),
                    line_no=line_no,
                )
            )

        elif tag == "ellipse":
            cx = read_elem_int(elem, "cx", 0, line_no)
            cy = read_elem_int(elem, "cy", 0, line_no)
            rx = read_elem_int(elem, "rx", 0, line_no)
            ry = read_elem_int(elem, "ry", 0, line_no)
            if None in (cx, cy, rx, ry):
                return
            assert cx is not None and cy is not None and rx is not None and ry is not None
            if rx < 0 or ry < 0:
                result.structural_errors += 1
                result.issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=line_no,
                        category="NEGATIVE_DIMENSION",
                        message=f"<ellipse> negative radius ({rx}, {ry})",
                    )
                )
                return
            world_box = _apply_affine_bbox(cur_affine, BBox(cx - rx, cy - ry, cx + rx, cy + ry))
            eff_cx = (world_box.x1 + world_box.x2) // 2
            eff_cy = (world_box.y1 + world_box.y2) // 2
            eff_rx = (world_box.x2 - world_box.x1) // 2
            eff_ry = (world_box.y2 - world_box.y1) // 2
            result.geom_count += 1
            record_oob_if_needed(world_box, "ellipse", line_no)
            ellipses.append(
                EllipsePrim(
                    cx=eff_cx,
                    cy=eff_cy,
                    rx=eff_rx,
                    ry=eff_ry,
                    fill=cur_style.fill.strip().lower(),
                    stroke=cur_style.stroke.strip().lower(),
                    stroke_width=cur_style.stroke_width if has_stroke else 0,
                    data_role=elem.attrib.get("data-role", "").strip().lower(),
                    line_no=line_no,
                )
            )

        elif tag == "line":
            lx1 = read_elem_int(elem, "x1", 0, line_no)
            ly1 = read_elem_int(elem, "y1", 0, line_no)
            lx2 = read_elem_int(elem, "x2", 0, line_no)
            ly2 = read_elem_int(elem, "y2", 0, line_no)
            if None in (lx1, ly1, lx2, ly2):
                return
            assert lx1 is not None and ly1 is not None and lx2 is not None and ly2 is not None
            p1 = _apply_affine_pt(cur_affine, lx1, ly1)
            p2 = _apply_affine_pt(cur_affine, lx2, ly2)
            world_box = BBox(min(p1[0], p2[0]), min(p1[1], p2[1]), max(p1[0], p2[0]), max(p1[1], p2[1]))
            result.geom_count += 1
            record_oob_if_needed(world_box, "line", line_no)
            if has_stroke:
                segments.append(
                    SegmentPrim(
                        px=p1[0],
                        py=p1[1],
                        qx=p2[0],
                        qy=p2[1],
                        half_sw=half_sw,
                        label="line",
                        line_no=line_no,
                    )
                )

        elif tag in ("polyline", "polygon"):
            pts_raw = elem.attrib.get("points", "")
            pts, pt_err = _parse_points_list(pts_raw, filename, line_no, result.issues)
            result.structural_errors += pt_err
            if pts:
                wpts = [_apply_affine_pt(cur_affine, px, py) for px, py in pts]
                xs = [p[0] for p in wpts]
                ys = [p[1] for p in wpts]
                world_box = BBox(min(xs), min(ys), max(xs), max(ys))
                result.geom_count += 1
                record_oob_if_needed(world_box, tag, line_no)
                seg_sw = half_sw if has_stroke else 0
                if has_stroke or tag == "polygon":
                    for i in range(len(wpts) - 1):
                        segments.append(
                            SegmentPrim(
                                px=wpts[i][0],
                                py=wpts[i][1],
                                qx=wpts[i + 1][0],
                                qy=wpts[i + 1][1],
                                half_sw=seg_sw,
                                label=tag,
                                line_no=line_no,
                            )
                        )
                    if tag == "polygon" and len(wpts) >= 3:
                        segments.append(
                            SegmentPrim(
                                px=wpts[-1][0],
                                py=wpts[-1][1],
                                qx=wpts[0][0],
                                qy=wpts[0][1],
                                half_sw=seg_sw,
                                label="polygon",
                                line_no=line_no,
                            )
                        )
                if (
                    tag == "polygon"
                    and cur_style.fill.strip().lower() != "none"
                    and (world_box.x2 - world_box.x1 <= 40 or world_box.y2 - world_box.y1 <= 40)
                ):
                    solid_marker_boxes.append((world_box, "polygon-marker", line_no))

        elif tag == "path":
            d_raw = elem.attrib.get("d", "")
            path_segs, path_box, p_err = _parse_path_segments(
                d_raw, cur_affine, half_sw, filename, line_no, result.issues
            )
            result.structural_errors += p_err
            if path_box is not None:
                result.geom_count += 1
                record_oob_if_needed(path_box, "path", line_no)
                segments.extend(path_segs)
                if (
                    cur_style.fill.strip().lower() != "none"
                    and (path_box.x2 - path_box.x1 <= 30 and path_box.y2 - path_box.y1 <= 30)
                ):
                    solid_marker_boxes.append((path_box, "path-marker", line_no))

        for child in list(elem):
            walk(child, cur_affine, cur_style)

    walk(root, IDENTITY_AFFINE, InheritedStyle())
    result.text_count = len(text_runs)

    # 3. Pairwise Text-to-Text Disjointness Check
    n_texts = len(text_runs)
    for i in range(n_texts):
        ta = text_runs[i]
        for j in range(i + 1, n_texts):
            tb = text_runs[j]
            if boxes_overlap_interior(ta.bbox, tb.bbox):
                result.text_text_overlaps += 1
                result.issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=tb.line_no,
                        category="TEXT_TEXT_OVERLAP",
                        message=(
                            f"<text> {ta.text!r} (line {ta.line_no}, bbox={ta.bbox}) overlaps "
                            f"<text> {tb.text!r} (line {tb.line_no}, bbox={tb.bbox})"
                        ),
                    )
                )

    # 4. Text-to-Geometry Disjointness Check
    for tr in text_runs:
        tbox = tr.bbox

        for seg in segments:
            if segment_intersects_box(seg.px, seg.py, seg.qx, seg.qy, tbox, seg.half_sw):
                result.text_geom_overlaps += 1
                result.issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=tr.line_no,
                        category="TEXT_GEOM_OVERLAP",
                        message=(
                            f"<text> {tr.text!r} (bbox={tbox}) intersects <{seg.label}> segment "
                            f"({seg.px},{seg.py})->({seg.qx},{seg.qy}) at line {seg.line_no}"
                        ),
                    )
                )

        for rp in rects:
            if rp.fill == "none":
                continue
            if not boxes_overlap_interior(tbox, rp.bbox):
                continue
            if rp.data_kind == "bar":
                result.text_geom_overlaps += 1
                result.issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=tr.line_no,
                        category="TEXT_BAR_OVERLAP",
                        message=(
                            f"<text> {tr.text!r} (bbox={tbox}) overlaps bar <rect> "
                            f"(line {rp.line_no}, bbox={rp.bbox})"
                        ),
                    )
                )
            elif not box_strictly_inside(tbox, rp.bbox, pad=1):
                result.text_geom_overlaps += 1
                result.issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=tr.line_no,
                        category="TEXT_RECT_OVERLAP",
                        message=(
                            f"<text> {tr.text!r} (bbox={tbox}) collides with or spills out of "
                            f"filled <rect> (line {rp.line_no}, bbox={rp.bbox})"
                        ),
                    )
                )

        for mbox, mlabel, mline in solid_marker_boxes:
            if boxes_overlap_interior(tbox, mbox) and not box_strictly_inside(tbox, mbox, pad=2):
                result.text_geom_overlaps += 1
                result.issues.append(
                    SvgIssue(
                        file_path=filename,
                        line=tr.line_no,
                        category="TEXT_MARKER_OVERLAP",
                        message=(
                            f"<text> {tr.text!r} (bbox={tbox}) overlaps <{mlabel}> "
                            f"(line {mline}, bbox={mbox})"
                        ),
                    )
                )

        for cp in circles:
            hsw = cp.stroke_width // 2
            r_out = cp.r + hsw
            dx_min = 0 if tbox.x1 <= cp.cx <= tbox.x2 else min(abs(cp.cx - tbox.x1), abs(cp.cx - tbox.x2))
            dy_min = 0 if tbox.y1 <= cp.cy <= tbox.y2 else min(abs(cp.cy - tbox.y1), abs(cp.cy - tbox.y2))
            dist_sq_min = dx_min * dx_min + dy_min * dy_min
            if dist_sq_min > r_out * r_out:
                continue

            inscribed_half = (cp.r * 7) // 10
            inscribed_box = BBox(
                cp.cx - inscribed_half,
                cp.cy - inscribed_half,
                cp.cx + inscribed_half,
                cp.cy + inscribed_half,
            )
            if inscribed_half >= 2 and box_strictly_inside(tbox, inscribed_box, pad=0):
                continue

            if cp.r > 25 and cp.fill == "none":
                dx_max = max(abs(cp.cx - tbox.x1), abs(cp.cx - tbox.x2))
                dy_max = max(abs(cp.cy - tbox.y1), abs(cp.cy - tbox.y2))
                dist_sq_max = dx_max * dx_max + dy_max * dy_max
                r_in = max(0, cp.r - max(1, hsw))
                if dist_sq_max < r_in * r_in:
                    continue

            result.text_geom_overlaps += 1
            result.issues.append(
                SvgIssue(
                    file_path=filename,
                    line=tr.line_no,
                    category="TEXT_CIRCLE_OVERLAP",
                    message=(
                        f"<text> {tr.text!r} (bbox={tbox}) overlaps <circle> "
                        f"(line {cp.line_no}, cx={cp.cx}, cy={cp.cy}, r={cp.r})"
                    ),
                )
            )

        for ep in ellipses:
            if ep.rx == 0 or ep.ry == 0:
                continue
            hsw = ep.stroke_width // 2
            rx_out = ep.rx + hsw
            ry_out = ep.ry + hsw
            dx_min = 0 if tbox.x1 <= ep.cx <= tbox.x2 else min(abs(ep.cx - tbox.x1), abs(ep.cx - tbox.x2))
            dy_min = 0 if tbox.y1 <= ep.cy <= tbox.y2 else min(abs(ep.cy - tbox.y1), abs(ep.cy - tbox.y2))
            lhs_min = (dx_min * ry_out) ** 2 + (dy_min * rx_out) ** 2
            rhs_out = (rx_out * ry_out) ** 2
            if lhs_min > rhs_out:
                continue

            inscribed_box = BBox(
                ep.cx - (ep.rx * 7) // 10,
                ep.cy - (ep.ry * 7) // 10,
                ep.cx + (ep.rx * 7) // 10,
                ep.cy + (ep.ry * 7) // 10,
            )
            if box_strictly_inside(tbox, inscribed_box, pad=0):
                continue

            result.text_geom_overlaps += 1
            result.issues.append(
                SvgIssue(
                    file_path=filename,
                    line=tr.line_no,
                    category="TEXT_ELLIPSE_OVERLAP",
                    message=(
                        f"<text> {tr.text!r} (bbox={tbox}) overlaps <ellipse> "
                        f"(line {ep.line_no}, cx={ep.cx}, cy={ep.cy}, rx={ep.rx}, ry={ep.ry})"
                    ),
                )
            )

    return result


def audit_svg_file(file_path: str) -> SvgAuditResult:
    """Audit a single SVG file on disk with a 20s stage alarm."""
    _start_stage_alarm()
    try:
        with open(file_path, "r", encoding="utf-8") as handle:
            raw = handle.read()
        return audit_svg_string(raw, filename=file_path)
    finally:
        _clear_stage_alarm()


def audit_svg_directory(
    dir_path: str,
    require_count: Optional[int] = None,
) -> Tuple[bool, List[SvgAuditResult], List[str]]:
    """Audit all `.svg` files inside `dir_path`."""
    _start_stage_alarm()
    errors: List[str] = []
    results: List[SvgAuditResult] = []
    try:
        if not os.path.isdir(dir_path):
            errors.append(f"SVG directory does not exist: {dir_path}")
            return False, results, errors

        svg_files = sorted(
            os.path.join(dir_path, f) for f in os.listdir(dir_path) if f.endswith(".svg")
        )
        if require_count is not None and len(svg_files) != require_count:
            errors.append(
                f"Expected {require_count} .svg files in {dir_path}, found {len(svg_files)}"
            )

        for fpath in svg_files:
            with open(fpath, "r", encoding="utf-8") as handle:
                raw = handle.read()
            res = audit_svg_string(raw, filename=fpath)
            results.append(res)
            if not res.ok:
                for iss in res.issues:
                    errors.append(iss.format_line())
    finally:
        _clear_stage_alarm()

    all_ok = len(errors) == 0 and all(r.ok for r in results)
    return all_ok, results, errors


def run_self_test() -> Tuple[bool, List[str]]:
    """Run in-memory geometric self-tests covering clean diagrams, OOB, and overlaps."""
    _start_stage_alarm()
    logs: List[str] = []
    all_ok = True
    try:
        hdr = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 900" width="1400" height="900">'
        ftr = "</svg>"

        clean_diagram = (
            hdr
            + '<defs><marker id="arr"><path d="M 0 0 L 10 5 L 0 10 Z"/></marker></defs>'
            + '<rect x="0" y="0" width="1400" height="900" fill="#f8fafc"/>'
            + '<rect x="0" y="0" width="1400" height="64" fill="#0f172a"/>'
            + '<text x="700" y="40" font-size="20" text-anchor="middle" fill="#ffffff">'
            + "Six-Tier Krohn-Rhodes Sequence Hierarchy"
            + "</text>"
            + '<g transform="translate(80, 120)">'
            + '<rect x="0" y="0" width="240" height="60" fill="#dbeafe" stroke="#1e40af" stroke-width="2"/>'
            + '<text x="120" y="35" font-size="14" text-anchor="middle" fill="#1e3a8a">Tier 1: Rtrv</text>'
            + '<circle cx="400" cy="30" r="24" fill="#dcfce7" stroke="#166534" stroke-width="2"/>'
            + '<text x="400" y="34" font-size="12" text-anchor="middle">U2</text>'
            + '<line x1="240" y1="30" x2="374" y2="30" stroke="#334155" stroke-width="2"/>'
            + '<rect x="500" y="20" width="16" height="16" fill="#2563eb"/>'
            + '<text x="526" y="33" font-size="12" text-anchor="start">Certified Exact</text>'
            + "</g>"
            + '<text x="30" y="450" font-size="14" text-anchor="middle" transform="rotate(-90, 30, 450)">'
            + "Denominator Bits"
            + "</text>"
            + ftr
        )
        res_clean = audit_svg_string(clean_diagram, filename="<self_test:clean_diagram>")
        if not res_clean.ok:
            all_ok = False
            logs.append(f"FAIL [clean_diagram] Unexpected issue: {res_clean.issues[0].format_line()}")
        else:
            logs.append(
                f"PASS [clean_diagram] 0 OOB, 0 overlaps ({res_clean.text_count} texts, {res_clean.geom_count} geoms)"
            )

        oob_text_svg = (
            hdr
            + '<text x="1350" y="100" font-size="14" text-anchor="start">SpillsPastRightEdge</text>'
            + ftr
        )
        res_oob_t = audit_svg_string(oob_text_svg, filename="<self_test:oob_text>")
        if res_oob_t.oob_count == 0:
            all_ok = False
            logs.append("FAIL [oob_text] Failed to detect OOB <text>")
        else:
            logs.append(f"PASS [oob_text] Caught OOB <text> (oob_count={res_oob_t.oob_count})")

        oob_geom_svg = hdr + '<circle cx="10" cy="10" r="20" fill="#ef4444"/>' + ftr
        res_oob_g = audit_svg_string(oob_geom_svg, filename="<self_test:oob_circle>")
        if res_oob_g.oob_count == 0:
            all_ok = False
            logs.append("FAIL [oob_circle] Failed to detect OOB <circle>")
        else:
            logs.append(f"PASS [oob_circle] Caught OOB <circle> (oob_count={res_oob_g.oob_count})")

        tt_overlap_svg = (
            hdr
            + '<text x="200" y="200" font-size="14">First Overlapping Label</text>'
            + '<text x="260" y="204" font-size="14">Second Overlapping Label</text>'
            + ftr
        )
        res_tt = audit_svg_string(tt_overlap_svg, filename="<self_test:text_text_overlap>")
        if res_tt.text_text_overlaps == 0:
            all_ok = False
            logs.append("FAIL [text_text_overlap] Failed to detect text-to-text overlap")
        else:
            logs.append(
                f"PASS [text_text_overlap] Caught text-to-text overlap (count={res_tt.text_text_overlaps})"
            )

        tl_overlap_svg = (
            hdr
            + '<line x1="100" y1="290" x2="400" y2="310" stroke="#0f172a" stroke-width="2"/>'
            + '<text x="220" y="305" font-size="14">CrossedByLine</text>'
            + ftr
        )
        res_tl = audit_svg_string(tl_overlap_svg, filename="<self_test:text_line_overlap>")
        if res_tl.text_geom_overlaps == 0:
            all_ok = False
            logs.append("FAIL [text_line_overlap] Failed to detect text-to-line overlap")
        else:
            logs.append(
                f"PASS [text_line_overlap] Caught text-to-line overlap (count={res_tl.text_geom_overlaps})"
            )

        tborder_overlap_svg = (
            hdr
            + '<rect x="100" y="100" width="80" height="40" fill="#ffffff" stroke="#0f172a" stroke-width="2"/>'
            + '<text x="140" y="125" font-size="14" text-anchor="middle">WayTooWideFor80pxBox</text>'
            + ftr
        )
        res_tb = audit_svg_string(tborder_overlap_svg, filename="<self_test:text_border_overlap>")
        if res_tb.text_geom_overlaps == 0:
            all_ok = False
            logs.append("FAIL [text_border_overlap] Failed to detect text crossing <rect> border")
        else:
            logs.append(
                f"PASS [text_border_overlap] Caught text crossing <rect> border (count={res_tb.text_geom_overlaps})"
            )

        tbar_overlap_svg = (
            hdr
            + '<rect x="300" y="200" width="120" height="40" fill="#3b82f6" data-kind="bar"/>'
            + '<text x="360" y="225" font-size="12" text-anchor="middle">Bar</text>'
            + ftr
        )
        res_bar = audit_svg_string(tbar_overlap_svg, filename="<self_test:text_bar_overlap>")
        if res_bar.text_geom_overlaps == 0:
            all_ok = False
            logs.append("FAIL [text_bar_overlap] Failed to detect text overlapping data-kind='bar'")
        else:
            logs.append(
                f"PASS [text_bar_overlap] Caught text overlapping bar <rect> (count={res_bar.text_geom_overlaps})"
            )

        tpath_overlap_svg = (
            hdr
            + '<path d="M 100 400 Q 200 350 300 400" fill="none" stroke="#dc2626" stroke-width="2"/>'
            + '<text x="200" y="380" font-size="14" text-anchor="middle">HitByCurve</text>'
            + ftr
        )
        res_path = audit_svg_string(tpath_overlap_svg, filename="<self_test:text_path_overlap>")
        if res_path.text_geom_overlaps == 0:
            all_ok = False
            logs.append("FAIL [text_path_overlap] Failed to detect text overlapping Bezier <path>")
        else:
            logs.append(
                f"PASS [text_path_overlap] Caught text overlapping Bezier <path> (count={res_path.text_geom_overlaps})"
            )

        tcircle_overlap_svg = (
            hdr
            + '<circle cx="500" cy="500" r="8" fill="#16a34a"/>'
            + '<text x="504" y="504" font-size="12">DotCollision</text>'
            + ftr
        )
        res_circ = audit_svg_string(tcircle_overlap_svg, filename="<self_test:text_circle_overlap>")
        if res_circ.text_geom_overlaps == 0:
            all_ok = False
            logs.append("FAIL [text_circle_overlap] Failed to detect text overlapping marker <circle>")
        else:
            logs.append(
                f"PASS [text_circle_overlap] Caught text overlapping marker <circle> (count={res_circ.text_geom_overlaps})"
            )

    finally:
        _clear_stage_alarm()

    return all_ok, logs


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Constitutional Zero-Float Integer SVG Geometric & Overlap Auditor (1400x900)"
    )
    parser.add_argument(
        "--dir",
        default=os.path.join(_REPO_ROOT, "plots"),
        help="Directory of .svg files to audit (default: plots/)",
    )
    parser.add_argument(
        "--file",
        default=None,
        help="Audit a single .svg file instead of --dir",
    )
    parser.add_argument(
        "--require-count",
        type=int,
        default=None,
        help="Require an exact count of .svg files in --dir (e.g. 10)",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run in-memory SVG geometric & overlap self-tests",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        ok, logs = run_self_test()
        for line in logs:
            print(line)
        if not ok:
            print("SVG_AUDITOR SELF-TEST: FAILED", file=sys.stderr)
            return 1
        print(f"SVG_AUDITOR SELF-TEST: PASSED ({len(logs)} checks)")
        return 0

    if args.file is not None:
        fpath = os.path.abspath(args.file)
        if not os.path.isfile(fpath):
            print(f"Error: SVG file does not exist: {fpath}", file=sys.stderr)
            return 1
        res = audit_svg_file(fpath)
        if not res.ok:
            for iss in res.issues:
                print(iss.format_line(), file=sys.stderr)
            print(
                f"SVG_AUDITOR FAILED on {fpath}: OOB={res.oob_count}, "
                f"text_text={res.text_text_overlaps}, text_geom={res.text_geom_overlaps}, "
                f"structural={res.structural_errors}",
                file=sys.stderr,
            )
            return 1
        print(
            f"SVG_AUDITOR PASSED: {fpath} (texts={res.text_count}, geoms={res.geom_count}, "
            f"OOB=0, overlaps=0)"
        )
        return 0

    target_dir = os.path.abspath(args.dir)
    ok, results, errors = audit_svg_directory(target_dir, require_count=args.require_count)
    if not ok:
        for err in errors:
            print(err, file=sys.stderr)
        print(f"SVG_AUDITOR FAILED on {target_dir} ({len(errors)} error(s))", file=sys.stderr)
        return 1

    total_texts = sum(r.text_count for r in results)
    total_geoms = sum(r.geom_count for r in results)
    print(
        f"SVG_AUDITOR PASSED: {len(results)} SVG file(s) in {target_dir} "
        f"(total texts={total_texts}, geoms={total_geoms}, OOB=0, text_text=0, text_geom=0)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
