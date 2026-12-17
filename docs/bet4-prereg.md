# Bet 4, pre-registered: the log carries the painting

Written 2026-12-17, before any reader has run on any painting. The bet is from the four in robokohl's docs/ideas/apelles.md: "Choose the reader and a fixed set of composition features in advance. The reader sees only the log and has to recover those features. The threshold is written down before the test."

The code that runs it is `apelles/bet4.py`, committed with this file. Changing either after a run means a new pre-registration with a new date, and the old result stays reported.

## The reader

- **Model:** `claude-haiku-5-5`, through `claude -p`, one call per painting, no retries.
- **What it sees:** for each step, the kind of call (`fill`, `ellipse`, `stroke`...), the why line and the seen line, exactly as the log has them. Nothing else: no coordinates, colors, primitives, frames, painting or title. `bet4.prose()` builds this, and the full text it saw is saved with the result.
- **What it answers:** six questions, each from a fixed list of options (`bet4.QUESTIONS`), as JSON.

## The features

Each is measured from the finished painting by `cortex.perceive` at 32x24, with no model. A "large shape" covers at least 3% of the canvas.

| feature | options | chance |
|---|---|---|
| value_key: mean value digit under 3.5, from 3.5 to under 6.5, or 6.5 and up | dark / middle / light | 1/3 |
| darkest_side: horizontal third holding the darkest large shape's center | left / center / right | 1/3 |
| lightest_side: same, for the lightest large shape | left / center / right | 1/3 |
| top_hue: commonest hue family in the top half's cells | 8 families | 1/8 |
| bottom_hue: same, for the bottom half | 8 families | 1/8 |
| shape_count: number of large shapes | 1-3 / 4-6 / 7+ | 1/3 |

A reader guessing at random gets about 1.6 of 6.

## The threshold

**The bet holds on a painting when the reader gets 4 or more of the 6.** It's tested on Eris's first painting, the first one that isn't a smoke test. Results on smoke tests (RoboKohl's landscape) are dry runs of the harness. They're reported as dry runs and don't count for or against the bet.

## Known limits, said now

- The features are coarse on purpose, so a log written for a person could carry them. They don't test whether the log carries the painting's look, only its layout and key.
- The eyes test (examples/eyes-test/FINDINGS.md) shows that cortex makes sliver shapes at boundaries. They're small, so the 3% floor keeps them out of the large-shape features, but they can still tip a hue count where the halves are close.
- One reader, one call: a pass or a miss on one painting is one data point, and it's reported as one.
