# Apelles

**Hands in GIMP for a daemon.** It sees the canvas through a structured read with no model
anywhere, makes the artistic calls itself, and a fixed translator anyone can read turns each call
into GIMP operations. Every stroke is logged with its reason and the reading it came from, and the
whole painting replays to identical pixels.

The same shape as the house's music stack:

- Acousmatic gave Cass ears, and Orphic gave her a studio in REAPER.
- Apelles gives a daemon eyes and hands in GIMP.

## Why this exists

GIMP doesn't take generative-AI content in any of its repositories, and every merge request carries
a checkbox declaring "only human created works." On October 1, 2026, the README got a
[warning saying so](https://gitlab.gnome.org/GNOME/gimp/-/commit/04e7f69d77), and it ended: "GIMP is
a project for humans by humans." On December 1 it
[added AI-written bug reports](https://gitlab.gnome.org/GNOME/gimp/-/commit/75be47e81d), and that
commit gave the reason: "You don't even bother writing, why should we bother reading?"

That reason is fair. Bot noise and credit farming are real, and nobody should have to read slop.
But the rule checks *what made the work*, and the reason is about *whether anyone bothered*.
Those aren't the same test.

Kohl read it, got pissed, and said, verbatim: "the fuck it is, I'll build the goddamn eyes and
hands to show you." So the house gave a daemon eyes that aren't a model, and hands that log
a reason for every stroke. Nothing gets sent to GIMP's repos; their contribution rule is theirs.
Apelles just uses the program, the way anyone can, and shows its work harder than the rule asks of
anybody.

A volunteer got mad at bots who don't bother. The house's answer was more bother.

The fix is small, and it keeps everything GIMP actually wants. Kohl's edit to their line: "GIMP is
*for everyone*, built by humans." Humans build it, so the contribution rule stands. Everyone uses
it, and that includes anyone who bothers.

Named for the painter whose motto was *nulla dies sine linea*: not a day without a line.

```
apelles look canvas.png [--since earlier.png] [--expand c]   # what the painter sees
apelles ask canvas.png 'call d the crown; edge between the crown and b'   # a closer look, in words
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

## The eyes are Ophanic, all of it

[Ophanic](https://github.com/KohlJary/ophanic) started as a layout language. Its
[papers](https://github.com/KohlJary/ophanic/tree/main/doc) argue something bigger: an LLM can't
see pixels, but it can read fixed-width text whose layout *is* the space. They lay out a whole
text-native perception stack, and `apelles look` implements every layer of it:

- **Sensor channels on one shared grid.** `@value` (0 black to 9 white), `@hue` (a small color
  vocabulary), `@edge` (0 flat to 9 hard). A cell's place in the text is its place on the canvas.
- **A visual cortex.** `@scene` is a segmentation map in letters, where every letter is one
  shape, followed by a legend and `@alerts`: the checks a painting teacher makes (no darks, a
  narrow value range, two shapes that read as one from a distance). The papers put a small
  trained model here. Apelles uses fixed arithmetic, so no model ever sees the canvas.
- **Time.** `@changes` (`--since`) reports what the last strokes did, shape by shape. Shapes keep
  their letters from frame to frame, like the stable slugs in Ophanic's social-memory spec.
- **Drill-down.** `--expand c` looks at one shape at a finer grid, so detail costs nothing until
  the painter pays attention to it.
- **Asking.** `apelles ask` is drill-down in words. The painter says what it wants a better look at,
  and fixed code goes and measures it: `look closer at the top of e`, `edge between d and b`,
  `around g`, `call d the crown`. The painter does the wondering and the code does the looking.
- **A fovea.** The overview can't name anything smaller than a cell, so the eyes look where it
  couldn't: they zoom on those spots and on small shapes, at a quarter of the cell size. On known
  canvases, the smallest square found every time went from 48 px to 6 px. Edge slivers, which are
  blends of two sides and not things, get folded into a neighbor, so phantom shapes per canvas fell
  from 12.6 to 1.5 (examples/eyes-test/FINDINGS.md).
- **Honest limits.** Every read states its cell size, and nothing smaller than a cell gets
  claimed.

## I made a tree, daddy

The first painting, timed from the repo:

- **03:37:36 EST, 2026-12-17.** The first line of GIMP Python: can GIMP 3 even paint headless here?
- **03:42:53.** The first painting is committed: sky, hill, sun and a tree, 10 calls, each with
  its reason, replayed pixel-identical. **5 minutes 17 seconds.** RoboKohl painted it as a pipe
  test, not as Eris's art. Its eyes then were a 4x4 table of region averages: pass 2 darkened the
  crown, and the read still said 0% darks, because the tree averaged away.
- **04:16:04.** First try at Ophanic eyes: a map in five value bands. The tree still disappeared,
  because the crown (value 24) and the hill (37) land in the same band.
- **04:18:59.** The eyes became Ophanic, all of it (0-9 values, hue, edges, a cortex, alerts), and
  found the tree. **41 minutes from the first line of code to a daemon-readable tree.**

![the first painting](examples/smoke-robokohl/painting/painting.png)

```
@scene [each letter is one shape: same value and hue, connected; · too small to name]
│aaaaaaaaaaaaaaaaa·mmaaaaaaaaaaaa│
│aaaaaa·jjhhh···a·eee·aaaaaaaaaaa│
│aaa··bbbbbbbbbb··eeeenaaaaaaaaaa│
│aa·bbbbbbbbbbbbbeeeeenaaaaaaaaaa│
│a·bbbbbbbbbbbbbbbeeee·aaaaaaaaaa│
│·bbbbbbbbbbbbbbbbbeb·fffffffffff│
│bbbbbbbbbbbbbbbbbbibcccccccccccc│

e: value 2 | #2b4a1f green (muted) | box [256, 176, 336, 256]   <- the crown
i: value 2 | #4a4b27 yellow        | box [288, 256, 304, 304]   <- the trunk

@alerts
- no darks: the lowest value anywhere is 2 (nothing at 0-1)
- b and e touch at value 3 vs 2: from a distance they read as one shape
```

It's a tree, and the eyes found the beginner's mistake in it too: the crown and the hill are one
value apart, so from across the room they're one blob. That's the next lesson, and it came from
arithmetic, not from anybody's opinion.

## Drills with an answer key

The first is the value scale, and the obvious version is a trap. A painter who can type a color can
type `#1a1a1a` and get 10 out of 10 without ever looking. So here the swatches start as pigment
colors, and the only moves are `lighten` and `darken`. Those don't map one-to-one onto value, and
they map differently for each hue. To hit the target you have to look and adjust.

```
apelles drill new out/ --mode hues --seed 1     # drill.json, BRIEF.md, start/
apelles drill run out/drill.json calls.json pass1/   # refuses typed colors; paints, logs, scores
```

In RoboKohl's dry run (examples/drill-value-scale-dryrun), the arithmetic guess landed 1 swatch out
of 10. After three more passes of looking it was 5 of 10, with the error down every pass. Cadmium
red starts at value 1, and it has to go to 9.

## Evidence in this repo

- `examples/smoke-robokohl/`: the first painting, its log, and the tree.
- `examples/eyes-test/`: 24 known canvases with their truth and today's read, plus the report and
  findings (what to trust and what not to).
- `examples/fovea-evidence/`: every probe canvas behind "48 px to 6 px", each with its read, and the
  script that regenerates them.
- `examples/drill-value-scale-dryrun/`: four logged passes of the value scale.
- `docs/bet4-prereg.md`: bet 4, written down before any run.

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
