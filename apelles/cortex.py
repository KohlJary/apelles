"""Ophanic perception for a canvas, all of it, with no model anywhere.

The Ophanic papers (github.com/KohlJary/ophanic/tree/main/doc) lay out the
architecture, and this module follows it layer by layer:

  Sensor layer   Channels on one shared grid, as text: @value (luminance 0-9),
                 @hue (a small color vocabulary), @edge (0-9). Spatial
                 information is enacted, not described: a cell's position in
                 the text is its position on the canvas.
  Visual cortex  Compresses the grids into a scene: @scene is a segmentation
                 map in letters (each letter is one shape, so the layout *is*
                 the picture), then a legend, then @alerts. The papers propose a
                 small trained model here. Apelles uses fixed arithmetic so that
                 no model sees the canvas; what a shape depicts is the
                 painter's call.
  Temporal       @changes: what the last calls did, shape by shape. Shapes
                 keep their letters across frames when they overlap (stable
                 slugs, as in the social-memory spec).
  Drill-down     expand(img, letter) shows one shape at higher resolution, so
                 detail costs nothing until the painter attends to it.
  Honesty        Every read states its resolution and what it can't see
                 (anything smaller than a cell).

The painter can cite any of it in a call's "seen": "@scene: c and d touch at
value 2 vs 3", "@changes: c 4->2".
"""
from __future__ import annotations

import colorsys
import string
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from .read import _cells, _hex, load, value_of

LETTERS = string.ascii_lowercase
HUES = [(15, "R"), (45, "O"), (70, "Y"), (160, "G"), (200, "C"), (260, "B"), (330, "P"), (360, "R")]
HUE_NAMES = {"R": "red", "O": "orange", "Y": "yellow", "G": "green", "C": "cyan", "B": "blue",
             "P": "purple/magenta", "K": "near-black", "W": "near-white", ".": "gray"}


def hue_char(rgb) -> str:
    r, g, b = (float(c) / 255 for c in rgb)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if l < 0.12:
        return "K"
    if l > 0.92:
        return "W"
    sat = s if l <= 0.5 else s * (1 - (l - 0.5) * 2) * 2 if l < 1 else 0  # chroma-ish
    if sat < 0.08:
        return "."
    deg = h * 360
    ch = next(c for lim, c in HUES if deg < lim)
    return ch if sat >= 0.3 else ch.lower()


@dataclass
class Shape:
    letter: str
    cells: List[Tuple[int, int]]
    value: int
    hue: str
    color: str
    box: List[int]
    share: float
    touches: List[str] = field(default_factory=list)


@dataclass
class Read:
    size: Tuple[int, int]
    cols: int
    rows: int
    cell_px: Tuple[float, float]
    value: np.ndarray       # rows x cols, 0-9
    hue: List[List[str]]
    edge: np.ndarray        # rows x cols, 0-9
    labels: np.ndarray      # rows x cols, index into shapes or -1
    shapes: List[Shape]
    xs: np.ndarray
    ys: np.ndarray
    rgb: Optional[np.ndarray] = None   # kept so render can zoom (fovea)
    folded: int = 0                    # boundary slivers folded into a neighbor


def _segment(value: np.ndarray, hue: List[List[str]]):
    """Connected cells with the same value digit and the same hue family (4-connected)."""
    rows, cols = value.shape
    lab = -np.ones((rows, cols), dtype=int)
    comps = []
    for r in range(rows):
        for c in range(cols):
            if lab[r, c] >= 0:
                continue
            key = (value[r, c], hue[r][c].upper())
            idx = len(comps)
            stack, members = [(r, c)], []
            lab[r, c] = idx
            while stack:
                y, x = stack.pop()
                members.append((y, x))
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < rows and 0 <= nx < cols and lab[ny, nx] < 0 \
                            and (value[ny, nx], hue[ny][nx].upper()) == key:
                        lab[ny, nx] = idx
                        stack.append((ny, nx))
            comps.append(members)
    return lab, comps


