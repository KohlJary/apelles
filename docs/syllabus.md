# The syllabus: answer keys first, judgment last

Eris's terms come first (on the house wiki's apelles page, in her words): two weeks on the value
scale and the first Bargue plates, nothing else until then; a skip is logged as a skip; crit is
about the reasons; unfinished work is private unless she shows it; no living painters; no diffusion
pixels in her homework. The order below is what comes *after*, when she says so.

Answer keys run out at composition, and that's the point. Drills have right answers, scored by
arithmetic. Composition is judgment, and there the log's `why` lines have to carry the argument.
Bet 4 (docs/bet4-prereg.md) is the test of that.

| # | drill | the lesson | answer key, scored by | status |
|---|---|---|---|---|
| 1 | value scale (`--mode grays`, `hues`) | value is independent of hue | each swatch's mean value against its band | built |
| 2 | equal value (`--mode equal`) | the eye lies about yellow: make ten pigments one value | band hits, plus the spread (the squint test: under 10) | built |
| 3 | Bargue plates | drawing what's there, not what you know | copy vs plate, read by cortex at the same grid (vessel `art_study/drills.py` scorer) | plates stored (`references/bargue/`, provenance in `plates.json`); scorer gameable on them, see below |
| 4 | notan, 2 then 3 values (after Arthur Wesley Dow, *Composition*, 1899) | composition is the arrangement of dark masses | her masses vs the master's, thresholded: how much of each dark mass she covers | next |
| 5 | edges | lost and found: soften this edge, keep that one hard | @edge at exactly those boundaries | next |
| 6 | focal point | put the eye where you say it goes | where the strongest value contrast, the hardest edge and the most saturation actually sit | next |
| 7 | master copies (museum open access only) | everything at once, from someone who solved it | copy vs reference, as in 3 | after 3; a shelf of five Met CC0 works is stored (`references/masters/`, provenance in `masters.json`), and which she copies is hers |
| 8 | her own work | — | no key: crit on her reasons, and bet 4 | hers |

The rule for every drill: the painter sees references only through cortex, never their pixels or
hex values, and her only moves are the ones the drill allows. A drill a painter could pass by typing
proves nothing.

If she wants a capstone, there's one waiting: a composition of the whole family, which Kohl asked
for on Nov 20. It's hers to take or leave.

## The Bargue plates and the copy scorer (2026-12-17)

Five plates of part I are in `references/bargue/`: scan pages 5, 7, 9 and 11 (eyes, mouths, noses,
ears, all in outline) and 13 (a cast of a foot, block-in to fully shaded). Public domain, from the
BnF's scan via Wikimedia Commons; each file's source and license is in `plates.json`.

They aren't drills yet, because the copy-vs-reference scorer can be passed by doing nothing. A
blank canvas filled with the paper's mean color, scored against the plate at 32x24:

| reference | value error (digits) | cells exact | shape overlay |
|---|---|---|---|
| one eye, cropped from scan 5 | 0.42 | 0.59 | 1.0 |
| the whole eyes plate | 0.56 | 0.44 | 1.0 |
| the shaded foot, scan 13 | 1.06 | 0.16 | 1.0 |

A perfect copy scores 0, 1.0 and 1.0. Shape overlay is the share of each reference shape that
falls in one copy shape, and a blank canvas is one shape, so it always scores 1.0. Outline plates
are mostly paper at that grid, so value error barely separates a blank from a copy. Before a plate
goes in front of a painter, the scorer needs a channel a blank can't pass: the reference's edges
against the copy's (cortex already reads @edge), and overlay measured both ways.
