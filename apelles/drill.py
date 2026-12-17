"""Drills with an answer key. The first is the value scale.

The obvious value scale is a trap. A painter who can type a color can type #1a1a1a and score
10 of 10 without ever looking. A human painter can't type a value: they mix, look and mix again.
So in this drill the swatches start as pigment colors, and the only moves are `lighten` and
`darken` on a swatch. Those don't map one-to-one onto value: brightness on a saturated color
moves luma by different amounts for different hues, and it clips near black and white. The
painter has to look (`apelles look`), adjust and look again.

Two modes:
  grays  every swatch starts mid-gray; targets 0..9 left to right. The warm-up.
  hues   ten pigment colors, targets shuffled by seed, so cadmium yellow may have to go to 1
         and ultramarine to 8. This is the skill: value is independent of hue.
  equal  ten pigment colors, every target 5. The inverse, and the one painters call hardest:
         the eye keeps insisting yellow is lighter. Squint-test it with the spread line.

Scoring is Ophanic arithmetic, no model: the mean value (Rec. 709 luma, 0-100) of each
swatch's inner box, against the center of its target band (N*10+5).
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

from .cortex import hue_char, HUE_NAMES
from .read import load, value_of
from .translate import CallError

SIZE = (640, 200)
GROUND = "#808080"
SW = 64          # one swatch column
INSET = 8        # scored inner box is inset this far from the swatch rect

# Pigment-ish starting colors (sRGB approximations of the tubes, close enough to be hard).
PIGMENTS = [
    ("cadmium yellow", "#fdd017"), ("yellow ochre", "#cc9a3a"), ("cadmium red", "#e30022"),
    ("alizarin crimson", "#a2213a"), ("ultramarine", "#2a3faa"), ("phthalo green", "#123f2f"),
    ("sap green", "#507d2a"), ("burnt sienna", "#e97451"), ("dioxazine purple", "#5d2f86"),
    ("cerulean", "#2a7bbf"),
]


def _rect(k: int) -> List[int]:
    return [k * SW + 4, 24, k * SW + SW - 4, SIZE[1] - 24]


def new(mode: str = "grays", seed: int = 1) -> Dict[str, Any]:
    if mode == "grays":
        swatches = [{"name": f"gray {k}", "start": "#777777", "target": k} for k in range(10)]
    elif mode == "hues":
        targets = list(range(10))
        random.Random(seed).shuffle(targets)
        swatches = [{"name": n, "start": c, "target": t} for (n, c), t in zip(PIGMENTS, targets)]
    elif mode == "equal":
        swatches = [{"name": n, "start": c, "target": 5} for n, c in PIGMENTS]
    else:
        raise ValueError("mode is grays, hues or equal")
    for k, s in enumerate(swatches):
        s["rect"] = _rect(k)
    return {"drill": "value-scale", "mode": mode, "seed": seed, "size": list(SIZE), "ground": GROUND,
            "swatches": swatches}


def setup_calls(d: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The starting canvas, as logged calls by the drill (not the painter)."""
    return [{"do": "fill", "rect": s["rect"], "color": s["start"],
             "why": f"drill setup: swatch {k} ({s['name']}) starts here; target value {s['target']}",
             "seen": "drill setup, before the painter's first look"} for k, s in enumerate(d["swatches"])]


def check(d: Dict[str, Any], calls: List[Dict[str, Any]]) -> None:
    """Only lighten/darken, only on a whole swatch. Anything else is refused, with why."""
    rects = {tuple(s["rect"]) for s in d["swatches"]}
    for n, c in enumerate(calls):
        if c.get("do") not in ("lighten", "darken"):
            raise CallError(f"call {n}: the value scale allows only lighten and darken, not {c.get('do')!r}. "
                            "A painter can't type a value; they mix and look.")
        if tuple(c.get("rect") or ()) not in rects:
            raise CallError(f"call {n}: rect {c.get('rect')} isn't a swatch; use one of the swatch rects")


