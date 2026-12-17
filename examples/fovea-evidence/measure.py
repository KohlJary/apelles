"""The fovea evidence: every probe canvas behind "48 px -> 6 px", saved, with its read.

Run from the repo root: python examples/fovea-evidence/measure.py
Same probes as apelles.eyes_test.smallest_found (seed 7, 12 trials per size, one dark square on
a light ground), plus the phantom count on the eyes test's 24 canvases (seed 3), fold off vs on.
"""
import json, random, sys
from pathlib import Path
sys.path.insert(0, ".")
from apelles import eyes_test as E
from apelles.cortex import perceive, fovea_targets, zoom, render

OUT = Path(__file__).parent
SIDES = (4, 6, 8, 12, 16, 24, 32, 48)
SAVE_SIDE, SAVE_GRID = 6, (32, 24)   # the headline: the 12 canvases at 6 px, 32x24, saved with reads


def hit(shapes, x, y, side, ox=0, oy=0):
    return any(s.share < 0.5 and s.value <= 3 and ox + s.box[0] < x + side and ox + s.box[2] > x
               and oy + s.box[1] < y + side and oy + s.box[3] > y for s in shapes)


def phantoms(fold):
    rng = random.Random(3)
    canv = [E.scatter(rng, rng.randint(3, 6)) for _ in range(24)]
    tot = 0
    for shapes in canv:
        rd = perceive(E.draw(shapes), 32, 24, fold=fold)
        matched = set()
        for s in shapes:
            ins, _ = E._cell_masks(rd, s.box)
            labs = [int(rd.labels[rc]) for rc in ins if rd.labels[rc] >= 0]
            if labs:
                b = max(set(labs), key=labs.count)
                if labs.count(b) * 2 >= len(ins):
                    matched.add(b)
        g = int(rd.labels[0, 0])
        tot += sum(1 for i in range(len(rd.shapes)) if i not in matched and i != g)
    return round(tot / len(canv), 2)


rows = []
for cols, nrows in E.GRIDS:
    r = random.Random(7)
    for side in SIDES:
        ov = fv = 0
        for t in range(12):
            x, y = r.randint(0, E.W - side), r.randint(0, E.H - side)
            im = E.draw([E.Shape((x, y, x + side, y + side), (40, 40, 40), "K", "strong")])
            rd = perceive(im, cols, nrows, fold=True)
            o = hit(rd.shapes, x, y, side)
            f = o or any(hit(zoom(rd.rgb, b, min(rd.cell_px) / 4).shapes, x, y, side, b[0], b[1])
                         for b in fovea_targets(rd))
            ov += o; fv += f
            if side == SAVE_SIDE and (cols, nrows) == SAVE_GRID:
                stem = OUT / "canvases" / f"{side}px-trial{t:02d}"
                im.save(f"{stem}.png")
                Path(f"{stem}.look.txt").write_text(
                    f"# truth: a {side} px dark square at [{x}, {y}, {x + side}, {y + side}]\n"
                    f"# overview found it: {bool(o)} | overview or fovea found it: {bool(f)}\n\n"
                    + render(rd, channels=("scene",)) + "\n")
        rows.append({"grid": f"{cols}x{nrows}", "side_px": side, "overview": round(ov / 12, 3),
                     "with_fovea": round(fv / 12, 3)})

rep = {"phantoms_per_canvas": {"fold_off": phantoms(False), "fold_on": phantoms(True)}, "squares": rows}
(OUT / "report.json").write_text(json.dumps(rep, indent=1) + "\n")
md = ["# Fovea evidence", "", f"Phantom shapes per canvas (24 canvases, 32x24): fold off "
      f"{rep['phantoms_per_canvas']['fold_off']}, fold on {rep['phantoms_per_canvas']['fold_on']}.", "",
      "Share of 12 trials where a dark square of each side was found:", "",
      "| grid | side px | overview | overview or fovea |", "|---|---|---|---|"]
md += [f"| {r['grid']} | {r['side_px']} | {r['overview']} | {r['with_fovea']} |" for r in rows]
md += ["", f"The {SAVE_SIDE} px trials at {SAVE_GRID[0]}x{SAVE_GRID[1]} are in canvases/, each PNG with its "
       "read (the truth, whether it was found, and the full scene with every @fovea). "
       "Regenerate everything with `python examples/fovea-evidence/measure.py`."]
(OUT / "REPORT.md").write_text("\n".join(md) + "\n")
print("\n".join(md[:3]))
