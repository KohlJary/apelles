# Value scale, hues (seed 1)

Ten swatches. Move each one to its target value: 0 is black, 9 is white, and a value N means a mean of N*10 to N*10+9 on Ophanic's 0-100 scale.

Your only moves are `lighten` and `darken` on a whole swatch, with an `amount` from 1 to 100. Amounts don't map one-to-one onto value, and they map differently for different hues, so look (`apelles look`) and adjust. Every call needs `why` and `seen`, like any Apelles call. Scores go in the log next to your reasons. Crit is about the reasons.

| # | swatch | starts as | target | rect |
|---|---|---|---|---|
| 0 | cadmium yellow | #fdd017 | 6 | [4, 24, 60, 176] |
| 1 | yellow ochre | #cc9a3a | 8 | [68, 24, 124, 176] |
| 2 | cadmium red | #e30022 | 9 | [132, 24, 188, 176] |
| 3 | alizarin crimson | #a2213a | 7 | [196, 24, 252, 176] |
| 4 | ultramarine | #2a3faa | 5 | [260, 24, 316, 176] |
| 5 | phthalo green | #123f2f | 3 | [324, 24, 380, 176] |
| 6 | sap green | #507d2a | 0 | [388, 24, 444, 176] |
| 7 | burnt sienna | #e97451 | 4 | [452, 24, 508, 176] |
| 8 | dioxazine purple | #5d2f86 | 1 | [516, 24, 572, 176] |
| 9 | cerulean | #2a7bbf | 2 | [580, 24, 636, 176] |

Example call:
```json
{"do": "darken", "rect": [4, 24, 60, 176], "amount": 20, "why": "swatch 0 reads value 5, target 0: darken a lot, then look", "seen": "@value shows 5 across swatch 0"}
```
