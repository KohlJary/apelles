"""apelles ask: say what you want a better look at, in words. Fixed code goes and measures it.

    apelles ask canvas.png 'look closer at the top of e; edge between b and e; compare c and d'

    look closer at X       X again on a much finer grid (also: zoom X, expand X)
    edge between X and Y   where they touch: how sharp, how much contrast, and where it gets lost
    compare X and Y        exact value, color and size, side by side
    around X               everything touching X, and how far apart in value
    across X               the exact value every step of the way through its middle (or: from 10,20 to 200,20)
    color at 120,80        the exact color of that spot
    find darkest           also lightest, brightest color, smallest, or a color: find red
    call e the crown       names a shape, so you can ask about the crown (it only knows names you give it)

X is a shape's letter from `apelles look`, a name you gave it, a part of it (`top of e`,
`bottom left of the crown`), a spot (`120,80`) or a box (`[40, 40, 90, 120]`).
Ask several things at once with `;` or new lines. One that makes no sense says why, and the rest
still get answered. No model anywhere: every number here is measured off the pixels.
"""
from __future__ import annotations

import colorsys
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from .cortex import HUE_NAMES, Read, Shape, hue_char, perceive, zoom
from .read import _hex, value_of

LOST = 8.0    # value points (0-100) under which an edge is hard to see from across the room
FINE = 40     # cells on the longer side of a close look


class AskError(ValueError):
    pass


