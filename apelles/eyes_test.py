"""The eyes test: Ophanic's read on canvases whose contents are known, error per feature.

Plans 0e4200b4 ("Test the eyes before anyone trusts them"). Every canvas here is drawn
with PIL from a list of known shapes (box, color, hue family), so the truth is exact and
no GIMP is needed. The read is apelles.cortex.perceive, the same one the painter gets.

What's measured, each at the default grid (32x24) and a finer one (64x48):

  value      cells fully inside a shape: |read digit - the shape's own digit|.
             Boundary cells mix two colors, so their digit can be neither shape's;
             the share of those "phantom" digits is reported separately.
  hue        each shape's read hue family against the family it was drawn in,
             at three saturations (strong, muted, faint).
  shapes     true shapes found (a read shape covering >= half of its interior
             cells), extra shapes, and the smallest size found every time.
  position   for found shapes, the error of the read box against the true box, px.
  edges      boundary cells vs the @edge channel (>= 3): recall, and false edges
             in flat areas.
  changes    darken one shape by a known amount: does @changes name that shape?
  thin lines a 2 px line: does any channel see it?

Deterministic (a fixed seed). Nothing here is a model; nothing here tunes the eyes.

    python -m apelles.eyes_test -o examples/eyes-test     # writes REPORT.md + report.json
"""
from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw

from .cortex import perceive, changes, hue_char
from .read import value_of

W, H = 512, 384
GRIDS = ((32, 24), (64, 48))
GROUND = (236, 232, 224)
# Hue families as cortex names them, each at strong / muted / faint saturation.
PALETTE = {
    "R": [(200, 40, 40), (170, 90, 85), (150, 125, 122)],
    "O": [(220, 120, 30), (180, 130, 90), (150, 135, 120)],
    "Y": [(225, 205, 40), (185, 175, 100), (160, 156, 130)],
    "G": [(50, 160, 70), (100, 140, 105), (125, 138, 127)],
    "B": [(50, 70, 200), (100, 110, 160), (125, 128, 145)],
}
SATS = ("strong", "muted", "faint")


@dataclass
class Shape:
    box: Tuple[int, int, int, int]
    color: Tuple[int, int, int]
    family: str
    sat: str


def draw(shapes: List[Shape], ground=GROUND, extra=None) -> Image.Image:
    im = Image.new("RGB", (W, H), ground)
    d = ImageDraw.Draw(im)
    for s in shapes:
        d.rectangle([s.box[0], s.box[1], s.box[2] - 1, s.box[3] - 1], fill=s.color)
    if extra:
        extra(d)
    return im


def digit(rgb) -> int:
    return int(np.clip(value_of(np.asarray(rgb, dtype=float)) / 10, 0, 9))


def scatter(rng: random.Random, n: int, min_side: int = 40, max_side: int = 140) -> List[Shape]:
    """n non-overlapping rectangles with a 12 px gap, in random families and saturations."""
    out: List[Shape] = []
    tries = 0
    while len(out) < n and tries < 2000:
        tries += 1
        w, h = rng.randint(min_side, max_side), rng.randint(min_side, max_side)
        x, y = rng.randint(0, W - w), rng.randint(0, H - h)
        box = (x, y, x + w, y + h)
        if any(not (box[2] + 12 <= o.box[0] or o.box[2] + 12 <= box[0] or
                    box[3] + 12 <= o.box[1] or o.box[3] + 12 <= box[1]) for o in out):
            continue
        fam = rng.choice(sorted(PALETTE))
        k = rng.randrange(3)
        out.append(Shape(box, PALETTE[fam][k], fam, SATS[k]))
    return out


def _cell_masks(rd, box):
    """Cells fully inside box, and cells touching its edge (partly inside)."""
    xs, ys = rd.xs, rd.ys
    inside, edge = [], []
    for r in range(rd.rows):
        for c in range(rd.cols):
            x0, x1, y0, y1 = xs[c], xs[c + 1], ys[r], ys[r + 1]
            ox = min(x1, box[2]) - max(x0, box[0])
            oy = min(y1, box[3]) - max(y0, box[1])
            if ox <= 0 or oy <= 0:
                continue
            if x0 >= box[0] and x1 <= box[2] and y0 >= box[1] and y1 <= box[3]:
                inside.append((r, c))
            else:
                edge.append((r, c))
    return inside, edge


