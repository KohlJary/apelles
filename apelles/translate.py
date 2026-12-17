"""The fixed translator: a painter's call becomes GIMP operations.

No model here, ever. Each kind of call has one function, and each function is
short enough to read. If a model turned "warmer sky" into pixels, the model
would have painted it. With this, every operation traces to a call the painter
made plus a function anyone can read.

A call is a dict:
    {"do": "fill", "region": "r1c2", "color": "#c8d8f0",
     "why": "the sky reads too dark against the hill",
     "seen": "r1c2 value 38, darker than r2c2 at 52"}

"why" and "seen" are required: the reason, and the canvas reading it came from.
A call without them is refused, because an operation with no reason makes the
log decoration.

Primitives (what the GIMP runner executes):
    select_rect(x0, y0, x1, y1)   select_ellipse(x0, y0, x1, y1)   select_none()
    fg(color)   fill()   brush(size, points)   shift_value(amount)   blur(radius)
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Tuple

from .read import region_box

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
Prim = Tuple[Any, ...]


class CallError(ValueError):
    pass


def _need(call, key):
    if call.get(key) in (None, "", []):
        raise CallError(f"{call.get('do')!r} call is missing {key!r}")
    return call[key]


def _color(call) -> str:
    c = _need(call, "color")
    if not isinstance(c, str) or not HEX.match(c):
        raise CallError(f"color must be #rrggbb, got {c!r}")
    return c.lower()


def _box(call, size, grid) -> Tuple[int, int, int, int]:
    w, h = size
    if call.get("region"):
        return region_box(call["region"], w, h, grid)
    rect = _need(call, "rect")
    if not (isinstance(rect, (list, tuple)) and len(rect) == 4):
        raise CallError("rect must be [x0, y0, x1, y1]")
    x0, y0, x1, y1 = (int(round(n)) for n in rect)
    x0, x1 = sorted((max(0, min(w, x0)), max(0, min(w, x1))))
    y0, y1 = sorted((max(0, min(h, y0)), max(0, min(h, y1))))
    if x1 - x0 < 1 or y1 - y0 < 1:
        raise CallError(f"rect {rect} is empty on a {w}x{h} canvas")
    return x0, y0, x1, y1


def fill(call, size, grid) -> List[Prim]:
    """Fill a region or rect with one flat color."""
    return [("select_rect", *_box(call, size, grid)), ("fg", _color(call)), ("fill",), ("select_none",)]


def ellipse(call, size, grid) -> List[Prim]:
    """Fill the ellipse inscribed in a region or rect."""
    return [("select_ellipse", *_box(call, size, grid)), ("fg", _color(call)), ("fill",), ("select_none",)]


def stroke(call, size, grid) -> List[Prim]:
    """A brush stroke through points [[x, y], ...], at a brush size in pixels."""
    pts = _need(call, "points")
    if not (isinstance(pts, list) and len(pts) >= 2 and all(isinstance(p, (list, tuple)) and len(p) == 2 for p in pts)):
        raise CallError("points must be at least two [x, y] pairs")
    width = float(call.get("size", 4))
    if not 0.5 <= width <= 500:
        raise CallError(f"size {width} is outside 0.5..500 px")
    flat = [float(c) for p in pts for c in p]
    return [("fg", _color(call)), ("brush", width, flat)]


def lighten(call, size, grid) -> List[Prim]:
    """Raise the value of a region or rect by amount (1-100)."""
    amt = float(_need(call, "amount"))
    if not 1 <= amt <= 100:
        raise CallError("amount must be 1..100")
    return [("select_rect", *_box(call, size, grid)), ("shift_value", amt), ("select_none",)]


def darken(call, size, grid) -> List[Prim]:
    """Lower the value of a region or rect by amount (1-100)."""
    prims = lighten(call, size, grid)
    return [(p[0], -p[1]) if p[0] == "shift_value" else p for p in prims]


def soften(call, size, grid) -> List[Prim]:
    """Blur a region or rect (radius in pixels): lose a hard edge."""
    radius = float(_need(call, "radius"))
    if not 0.5 <= radius <= 200:
        raise CallError("radius must be 0.5..200")
    return [("select_rect", *_box(call, size, grid)), ("blur", radius), ("select_none",)]


VOCABULARY: Dict[str, Callable] = {
    "fill": fill, "ellipse": ellipse, "stroke": stroke,
    "lighten": lighten, "darken": darken, "soften": soften,
}


def translate(call: Dict[str, Any], size, grid: int = 4) -> Tuple[str, List[Prim]]:
    """One call -> (the translator function's name, its primitives)."""
    if not isinstance(call, dict):
        raise CallError("a call is a dict")
    do = call.get("do")
    fn = VOCABULARY.get(do)
    if fn is None:
        raise CallError(f"unknown call {do!r}; the vocabulary is {sorted(VOCABULARY)}")
    _need(call, "why")
    _need(call, "seen")
    return f"translate.{fn.__name__}", fn(call, size, grid)
