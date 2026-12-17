# What the eyes test says (2026-12-17)

Read with REPORT.md, which `python -m apelles.eyes_test` writes. It covers 24 canvases of 3 to 6 flat rectangles in five hue families at three saturations, plus size, change and thin-line probes. Every truth comes from the list the canvas was drawn from. These are flat synthetic rectangles. Nothing here says how the eyes do on a real painting with gradients, texture or soft edges, and that's the next test to write.

**Trust these:**
- **Value inside a shape.** It's exact: digit error 0 on every interior cell, at both grids.
- **Hue family.** Right for every shape found, including the faint ones (chroma about 0.10, just over cortex's gray cutoff). It hasn't been tested below that.
- **Large shapes.** All 101 were found. Their boxes land within half a cell (5.6 px at 32x24, 3.0 px at 64x48).
- **Darkening a shape by 5 or more value units.** @changes named the shape every time. At 3 units it missed 3 or 4 times in 10, because the cell digit didn't flip.

**Don't trust these yet:**
- **Small things.** At the default 32x24 grid, a square is found every time only from 48 px up. At 64x48, from 24 px. Below that it's hit and miss, and the per-size shares come from 12 trials each, so they're noisy. This is the tree finding again: a crown smaller than about three cells may not exist for the painter.
- **Boundaries.** Edge cells mix two colors, and 84-89% of them read as a value neither shape has. They also make phantom shapes: about 12.5 extra small shapes per canvas, which crowd @scene and its legend. A painter reading @scene sees slivers along every edge that aren't on the canvas.
- **Edges.** @edge >= 3 catches 87-88% of boundary cells, with false edges in about 1.5% of flat cells.
- **Thin lines.** A 2 px line shows strongly in @edge (9) and gets its own shape, but its value in the cell is a blend (7-8 on a light ground). The painter sees a line there, not how dark it is.

**What would fix the worst of it (not done here):**
- Drop shapes whose cells all sit on a boundary, or fold them into the neighbor they're closest to in value. That cuts the phantom slivers.
- Default to 64x48 when a canvas has detail under three cells, or have `expand` run on any shape under 2% of the canvas.

## Later the same day: the zoom (fovea) and sliver folding

Both fixes above are now in `cortex.py`, and `apelles look` uses them. Measured with the same 24 canvases and the same square probes. The script is the eyes test's own definitions, with folding on:

| | before | after |
|---|---|---|
| extra (phantom) shapes per canvas, 32x24 | 12.58 | 1.46 |
| smallest dark square found every time, 32x24 | 48 px | 6 px (overview or fovea) |
| smallest dark square found every time, 64x48 | 24 px | 4 px (overview or fovea) |

**Folding:** a component that is all boundary, has no interior cell, and has a value *between* its neighbors' is a blend of two sides of an edge, so it's folded into the closest neighbor. A small shape darker or lighter than everything around it isn't a blend and stays.

**Fovea:** the eyes' saccade. Cells the overview couldn't name, plus small shapes with an edge on them, get grouped. The three biggest groups are perceived again at a quarter of the cell size and printed under `@fovea`. The first version only triggered on edges. It missed mid-size squares (32 px found 75% of the time), because folding had handed the square's edge cells to the ground. Unnamed cells trigger now, edge or not.

`perceive()` still defaults to `fold=False`, so bet 4's pre-registered features read exactly as they did when it was registered. A 4 px square on 4 px zoom cells is still a coin flip: that's the zoom's own grid limit, and it would take a second zoom.

The 24 canvases are in `canvases/`, each with its truth (the shapes it was drawn from) and the read
`apelles look` gives today (folding and fovea on). The square probes behind the fovea numbers are
in `examples/fovea-evidence/`.