def _fold_slivers(lab, comps, value, edge):
    """Fold boundary slivers into the neighbor closest in value.

    A sliver is a component that is all boundary (every cell has edge >= 3, no
    cell surrounded by its own component) and whose value lies between its
    neighbors' values: a blend of the two sides of an edge, not a thing. A small
    shape darker or lighter than everything around it is real and is kept.
    Returns the number of components folded."""
    rows, cols = value.shape
    folded = 0
    for i, mem in enumerate(comps):
        if not mem or len(mem) > max(4, rows * cols // 50):
            continue
        cells = set(mem)
        if any(edge[y, x] < 3 for y, x in mem):
            continue
        if any(all((ny, nx) in cells for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))) for y, x in mem):
            continue
        nb = {}
        for y, x in mem:
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < rows and 0 <= nx < cols and lab[ny, nx] != i:
                    j = int(lab[ny, nx])
                    nb[j] = nb.get(j, 0) + 1
        if len(nb) < 2:
            continue
        v = int(value[mem[0]])
        vals = [int(value[comps[j][0]]) for j in nb if comps[j]]
        if not vals or not (min(vals) <= v <= max(vals)):
            continue
        j = min((j for j in nb if comps[j] and len(comps[j]) > len(mem)),
                key=lambda j: (abs(int(value[comps[j][0]]) - v), -len(comps[j])), default=None)
        if j is None:
            continue
        for y, x in mem:
            lab[y, x] = j
        comps[j].extend(mem)
        comps[i] = []
        folded += 1
    return folded


def perceive(img, cols: int = 32, rows: int = 24, min_cells: int = 2,
             previous: Optional["Read"] = None, fold: bool = False) -> Read:
    """fold=True folds boundary slivers (see _fold_slivers). It's off by default so
    reads made before it existed (bet 4's pre-registered features) don't move;
    `apelles look` turns it on."""
    rgb = load(img)
    h, w = rgb.shape[:2]
    cells, xs, ys = _cells(rgb, cols, rows)
    v = value_of(cells)
    value = np.clip((v / 10).astype(int), 0, 9)
    full_e = np.hypot(*np.gradient(value_of(rgb)))
    edge = np.zeros((rows, cols), dtype=int)
    for r in range(rows):
        for c in range(cols):
            m = full_e[ys[r]:max(ys[r + 1], ys[r] + 1), xs[c]:max(xs[c + 1], xs[c] + 1)].max()
            edge[r, c] = min(9, int(m / 4))
    hue = [[hue_char(cells[r, c]) for c in range(cols)] for r in range(rows)]
    lab, comps = _segment(value, hue)
    core = [list(m) for m in comps]
    folded = _fold_slivers(lab, comps, value, edge) if fold else 0
    keep = sorted((i for i, m in enumerate(comps) if len(m) >= min_cells), key=lambda i: -len(comps[i]))
    letters = _assign_letters([comps[i] for i in keep], previous)
    labels = -np.ones_like(lab)
    shapes: List[Shape] = []
    for n, i in enumerate(keep):
        mem = comps[i]
        for y, x in mem:
            labels[y, x] = n
        rr = [m[0] for m in mem]; cc = [m[1] for m in mem]
        col = np.mean([cells[m] for m in core[i]], axis=0)
        shapes.append(Shape(letter=letters[n], cells=mem, value=int(value[core[i][0]]), hue=hue[mem[0][0]][mem[0][1]],
                            color=_hex(col), box=[int(xs[min(cc)]), int(ys[min(rr)]), int(xs[max(cc) + 1]), int(ys[max(rr) + 1])],
                            share=len(mem) / (rows * cols)))
    for n, s in enumerate(shapes):
        nb = set()
        for y, x in s.cells:
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < rows and 0 <= nx < cols and labels[ny, nx] not in (-1, n):
                    nb.add(shapes[labels[ny, nx]].letter)
        s.touches = sorted(nb)
    return Read((w, h), cols, rows, (w / cols, h / rows), value, hue, edge, labels, shapes, xs, ys, rgb, folded)


