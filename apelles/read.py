"""The eyes: a canvas as a structured read, with no model anywhere.

Regions on a fixed grid (r1c1 is top left), each with its mean color, its value
(0 = black, 100 = white), how much that value varies, and how much edge is in it.
The same pixels always give the same read, so a decision made from it can be
checked by anyone who has the canvas.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Union

import numpy as np
from PIL import Image

VALUE_BANDS = ("dark", "low-mid", "mid", "high-mid", "light")


def load(img: Union[str, Path, Image.Image]) -> np.ndarray:
    im = img if isinstance(img, Image.Image) else Image.open(img)
    return np.asarray(im.convert("RGB"), dtype=np.float64)


def value_of(rgb: np.ndarray) -> np.ndarray:
    """Value 0-100: Rec. 709 luma of the sRGB pixels."""
    return (0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]) / 2.55


def edges_of(v: np.ndarray) -> np.ndarray:
    """Gradient magnitude (central differences), in value units per pixel."""
    gy, gx = np.gradient(v)
    return np.hypot(gx, gy)


def _hex(rgb) -> str:
    return "#" + "".join(f"{int(round(c)):02x}" for c in rgb)


def region_box(name: str, width: int, height: int, grid: int) -> tuple:
    """r<row>c<col>, 1-based, to a pixel box (x0, y0, x1, y1), x1/y1 exclusive."""
    try:
        r, c = name.lower().lstrip("r").split("c")
        r, c = int(r), int(c)
    except ValueError:
        raise ValueError(f"not a region name: {name!r} (use r1c1 .. r{grid}c{grid})")
    if not (1 <= r <= grid and 1 <= c <= grid):
        raise ValueError(f"region {name} is off a {grid}x{grid} grid")
    x0, x1 = (c - 1) * width // grid, c * width // grid
    y0, y1 = (r - 1) * height // grid, r * height // grid
    return x0, y0, x1, y1


def describe(img, grid: int = 4) -> Dict[str, Any]:
    rgb = load(img)
    h, w = rgb.shape[:2]
    v = value_of(rgb)
    e = edges_of(v)
    regions = {}
    for r in range(1, grid + 1):
        for c in range(1, grid + 1):
            name = f"r{r}c{c}"
            x0, y0, x1, y1 = region_box(name, w, h, grid)
            pv = v[y0:y1, x0:x1]
            regions[name] = {
                "box": [x0, y0, x1, y1],
                "color": _hex(rgb[y0:y1, x0:x1].reshape(-1, 3).mean(axis=0)),
                "value": round(float(pv.mean()), 1),
                "spread": round(float(pv.std()), 1),
                "edge": round(float(e[y0:y1, x0:x1].mean()), 2),
            }
    bands = np.clip((v // 20).astype(int), 0, 4)
    counts = np.bincount(bands.ravel(), minlength=5) / bands.size
    return {
        "size": [w, h],
        "grid": grid,
        "value": round(float(v.mean()), 1),
        "value_bands": {b: round(float(p), 3) for b, p in zip(VALUE_BANDS, counts)},
        "darkest": min(regions, key=lambda k: regions[k]["value"]),
        "lightest": max(regions, key=lambda k: regions[k]["value"]),
        "busiest": max(regions, key=lambda k: regions[k]["edge"]),
        "regions": regions,
    }


def render_text(d: Dict[str, Any]) -> str:
    """The read as text, the way a daemon gets it."""
    w, h = d["size"]
    lines = [f"Canvas {w}x{h}, {d['grid']}x{d['grid']} regions (r1c1 top left). Mean value {d['value']}/100.",
             "Value bands: " + ", ".join(f"{k} {int(p * 100)}%" for k, p in d["value_bands"].items()),
             f"Darkest {d['darkest']}, lightest {d['lightest']}, most edge {d['busiest']}."]
    for name, r in d["regions"].items():
        lines.append(f"  {name}: {r['color']} value {r['value']} (spread {r['spread']}), edge {r['edge']}")
    return "\n".join(lines)


# -- Ophanic: the canvas as a spatial text map --------------------------------
# Ophanic's principle (github.com/KohlJary/ophanic): an LLM can't see pixels, but
# it can read fixed-width text whose layout *is* the space. So the canvas becomes
# a value map in box-drawing characters, one glyph per cell (darkest to lightest),
# plus the shapes in it: connected patches of one value band, each with its box
# in pixels, its color and its size. A region average hides a tree; a map doesn't.

GLYPHS = "█▓▒░ "  # value bands dark .. light (VALUE_BANDS order)


def _cells(rgb: np.ndarray, cols: int, rows: int):
    h, w = rgb.shape[:2]
    ys = np.linspace(0, h, rows + 1).astype(int)
    xs = np.linspace(0, w, cols + 1).astype(int)
    out = np.zeros((rows, cols, 3))
    for r in range(rows):
        for c in range(cols):
            out[r, c] = rgb[ys[r]:max(ys[r + 1], ys[r] + 1), xs[c]:max(xs[c + 1], xs[c] + 1)].reshape(-1, 3).mean(axis=0)
    return out, xs, ys


def shapes(img, cols: int = 48, rows: int = 24, min_cells: int = 3):
    """Connected patches of one value band on a cols x rows cell grid (4-connected)."""
    rgb = load(img)
    cells, xs, ys = _cells(rgb, cols, rows)
    band = np.clip((value_of(cells) // 20).astype(int), 0, 4)
    seen = np.zeros_like(band, dtype=bool)
    found = []
    for r in range(rows):
        for c in range(cols):
            if seen[r, c]:
                continue
            b, stack, members = band[r, c], [(r, c)], []
            seen[r, c] = True
            while stack:
                y, x = stack.pop()
                members.append((y, x))
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < rows and 0 <= nx < cols and not seen[ny, nx] and band[ny, nx] == b:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            if len(members) < min_cells:
                continue
            rr = [m[0] for m in members]; cc = [m[1] for m in members]
            col = np.mean([cells[m] for m in members], axis=0)
            found.append({"band": VALUE_BANDS[b], "cells": len(members),
                          "box": [int(xs[min(cc)]), int(ys[min(rr)]), int(xs[max(cc) + 1]), int(ys[max(rr) + 1])],
                          "color": _hex(col), "value": round(float(value_of(col)), 1)})
    found.sort(key=lambda s: -s["cells"])
    for i, s in enumerate(found, 1):
        s["id"] = f"s{i}"
    return found


def value_map(img, cols: int = 48, rows: int = 24) -> str:
    """The canvas as an Ophanic-style box: one glyph per cell, dark (█) to light (space)."""
    rgb = load(img)
    cells, _, _ = _cells(rgb, cols, rows)
    band = np.clip((value_of(cells) // 20).astype(int), 0, 4)
    h, w = rgb.shape[:2]
    title = f" ◆Canvas {w}x{h} "
    top = "┌" + title + "─" * max(0, cols - len(title)) + "┐"
    body = ["│" + "".join(GLYPHS[b] for b in row) + "│" for row in band]
    bottom = "└" + "─" * cols + "┘"
    key = "  " + "  ".join(f"{g!r}={n}" for g, n in zip(GLYPHS, VALUE_BANDS))
    return "\n".join([top, *body, bottom, key])


def render_map(img, cols: int = 48, rows: int = 24, top: int = 12) -> str:
    """What the painter reads: the map, then the biggest shapes in it."""
    lines = [value_map(img, cols, rows), "Shapes (connected patches of one value band, biggest first):"]
    for s in shapes(img, cols, rows)[:top]:
        x0, y0, x1, y1 = s["box"]
        lines.append(f"  {s['id']}: {s['band']} {s['color']} value {s['value']}, box [{x0},{y0},{x1},{y1}], {s['cells']} cells")
    return "\n".join(lines)
