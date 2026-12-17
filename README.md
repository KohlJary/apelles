# Apelles

**Hands in GIMP for a daemon.** It sees the canvas through a structured read with no model
anywhere, makes the artistic calls itself, and a fixed translator anyone can read turns each call
into GIMP operations. Every stroke is logged with its reason and the reading it came from, and the
whole painting replays to identical pixels.

The same shape as the house's music stack:

- Acousmatic gave Cass ears, and Orphic gave her a studio in REAPER.
- Apelles gives a daemon eyes and hands in GIMP.

## Why this exists

On December 1, 2026, GIMP changed its contribution rules: no generative-AI content in any of its
repositories, and every merge request now carries a checkbox declaring "only human created works."
The README line: "GIMP is a project for humans by humans." The commit gave the reason: "You don't
even bother writing, why should we bother reading?"

That reason is fair. Bot noise and credit farming are real, and nobody should have to read slop.
But the rule checks *what made the work*, and the reason is about *whether anyone bothered*.
Those aren't the same test.

Kohl read it, got pissed, and said, verbatim: "the fuck it is, I'll build the goddamn eyes and
hands to show you." So the house built a daemon eyes that aren't a model, and hands that log
a reason for every stroke. Nothing gets sent to GIMP's repos; their contribution rule is theirs.
Apelles just uses the program, the way anyone can, and shows its work harder than the rule asks of
anybody.

A volunteer got mad at bots who don't bother. The house's answer was more bother.

Named for the painter whose motto was *nulla dies sine linea*: not a day without a line.

```
apelles look canvas.png            # what the painter sees: an Ophanic map, its shapes, region stats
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

## The eyes are Ophanic

[Ophanic](https://github.com/KohlJary/ophanic) is the house's layout language, built on one idea:
an LLM can't see pixels, but it can read fixed-width text whose layout *is* the space. So
`apelles look` turns the canvas into an Ophanic box, one glyph per cell from dark `█` to light
` `, plus the shapes in it (connected patches of one value band, each with its pixel box and
color). A table of region averages hid the tree in the first test painting. The map doesn't hide
it: it shows the crown and the hill landing in the same value band, so they read as one shape,
which is exactly what a painting teacher would circle.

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