def measure(canvases: List[List[Shape]], cols: int, rows: int) -> Dict:
    v_err, phantom, n_edge_cells = [], 0, 0
    hue_hits = {s: [0, 0] for s in SATS}
    found, total, extra = 0, 0, 0
    box_err: List[float] = []
    e_hit, e_n, e_false, e_flat = 0, 0, 0, 0
    for shapes in canvases:
        im = draw(shapes)
        rd = perceive(im, cols=cols, rows=rows)
        gdig = digit(GROUND)
        boundary = set()
        matched_labels = set()
        for s in shapes:
            total += 1
            inside, edge = _cell_masks(rd, s.box)
            sd = digit(s.color)
            v_err += [abs(int(rd.value[rc]) - sd) for rc in inside]
            for rc in edge:
                n_edge_cells += 1
                if int(rd.value[rc]) not in (sd, gdig):
                    phantom += 1
                boundary.add(rc)
            if not inside:
                continue
            labs = [int(rd.labels[rc]) for rc in inside if rd.labels[rc] >= 0]
            if not labs:
                continue
            best = max(set(labs), key=labs.count)
            if labs.count(best) * 2 >= len(inside):
                found += 1
                matched_labels.add(best)
                sh = rd.shapes[best]
                box_err.append(float(np.mean(np.abs(np.array(sh.box) - np.array(s.box)))))
                read_fam = sh.hue.upper()
                hue_hits[s.sat][1] += 1
                hue_hits[s.sat][0] += int(read_fam == s.family)
        ground_label = int(rd.labels[0, 0]) if not any(
            s.box[0] <= rd.xs[0] < s.box[2] and s.box[1] <= rd.ys[0] < s.box[3] for s in shapes) else -2
        extra += sum(1 for i in range(len(rd.shapes)) if i not in matched_labels and i != ground_label)
        for r in range(rd.rows):
            for c in range(rd.cols):
                if (r, c) in boundary:
                    e_n += 1
                    e_hit += int(rd.edge[r, c] >= 3)
                else:
                    e_flat += 1
                    e_false += int(rd.edge[r, c] >= 3)
    return {
        "grid": f"{cols}x{rows}", "cell_px": [round(W / cols, 1), round(H / rows, 1)],
        "value_interior_mae": round(float(np.mean(v_err)), 3) if v_err else None,
        "value_interior_exact": round(float(np.mean([e == 0 for e in v_err])), 3) if v_err else None,
        "value_boundary_phantom_share": round(phantom / n_edge_cells, 3) if n_edge_cells else None,
        "hue_accuracy": {k: (round(h / n, 3) if n else None) for k, (h, n) in hue_hits.items()},
        "shapes_found": f"{found}/{total}", "shapes_found_share": round(found / total, 3),
        "extra_shapes_per_canvas": round(extra / len(canvases), 2),
        "box_error_px_mean": round(float(np.mean(box_err)), 1) if box_err else None,
        "edge_recall": round(e_hit / e_n, 3) if e_n else None,
        "false_edge_share": round(e_false / e_flat, 4) if e_flat else None,
    }


def smallest_found(cols: int, rows: int, sizes=(4, 6, 8, 12, 16, 24, 32, 48, 64), trials: int = 12, seed: int = 7) -> Dict:
    """For square shapes of each side (px), the share found; and the smallest found every time."""
    rng = random.Random(seed)
    out = {}
    for side in sizes:
        hits = 0
        for _ in range(trials):
            x, y = rng.randint(0, W - side), rng.randint(0, H - side)
            rd = perceive(draw([Shape((x, y, x + side, y + side), (40, 40, 40), "K", "strong")]), cols=cols, rows=rows)
            # Found: some read shape's box overlaps the square and isn't the whole ground.
            hits += int(any(s.share < 0.5 and s.box[0] < x + side and s.box[2] > x and
                            s.box[1] < y + side and s.box[3] > y for s in rd.shapes))
        out[side] = round(hits / trials, 3)
    always = next((s for s in sizes if all(out[t] == 1.0 for t in sizes if t >= s)), None)
    return {"found_share_by_side_px": out, "smallest_always_found_px": always}


