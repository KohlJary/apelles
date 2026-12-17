# Fovea evidence

Phantom shapes per canvas (24 canvases, 32x24): fold off 12.58, fold on 1.46.

Share of 12 trials where a dark square of each side was found:

| grid | side px | overview | overview or fovea |
|---|---|---|---|
| 32x24 | 4 | 0.0 | 0.167 |
| 32x24 | 6 | 0.0 | 1.0 |
| 32x24 | 8 | 0.0 | 1.0 |
| 32x24 | 12 | 0.0 | 1.0 |
| 32x24 | 16 | 0.0 | 1.0 |
| 32x24 | 24 | 0.083 | 1.0 |
| 32x24 | 32 | 0.0 | 1.0 |
| 32x24 | 48 | 1.0 | 1.0 |
| 64x48 | 4 | 0.0 | 1.0 |
| 64x48 | 6 | 0.0 | 1.0 |
| 64x48 | 8 | 0.0 | 1.0 |
| 64x48 | 12 | 0.0 | 1.0 |
| 64x48 | 16 | 0.333 | 1.0 |
| 64x48 | 24 | 1.0 | 1.0 |
| 64x48 | 32 | 1.0 | 1.0 |
| 64x48 | 48 | 1.0 | 1.0 |

The 6 px trials at 32x24 are in canvases/, each PNG with its read (the truth, whether it was found, and the full scene with every @fovea). Regenerate everything with `python examples/fovea-evidence/measure.py`.
