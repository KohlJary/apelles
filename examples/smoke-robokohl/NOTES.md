# Smoke test: RoboKohl, not Eris

A pipe test, labeled as such. RoboKohl painted this through Apelles on 2026-12-17 to prove the
whole path before Eris touches it. RoboKohl saw the canvas only through `apelles look`. It is not
Eris's work and isn't part of any demo.

- Pass 1 (6 calls): sky, ground, hill, sun, tree. The read: **0% darks**, the tree at value 43
  melting into the hill at 38, and the sun only 3.4 points above the sky.
- Pass 2 (4 more calls, each citing the pass 1 numbers): darken the crown, push the sun toward
  white, darken the top of the sky, soften the horizon.
- Replay: all 10 frames pixel-identical (`apelles replay painting/log.jsonl OUT`).

What went wrong, found from the read: the crown pixels did darken (to about value 24), but on a 4x4
grid the tree is a fraction of r3c3, so the region average hardly moved and darks still read 0%.
The painter can't see a correction smaller than a region. Fix for the eyes: a finer grid
(`--grid 8`) or region-free features (the darkest blob, edge maps). That's for the eyes test.

Update, same night: `apelles look` now leads with an Ophanic value map and a shape list. On this
painting the map shows why the fix didn't land: the crown (about value 24) and the hill (about 37)
fall in the same low-mid band, so the tree reads as a bump on the hill. The next correction is
value separation, not more darkening of a region.