def fovea_targets(rd: Read, max_n: int = 3, min_edge: int = 5) -> List[List[int]]:
    """Where to zoom: the eyes' saccade. Detail the overview can't resolve still
    shows in @edge (a 2 px line reads 9), so look where an edge sits on cells the
    overview couldn't name, or on a shape under 2% of the canvas. Boxes in px,
    padded one cell, most edge first."""
    small = {n for n, s in enumerate(rd.shapes) if s.share < 0.02}
    trig = np.zeros(rd.value.shape, bool)
    for r in range(rd.rows):
        for c in range(rd.cols):
            lab = int(rd.labels[r, c])
            # A cell the grid couldn't name is detail by definition, edge or not (a
            # small dark square's center cell is flat; its edges may have been folded).
            if lab < 0 or (lab in small and rd.edge[r, c] >= min_edge):
                trig[r, c] = True
    seen = np.zeros_like(trig)
    groups = []
    for r in range(rd.rows):
        for c in range(rd.cols):
            if not trig[r, c] or seen[r, c]:
                continue
            stack, mem = [(r, c)], []
            seen[r, c] = True
            while stack:
                y, x = stack.pop()
                mem.append((y, x))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < rd.rows and 0 <= nx < rd.cols and trig[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            stack.append((ny, nx))
            groups.append(mem)
    groups.sort(key=lambda m: -(sum(int(rd.edge[y, x]) for y, x in m) + 9 * len(m)))
    boxes = []
    for mem in groups[:max_n]:
        r0 = max(0, min(y for y, _ in mem) - 1); r1 = min(rd.rows, max(y for y, _ in mem) + 2)
        c0 = max(0, min(x for _, x in mem) - 1); c1 = min(rd.cols, max(x for _, x in mem) + 2)
        boxes.append([int(rd.xs[c0]), int(rd.ys[r0]), int(rd.xs[c1]), int(rd.ys[r1])])
    return boxes


def zoom(rgb: np.ndarray, box: List[int], cell_px: float) -> Read:
    """One box, perceived again with cells of cell_px (at least 2 px)."""
    from PIL import Image
    x0, y0, x1, y1 = box
    crop = Image.fromarray(rgb[y0:y1, x0:x1].astype(np.uint8))
    cell = max(2.0, cell_px)
    cols = int(min(48, max(4, round((x1 - x0) / cell))))
    rows = int(min(48, max(2, round((y1 - y0) / cell))))
    return perceive(crop, cols=cols, rows=rows, min_cells=1, fold=True)


def _assign_letters(comps, previous: Optional[Read]) -> List[str]:
    """Stable slugs: a shape keeps its letter if it overlaps the same shape last frame."""
    out: List[Optional[str]] = [None] * len(comps)
    used = set()
    if previous is not None:
        prev = {s.letter: set(s.cells) for s in previous.shapes}
        for n, mem in enumerate(comps):
            cur = set(mem)
            best, score = None, 0.0
            for letter, pc in prev.items():
                if letter in used:
                    continue
                iou = len(cur & pc) / len(cur | pc)
                if iou > score:
                    best, score = letter, iou
            if best and score >= 0.3:
                out[n] = best
                used.add(best)
    free = (l for l in LETTERS + LETTERS.upper() if l not in used)
    return [o or next(free, "?") for o in out]


# -- rendering -----------------------------------------------------------------

def _grid(rows) -> str:
    return "\n".join("".join(row) for row in rows)


def render(rd: Read, channels=("value", "hue", "edge", "scene"), previous: Optional[Read] = None,
           title: str = "", fovea: bool = True) -> str:
    w, h = rd.size
    cw, ch = rd.cell_px
    out = [f"# Canvas {w}x{h}{' | ' + title if title else ''}",
           f"# grid {rd.cols}x{rd.rows}, one cell = {cw:.0f}x{ch:.0f} px. Anything smaller than a cell can't be seen here; "
           f"@fovea zooms where @edge sees detail the grid can't name; expand drills into any shape."]
    if "value" in channels:
        out += ["", "@value [0 black .. 9 white]", _grid([[str(d) for d in row] for row in rd.value])]
    if "hue" in channels:
        out += ["", "@hue [R O Y G C B P hue, lowercase muted; K near-black, W near-white, . gray]", _grid(rd.hue)]
    if "edge" in channels:
        out += ["", "@edge [0 flat .. 9 hard edge]", _grid([[str(d) for d in row] for row in rd.edge])]
    if "scene" in channels:
        body = [[rd.shapes[i].letter if i >= 0 else "·" for i in row] for row in rd.labels]
        out += ["", "@scene [each letter is one shape: same value and hue, connected; · too small to name]",
                "┌" + "─" * rd.cols + "┐", *("│" + "".join(r) + "│" for r in body), "└" + "─" * rd.cols + "┘",
                "", "## Shapes (geometry only: what they depict is the painter's call)"]
        for s in rd.shapes[:26]:
            out.append(f"{s.letter}: value {s.value} | {s.color} {HUE_NAMES.get(s.hue.upper(), s.hue)}"
                       f"{' (muted)' if s.hue.islower() else ''} | box {s.box} | {s.share * 100:.0f}% of canvas"
                       f" | touches {' '.join(s.touches) or 'nothing'}")
        out += ["", "@alerts"] + (alerts(rd) or ["- none"])
        if rd.folded:
            out.append(f"# {rd.folded} boundary sliver(s) folded into a neighbor: blends of two sides of an edge, not shapes")
        if fovea and rd.rgb is not None:
            for k, box in enumerate(fovea_targets(rd), 1):
                sub = zoom(rd.rgb, box, min(rd.cell_px) / 4)
                body = [[sub.shapes[i].letter if i >= 0 else "·" for i in row] for row in sub.labels]
                out += ["", f"@fovea {k} [box {box}, zoomed to {sub.cols}x{sub.rows}, one cell = "
                            f"{sub.cell_px[0]:.0f}x{sub.cell_px[1]:.0f} px; letters are local to this zoom]",
                        "@value", _grid([[str(d) for d in row] for row in sub.value]),
                        "@scene", *("".join(r) for r in body)]
                for s in sub.shapes[:8]:
                    gx0, gy0 = box[0] + s.box[0], box[1] + s.box[1]
                    out.append(f"{s.letter}: value {s.value} | {s.color} {HUE_NAMES.get(s.hue.upper(), s.hue)}"
                               f" | canvas box [{gx0}, {gy0}, {box[0] + s.box[2]}, {box[1] + s.box[3]}]"
                               f" | {s.share * 100:.0f}% of this zoom")
    if previous is not None:
        out += ["", "@changes [since the last look]"] + (changes(previous, rd) or ["- nothing visible changed"])
    return "\n".join(out)


def alerts(rd: Read) -> List[str]:
    """Fixed checks a painting teacher would make. Each one says how it was measured."""
    a = []
    lo, hi = int(rd.value.min()), int(rd.value.max())
    if lo >= 2:
        a.append(f"- no darks: the lowest value anywhere is {lo} (nothing at 0-1)")
    if hi <= 7:
        a.append(f"- no lights: the highest value anywhere is {hi} (nothing at 8-9)")
    if hi - lo <= 4:
        a.append(f"- narrow value range: {lo}-{hi}")
    by = {s.letter: s for s in rd.shapes}
    seen = set()
    for s in rd.shapes:
        for t in s.touches:
            o = by[t]
            pair = tuple(sorted((s.letter, t)))
            if pair in seen:
                continue
            seen.add(pair)
            if abs(s.value - o.value) <= 1 and s.share > 0.01 and o.share > 0.01:
                a.append(f"- {pair[0]} and {pair[1]} touch at value {by[pair[0]].value} vs {by[pair[1]].value}: "
                         "from a distance they read as one shape")
    tiny = int((rd.labels < 0).sum())
    if tiny > rd.rows * rd.cols * 0.15:
        a.append(f"- {tiny} cells are too broken up to name: busy or noisy areas")
    return a


def changes(prev: Read, cur: Read) -> List[str]:
    c = []
    if prev.value.shape == cur.value.shape:
        d = cur.value.astype(int) - prev.value.astype(int)
        n = int((d != 0).sum())
        if n:
            c.append(f"- {n} of {d.size} cells changed value (darker {int((d < 0).sum())}, lighter {int((d > 0).sum())})")
    p = {s.letter: s for s in prev.shapes}
    q = {s.letter: s for s in cur.shapes}
    for l, s in q.items():
        if l not in p:
            c.append(f"- {l}: new shape, value {s.value}, box {s.box}")
        else:
            o = p[l]
            bits = []
            if o.value != s.value:
                bits.append(f"value {o.value}->{s.value}")
            if abs(o.share - s.share) >= 0.01:
                bits.append(f"size {o.share * 100:.0f}%->{s.share * 100:.0f}%")
            if o.hue != s.hue:
                bits.append(f"hue {o.hue}->{s.hue}")
            if bits:
                c.append(f"- {l}: " + ", ".join(bits))
    for l in p:
        if l not in q:
            c.append(f"- {l}: gone (merged or painted over)")
    return c


def expand(img, letter: str, rd: Read, cols: int = 32) -> str:
    """Drill-down: one shape's box, perceived again at a finer grid."""
    s = next((x for x in rd.shapes if x.letter == letter), None)
    if s is None:
        return f"no shape {letter!r}"
    from PIL import Image
    im = Image.open(img) if not hasattr(img, "crop") else img
    x0, y0, x1, y1 = s.box
    crop = im.convert("RGB").crop((x0, y0, x1, y1))
    rows = max(2, round(cols * (y1 - y0) / max(1, x1 - x0) / 2))
    sub = perceive(crop, cols=cols, rows=rows, min_cells=1, fold=True)
    return (f"# expand {letter}: box {s.box}, seen at {cols}x{rows} (cells of "
            f"{(x1 - x0) / cols:.0f}x{(y1 - y0) / rows:.0f} px)\n"
            + render(sub, channels=("value", "hue", "scene")).split("\n", 2)[2])