def score(d: Dict[str, Any], painting) -> Dict[str, Any]:
    rgb = load(painting)
    rows = []
    for k, s in enumerate(d["swatches"]):
        x0, y0, x1, y1 = s["rect"]
        inner = rgb[y0 + INSET:y1 - INSET, x0 + INSET:x1 - INSET]
        v = float(value_of(inner).mean())
        mean_rgb = inner.reshape(-1, 3).mean(axis=0)
        start_fam = hue_char(np.array([int(s["start"][i:i + 2], 16) for i in (1, 3, 5)], dtype=float)).upper()
        fam = hue_char(mean_rgb).upper()
        rows.append({"swatch": k, "name": s["name"], "target": s["target"], "value": round(v, 1),
                     "digit": min(9, int(v // 10)), "error": round(abs(v - (s["target"] * 10 + 5)), 1),
                     "hit": min(9, int(v // 10)) == s["target"],
                     "hue_start": start_fam, "hue_now": fam})
    hits = sum(r["hit"] for r in rows)
    vals = [r["value"] for r in rows]
    return {"drill": "value-scale", "mode": d["mode"], "seed": d["seed"], "hits": hits,
            "mean_error": round(sum(r["error"] for r in rows) / len(rows), 1),
            "spread": round(max(vals) - min(vals), 1), "swatches": rows}


def render_score(sc: Dict[str, Any]) -> str:
    out = [f"# Value scale ({sc['mode']}, seed {sc['seed']}): {sc['hits']}/10 in band, "
           f"mean error {sc['mean_error']} value units (a band is 10), spread {sc.get('spread')} "
           "(lightest minus darkest swatch; in equal mode, the squint test: under 10 reads as one value)", "",
           "| # | swatch | target | value | digit | error | hit | hue start -> now |", "|---|---|---|---|---|---|---|---|"]
    for r in sc["swatches"]:
        hs = lambda c: HUE_NAMES.get(c, c)  # noqa: E731
        out.append(f"| {r['swatch']} | {r['name']} | {r['target']} | {r['value']} | {r['digit']} | {r['error']} | "
                   f"{'yes' if r['hit'] else 'no'} | {hs(r['hue_start'])} -> {hs(r['hue_now'])} |")
    return "\n".join(out) + "\n"


def brief(d: Dict[str, Any]) -> str:
    lines = [f"# Value scale, {d['mode']} (seed {d['seed']})", "",
             "Ten swatches. Move each one to its target value: 0 is black, 9 is white, and a value N means "
             "a mean of N*10 to N*10+9 on Ophanic's 0-100 scale.", "",
             "Your only moves are `lighten` and `darken` on a whole swatch, with an `amount` from 1 to 100. "
             "Amounts don't map one-to-one onto value, and they map differently for different hues, so look "
             "(`apelles look`) and adjust. Every call needs `why` and `seen`, like any Apelles call. Scores "
             "go in the log next to your reasons. Crit is about the reasons.", "",
             "| # | swatch | starts as | target | rect |", "|---|---|---|---|---|"]
    for k, s in enumerate(d["swatches"]):
        lines.append(f"| {k} | {s['name']} | {s['start']} | {s['target']} | {s['rect']} |")
    lines += ["", "Example call:", "```json",
              json.dumps({"do": "darken", "rect": d["swatches"][0]["rect"], "amount": 20,
                          "why": "swatch 0 reads value 5, target 0: darken a lot, then look",
                          "seen": "@value shows 5 across swatch 0"}), "```"]
    return "\n".join(lines) + "\n"


def run(d: Dict[str, Any], calls: List[Dict[str, Any]], outdir, painter: str = "unknown") -> Dict[str, Any]:
    """Check the calls, paint setup + calls (logged), score, write score.md/json."""
    from . import session
    check(d, calls)
    out = Path(outdir)
    painting = session.paint(setup_calls(d) + list(calls), out, size=tuple(d["size"]), ground=d["ground"],
                             painter=painter, title=f"value scale ({d['mode']}, seed {d['seed']})")
    sc = score(d, painting)
    (out / "score.json").write_text(json.dumps(sc, indent=1) + "\n")
    (out / "score.md").write_text(render_score(sc))
    return sc