def split(text: str) -> List[str]:
    """Commands from what a person or a model wrote: `;`, new lines, bullets, a pasted shell line."""
    m = re.search(r"apelles ask\s+\S+\s+(['\"])(.*?)\1", text, re.S)
    text = m[2] if m else re.sub(r"```\w*", "", text)
    return [c for c in (re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", p).strip().rstrip(".?!") for p in re.split(r"[;\n]", text)) if c]


NUM = r"(-?\d+(?:\.\d+)?)"
PART = re.compile(r"(?:the\s+)?(top|bottom|upper|lower|left|right|middle|center)(?:[\s-]+(left|right))?(?:\s+(?:side|edge|half|part|corner|third))?\s+of\s+(.+)$", re.I)


class Eyes:
    def __init__(self, rd: Read, names: Optional[Dict[str, List[int]]] = None):
        assert rd.rgb is not None, "ask needs the pixels: perceive() keeps them"
        self.rd, self.rgb, self.names = rd, rd.rgb, dict(names or {})
        self.val = value_of(rd.rgb)
        self.by = {s.letter: s for s in rd.shapes}

    # -- what is X? --------------------------------------------------------
    def shape(self, x: str) -> Shape:
        x = _bare(x)
        if x in self.by:
            return self.by[x]
        key = x.lower()
        if key in self.names:
            s = self._at(self.names[key])
            if s is None:
                raise AskError(f"nothing is where {key} was, at {self.names[key]}")
            return s
        if len(x) == 1 and key in self.by:
            return self.by[key]
        named = f"; names: {', '.join(self.names)}" if self.names else ""
        hint = f". If one of them is it, say so first: `call {next(iter(self.by), 'a')} {key}`" if re.fullmatch(r"[a-z][a-z ]+", key) else ""
        raise AskError(f"no shape called {x!r}. Shapes here: {' '.join(self.by)}{named}{hint}")

    def _at(self, box: List[int]) -> Optional[Shape]:
        def iou(b):
            w = min(b[2], box[2]) - max(b[0], box[0]); h = min(b[3], box[3]) - max(b[1], box[1])
            i = max(0, w) * max(0, h)
            return i / ((b[2] - b[0]) * (b[3] - b[1]) + (box[2] - box[0]) * (box[3] - box[1]) - i)
        best = max(self.rd.shapes, key=lambda s: iou(s.box), default=None)
        return best if best and iou(best.box) >= 0.3 else None

    def box(self, x: str) -> List[int]:
        x = x.strip()
        n = [float(v) for v in re.findall(NUM, x)]
        if re.fullmatch(rf"[\[(]?\s*(?:box\s*)?[\[(]?{NUM}(?:\s*,\s*|\s+){NUM}(?:\s*,\s*|\s+){NUM}(?:\s*,\s*|\s+){NUM}[\])]*", x, re.I):
            return self._clip([min(n[0], n[2]), min(n[1], n[3]), max(n[0], n[2]), max(n[1], n[3])])
        if re.fullmatch(rf"[\[(]?{NUM}\s*,\s*{NUM}[\])]?", x):
            r = max(self.rd.cell_px) * 2
            return self._clip([n[0] - r, n[1] - r, n[0] + r, n[1] + r])
        m = PART.match(x)
        if m:
            b = self.box(m[3]); w, h = b[2] - b[0], b[3] - b[1]
            for p in (m[1], m[2] or ""):
                p = p.lower()
                if p in ("top", "upper"): b[3] = b[1] + max(2, h // 2)
                if p in ("bottom", "lower"): b[1] = b[3] - max(2, h // 2)
                if p == "left": b[2] = b[0] + max(2, w // 2)
                if p == "right": b[0] = b[2] - max(2, w // 2)
                if p in ("middle", "center"): b = [b[0] + w // 4, b[1] + h // 4, b[2] - w // 4, b[3] - h // 4]
            return self._clip(b)
        return list(self.shape(x).box)

    def _clip(self, b) -> List[int]:
        w, h = self.rd.size
        x0, x1 = sorted((int(b[0]), int(b[2]))); y0, y1 = sorted((int(b[1]), int(b[3])))
        if x0 >= w or y0 >= h or x1 <= 0 or y1 <= 0:
            raise AskError(f"[{x0}, {y0}, {x1}, {y1}] is off the canvas, which is {w}x{h}")
        x0, y0 = max(0, min(x0, w - 4)), max(0, min(y0, h - 4))
        return [x0, y0, min(w, max(x1, x0 + 4)), min(h, max(y1, y0 + 4))]

    def _px(self, s: Shape) -> np.ndarray:
        """The shape's own pixels, from the cells inside it when it has any, so edges don't blend in."""
        cells = set(s.cells)
        core = [(y, x) for y, x in s.cells if {(y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)} <= cells] or s.cells
        rd = self.rd
        return np.concatenate([self.rgb[rd.ys[y]:max(rd.ys[y + 1], rd.ys[y] + 1), rd.xs[x]:max(rd.xs[x + 1], rd.xs[x] + 1)].reshape(-1, 3)
                               for y, x in core])

    def _line(self, s: Shape) -> str:
        px = self._px(s); v = value_of(px[None])[0]; c = px.mean(axis=0)
        return f"value {v.mean():.0f} ({np.percentile(v, 5):.0f}-{np.percentile(v, 95):.0f}) | {_color(c)} | {s.share * 100:.0f}% of canvas | box {s.box}"

    # -- the answers -------------------------------------------------------
    def closer(self, x: str) -> str:
        b = self.box(x)
        cell = max(2.0, max(b[2] - b[0], b[3] - b[1]) / FINE)
        sub = zoom(self.rgb, b, cell)
        out = [f"box {b}, one cell = {sub.cell_px[0]:.0f}x{sub.cell_px[1]:.0f} px. Letters here belong to this close look only."]
        out += ["@value", *("".join(str(d) for d in r) for r in sub.value), "@scene",
                *("".join(sub.shapes[i].letter if i >= 0 else "·" for i in r) for r in sub.labels)]
        for s in sub.shapes[:10]:
            g = [b[0] + s.box[0], b[1] + s.box[1], b[0] + s.box[2], b[1] + s.box[3]]
            out.append(f"{s.letter}: value {s.value} | {s.color} {HUE_NAMES.get(s.hue.upper(), s.hue)} | on the canvas {g}")
        return "\n".join(out)

    def edge(self, x: str, y: str) -> str:
        a, b = self.shape(x), self.shape(y)
        if a is b:
            raise AskError(f"{x} and {y} are the same shape")
        rd, A, B = self.rd, set(a.cells), set(b.cells)
        mid = lambda r, c: ((rd.xs[c] + rd.xs[c + 1]) / 2, (rd.ys[r] + rd.ys[r + 1]) / 2)
        spots, thin = [], []
        for r, c in a.cells:
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if (r + dr, c + dc) in B:
                    p = (r - dr, c - dc) if (r - dr, c - dc) in A else (r, c)
                    q = (r + 2 * dr, c + 2 * dc) if (r + 2 * dr, c + 2 * dc) in B else (r + dr, c + dc)
                    (x0, y0), (x1, y1) = mid(*p), mid(*q)
                    v = self._walk(x0, y0, x1, y1)
                    gap = v[-1] - v[0]
                    if abs(gap) >= 2:
                        t = (v - v[0]) / gap
                        lo = int(np.argmax(t >= 0.1)); hi = int(np.argmax(t >= 0.9)); wide = max(1, hi - lo)
                    else:
                        wide = 0
                    m = mid(r, c); (spots if p != (r, c) and q != (r + dr, c + dc) else thin).append((gap, wide, int((m[0] + mid(r + dr, c + dc)[0]) / 2), int((m[1] + mid(r + dr, c + dc)[1]) / 2)))
        sides = len(spots) + len(thin)
        spots = spots or thin   # a one-cell side can sit on the edge itself, so measure there only if there's nowhere better
        if not spots:
            s = f"{a.letter} and {b.letter} don't touch."
            both = sorted(set(a.touches) & set(b.touches))
            return s + (f" {', '.join(both)} {'is' if len(both) == 1 else 'are'} between them." if both else "")
        gaps = np.array([abs(s[0]) for s in spots]); lost = [s for s in spots if abs(s[0]) < LOST]
        wides = [s[1] for s in spots if s[1]]
        lighter = b if np.mean([s[0] for s in spots]) > 0 else a
        out = [f"they touch along {sides} cell sides, about {sides * np.mean(rd.cell_px):.0f} px. {lighter.letter} is the lighter side.",
               f"contrast: {gaps.mean():.0f} value points on average, from {gaps.min():.0f} to {gaps.max():.0f} (out of 100)"]
        if wides:
            out.append(f"sharpness: goes from one to the other over about {np.median(wides):.0f} px")
        weak, strong = min(spots, key=lambda s: abs(s[0])), max(spots, key=lambda s: abs(s[0]))
        out.append(f"weakest at {weak[2]},{weak[3]} ({abs(weak[0]):.0f} points), strongest at {strong[2]},{strong[3]} ({abs(strong[0]):.0f} points)")
        if lost:
            xs, ys = [s[2] for s in lost], [s[3] for s in lost]
            out.append(f"lost (under {LOST:.0f} points) along {len(lost) / len(spots) * 100:.0f}% of what was measured, within [{min(xs)}, {min(ys)}, {max(xs)}, {max(ys)}]")
        return "\n".join(out)

    def _walk(self, x0, y0, x1, y1) -> np.ndarray:
        n = max(2, int(round(np.hypot(x1 - x0, y1 - y0))) + 1); h, w = self.val.shape
        xs = np.clip(np.linspace(x0, x1, n).round().astype(int), 0, w - 1); ys = np.clip(np.linspace(y0, y1, n).round().astype(int), 0, h - 1)
        return self.val[ys, xs]

    def compare(self, x: str, y: str) -> str:
        a, b = self.shape(x), self.shape(y)
        va, vb = value_of(self._px(a)[None]).mean(), value_of(self._px(b)[None]).mean()
        d = f"{(a if va > vb else b).letter} is {abs(va - vb):.0f} points lighter" if abs(va - vb) >= 0.5 else "they're the same value"
        big, small = sorted((a, b), key=lambda s: -len(s.cells))
        return "\n".join([f"{a.letter}: {self._line(a)}", f"{b.letter}: {self._line(b)}",
                          f"{d}. {big.letter} is {len(big.cells) / len(small.cells):.1f}x the size of {small.letter}. They {'touch' if b.letter in a.touches else 'do not touch'}."])

    def around(self, x: str) -> str:
        s = self.shape(x); v = value_of(self._px(s)[None]).mean(); out = [f"{s.letter}: {self._line(s)}"]
        for t in s.touches:
            o = self.by[t]; d = value_of(self._px(o)[None]).mean() - v
            out.append(f"{t}: {'%.0f points %s' % (abs(d), 'lighter' if d > 0 else 'darker') if abs(d) >= 0.5 else 'same value'} | {o.color} {HUE_NAMES.get(o.hue.upper(), o.hue)}"
                       + (" | hard to tell apart from a distance" if abs(d) < LOST else ""))
        return "\n".join(out if s.touches else out + ["it touches nothing the grid could name"])

    def across(self, x0, y0, x1, y1) -> str:
        w, h = self.rd.size
        if not (0 <= x0 <= w and 0 <= x1 <= w and 0 <= y0 <= h and 0 <= y1 <= h):
            raise AskError(f"that line leaves the canvas, which is {w}x{h}")
        v = self._walk(x0, y0, x1, y1); at = np.linspace(0, len(v) - 1, min(24, len(v))).round().astype(int)
        jump = int(np.argmax(np.abs(np.diff(v)))) if len(v) > 1 else 0; t = jump / max(1, len(v) - 1)
        return (f"value every {(len(v) - 1) / max(1, len(at) - 1):.0f} px from {x0:.0f},{y0:.0f} to {x1:.0f},{y1:.0f}: " + " ".join(f"{v[i]:.0f}" for i in at)
                + f"\nbiggest jump: {abs(np.diff(v)[jump]):.0f} points at {x0 + (x1 - x0) * t:.0f},{y0 + (y1 - y0) * t:.0f}")

    def spot(self, x: float, y: float) -> str:
        w, h = self.rd.size
        if not (0 <= x < w and 0 <= y < h):
            raise AskError(f"{x:.0f},{y:.0f} is off the canvas, which is {w}x{h}")
        c = self.rgb[int(y), int(x)]
        r = min(self.rd.rows - 1, int(np.searchsorted(self.rd.ys, y, "right") - 1)); k = min(self.rd.cols - 1, int(np.searchsorted(self.rd.xs, x, "right") - 1))
        i = int(self.rd.labels[r, k])
        return f"{_color(c)} | value {self.val[int(y), int(x)]:.0f} | in {self.rd.shapes[i].letter if i >= 0 else 'a spot too broken up to name'}"

    def find(self, what: str) -> str:
        what = re.sub(r"^(?:the|every|all|anything|something|shapes?)\s+|\s+(?:shapes?|things?|parts?|areas?|spots?|one)$", "", what.strip().lower())
        S = self.rd.shapes; mean = lambda s: float(value_of(self._px(s)[None]).mean())
        sat = lambda s: colorsys.rgb_to_hsv(*(self._px(s).mean(axis=0) / 255))[1]
        keys = {"dark": (mean, 1), "light": (mean, -1), "bright": (mean, -1), "small": (lambda s: s.share, 1), "tin": (lambda s: s.share, 1),
                "big": (lambda s: s.share, -1), "larg": (lambda s: s.share, -1), "color": (sat, -1), "vivid": (sat, -1), "satur": (sat, -1), "brightest color": (sat, -1)}
        k = "color" if "color" in what or "satur" in what else next((k for k in keys if what.startswith(k)), None)
        if k:
            f, d = keys[k]; hit = sorted(S, key=lambda s: d * f(s))[:3]
        else:
            hit = [s for s in S if what in HUE_NAMES.get(s.hue.upper(), "").replace("near-", "").split("/") or what in HUE_NAMES.get(s.hue.upper(), "")]
            if not any(what in n for n in HUE_NAMES.values()):
                raise AskError(f"I can find darkest, lightest, smallest, biggest, most colorful, or a color ({', '.join(sorted(set(HUE_NAMES.values())))}). "
                               f"What a shape is of is your call: `call e {what}`")
            if not hit:
                return f"nothing {what} that the grid could name"
        out = [f"{s.letter}: {self._line(s)}" for s in hit[:8]]
        if k == "dark" or k in ("light", "bright"):
            y, x = np.unravel_index(int(self.val.argmin() if k == "dark" else self.val.argmax()), self.val.shape)
            out.append(f"the single {'darkest' if k == 'dark' else 'lightest'} pixel is at {x},{y}, value {self.val[y, x]:.0f}")
        return "\n".join(out)

    def ask(self, cmd: str) -> str:
        c = re.sub(r"\s+", " ", cmd).strip()
        c = re.sub(r"^(?:please|can you|could you|show me|tell me|give me|i want to(?: see)?|let me(?: see)?)\s+", "", c, flags=re.I)
        two = r"(.+?)\s+(?:and|with|to|vs\.?|against|&)\s+(.+)"
        if m := re.fullmatch(r"(?:call|name)\s+(\S+)\s+(?:as\s+)?(.+)", c, re.I):
            s = self.shape(m[1]); n = _bare(m[2]).lower()
            if n in self.by or re.search(r"\d", n):
                raise AskError(f"{n!r} can't be a name: letters and numbers already mean something")
            self.names[n] = list(s.box)
            return f"{s.letter} is now {n}"
        if m := re.fullmatch(rf"(?:the )?(?:edges?|border|boundary|seam|line)\s+(?:between|of|where)?\s*{two}(?: (?:touch|meet))?", c, re.I) \
                or re.fullmatch(rf"where (?:do |does )?{two} (?:touch|meet)", c, re.I):
            return self.edge(m[1], m[2])
        if m := re.fullmatch(rf"(?:compare|difference between|contrast between|contrast)\s+{two}", c, re.I):
            return self.compare(m[1], m[2])
        if m := re.fullmatch(rf"(?:value |values |profile |walk |line |across )*(?:\S+ )?(?:from )?[\[(]?{NUM}\s*,\s*{NUM}[\])]?\s+to\s+[\[(]?{NUM}\s*,\s*{NUM}[\])]?", c, re.I):
            return self.across(*(float(v) for v in m.groups()))
        if m := re.fullmatch(r"(?:values? |profile )?(?:across|through|along) (.+)", c, re.I):
            b = self.box(m[1]); y = (b[1] + b[3]) / 2
            return self.across(b[0], y, b[2] - 1, y)
        if m := re.fullmatch(rf"(?:exact )?(?:colou?r|value|pixel)?\s*(?:at|of)\s+[\[(]?{NUM}\s*,\s*{NUM}[\])]?", c, re.I):
            return self.spot(float(m[1]), float(m[2]))
        if m := re.fullmatch(r"(?:what(?:'s| is) )?(?:around|next to|touching|near|neighbou?rs of) (.+)", c, re.I):
            return self.around(m[1])
        if m := re.fullmatch(r"(?:(?:colou?r|value|size) (?:of|at)|describe|measure) (.+)", c, re.I):
            s = self.shape(m[1]); return f"{s.letter}: {self._line(s)}"
        if m := re.fullmatch(r"find (.+)", c, re.I):
            return self.find(m[1])
        if m := re.fullmatch(r"(?:look|zoom|expand|closer|focus|detail|inspect|examine)(?: closer| close| again)?(?: (?:at|in on|into|in|on|of|to))?\s+(.+)", c, re.I):
            return self.closer(m[1])
        raise AskError("I know: look closer at X, edge between X and Y, compare X and Y, around X, across X, color at x,y, find darkest, call X a-name")


def _bare(x: str) -> str:
    x = re.sub(r"^(?:the|shape|a|an)\s+(?=\S)", "", x.strip().strip("'\"`").strip(), flags=re.I)
    return re.sub(r"^shape\s+", "", x, flags=re.I)


def _color(c) -> str:
    h, s, v = colorsys.rgb_to_hsv(*(float(k) / 255 for k in c)); n = hue_char(c)
    return f"{_hex(np.asarray(c, float))} {HUE_NAMES.get(n.upper(), n)}, hue {h * 360:.0f}, saturation {s * 100:.0f}"


def answer(img, text: str, cols: int = 32, rows: int = 24, previous: Optional[Read] = None,
           names: Optional[str] = None) -> Tuple[str, int]:
    """(everything asked, answered in order; how many made no sense)"""
    p = Path(names) if names else None
    eyes = Eyes(perceive(img, cols, rows, previous=previous, fold=True), json.loads(p.read_text()) if p and p.exists() else {})
    out, bad = [], 0
    for cmd in split(text):
        try:
            got = eyes.ask(cmd)
        except AskError as e:
            got, bad = f"can't: {e}", bad + 1
        out.append(f"> {cmd}\n{got}")
    if p:
        p.write_text(json.dumps(eyes.names, indent=1) + "\n")
    return "\n\n".join(out) or "nothing asked. " + __doc__, bad
