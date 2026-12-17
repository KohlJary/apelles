# Value scale (hues, seed 1): RoboKohl's dry run

This is a pipe test, not Eris's work and not anyone's art. It checks that the drill can't be
gamed by arithmetic, and that looking actually helps.

The painter (RoboKohl) saw only the value *digit* of each swatch after each pass, the same
resolution `apelles look` gives. Each pass adds calls to the last one and repaints from the start,
so every pass is fully logged and replayable.

| pass | rule the painter used | in band | mean error (value units; a band is 10) |
|---|---|---|---|
| 1 | 10 amount per value step, from the starting digits | 1/10 | 14.3 |
| 2 | look, then 15 per remaining step | 2/10 | 10.3 |
| 3 | look again | 4/10 | 8.3 |
| 4 | look again | 5/10 | 7.1 |

What it shows:

- **The arithmetic guess fails.** 10 per step lands one swatch of ten. `lighten` and `darken` are
  GIMP brightness, and they move luma by different amounts for different hues. The only way
  forward is to look and adjust.
- **Hue fools the eye, and the drill catches it.** Cadmium red starts at value 1. Read as luma,
  it's nearly black, and it has to go to 9. Ultramarine starts at 2.
- **The extremes are slow.** After four passes, sap green is stuck at 2 (target 0), and cadmium
  red is stuck at 8 (target 9). Brightness approaches black and white without reaching them,
  which is roughly true of paint too: you don't get black out of sap green. A painter who
  notices this in the log and says so is doing the lesson.

Files: `drill.json` (targets), `BRIEF.md` (what the painter gets), `start/` (the starting canvas),
`passN.json` (the calls, with why and seen), `passN/` (painting, frames, log, score).
