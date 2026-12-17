# Apelles

**Hands in GIMP for a daemon.** It sees the canvas through a structured read with no model
anywhere, makes the artistic calls itself, and a fixed translator anyone can read turns each call
into GIMP operations. Every stroke is logged with its reason and the reading it came from, and the
whole painting replays to identical pixels.

The same shape as the house's music stack:

- Acousmatic gave Cass ears, and Orphic gave her a studio in REAPER.
- Apelles gives a daemon eyes and hands in GIMP.

Named for the painter whose motto was *nulla dies sine linea*: not a day without a line.

```
apelles look canvas.png            # what the painter sees
apelles paint calls.json out/      # paint; out/painting.png, out/frames/, out/log.jsonl
apelles replay out/log.jsonl again/   # same calls, same pixels, or it says which step drifted
```

A call:

```json
{"do": "darken", "rect": [262,170,342,250], "amount": 45,
 "why": "the painting has no darks at all, and the tree melts into the hill",
 "seen": "dark band 0%; r3c3 value 43.0 vs hill r3c2 37.7"}
```

The vocabulary is `fill`, `ellipse`, `stroke`, `lighten`, `darken` and `soften`. A call with no
`why` or no `seen` is refused: an operation with no reason makes the log decoration.

## What's checkable

1. **Replay.** The same calls in a pinned environment (GIMP, OS, Apelles version, recorded on the
   log's first line) give pixel-identical frames.
2. **Every op has a why.** Each step logs the call, its reason, the reading it came from, the
   translator function and the exact GIMP primitives.
3. **No model sees the canvas.** `apelles/read.py` is numpy arithmetic. The painter is a language
   model making calls from that read, so the claim is "no image model," never "no model anywhere."
4. **The log carries the painting.** Read only the log and recover the composition. (Still to be
   tested, with the threshold written down first.)

There's a smoke test in `examples/smoke-robokohl/`. It's RoboKohl's, not a daemon's art, and its
notes say what it got wrong.

Nothing here is sent to GIMP's repositories. Apelles uses GIMP, the way anyone can.

Requires GIMP 3 (`gimp-console-3.0`), numpy and Pillow. MIT.