def change_detection(cols: int, rows: int, deltas=(3, 5, 10, 20), trials: int = 10, seed: int = 11) -> Dict:
    """Darken one shape by delta (0-100 value units): does @changes name that shape?"""
    rng = random.Random(seed)
    out = {}
    for dv in deltas:
        hits = 0
        for _ in range(trials):
            shapes = scatter(rng, 4, min_side=60)
            before = perceive(draw(shapes), cols=cols, rows=rows)
            k = rng.randrange(len(shapes))
            s = shapes[k]
            scale = max(0.0, 1 - dv * 2.55 / max(1.0, float(value_of(np.asarray(s.color, dtype=float))) * 2.55))
            darker = tuple(int(c * scale) for c in s.color)
            shapes2 = shapes[:k] + [Shape(s.box, darker, s.family, s.sat)] + shapes[k + 1:]
            after = perceive(draw(shapes2), cols=cols, rows=rows, previous=before)
            inside, _ = _cell_masks(before, s.box)
            labs = [int(before.labels[rc]) for rc in inside if before.labels[rc] >= 0]
            if not labs:
                continue
            letter = before.shapes[max(set(labs), key=labs.count)].letter
            hits += int(any(line.startswith(f"- {letter}:") for line in changes(before, after)))
        out[dv] = round(hits / trials, 3)
    return {"named_share_by_darkening": out}


def thin_line(cols: int, rows: int) -> Dict:
    def line(d):
        d.line([(40, 190), (470, 190)], fill=(20, 20, 20), width=2)
    rd = perceive(draw([], extra=line), cols=cols, rows=rows)
    row = int(np.searchsorted(rd.ys, 190, side="right") - 1)
    return {"line_2px_edge_max": int(rd.edge[row].max()),
            "line_2px_value_min": int(rd.value[row].min()),
            "line_2px_own_shape": any(s.box[3] - s.box[1] <= H / rows * 1.5 and s.box[2] - s.box[0] > W / 2
                                      for s in rd.shapes)}


def run(n_canvases: int = 24, seed: int = 3) -> Dict:
    rng = random.Random(seed)
    canvases = [scatter(rng, rng.randint(3, 6)) for _ in range(n_canvases)]
    report = {"canvases": n_canvases, "size": [W, H], "seed": seed, "grids": []}
    for cols, rows in GRIDS:
        g = measure(canvases, cols, rows)
        g.update(smallest_found(cols, rows))
        g.update(change_detection(cols, rows))
        g.update(thin_line(cols, rows))
        report["grids"].append(g)
    return report


def render(report: Dict) -> str:
    lines = [f"# The eyes test: {report['canvases']} known canvases, {report['size'][0]}x{report['size'][1]}, seed {report['seed']}",
             "", "Generated by `python -m apelles.eyes_test`. Every number is measured against shapes drawn from "
             "a known list; see apelles/eyes_test.py for each definition.", ""]
    keys = [k for k in report["grids"][0] if k != "grid"]
    lines.append("| feature | " + " | ".join(g["grid"] for g in report["grids"]) + " |")
    lines.append("|---|" + "---|" * len(report["grids"]))
    for k in keys:
        lines.append(f"| {k} | " + " | ".join(json.dumps(g[k]) for g in report["grids"]) + " |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ophanic's read on known canvases, error per feature")
    ap.add_argument("-o", "--out", default="examples/eyes-test")
    ap.add_argument("--canvases", type=int, default=24)
    a = ap.parse_args(argv)
    rep = run(a.canvases)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=1) + "\n")
    (out / "REPORT.md").write_text(render(rep))
    print(render(rep), end="")


if __name__ == "__main__":
    main()
