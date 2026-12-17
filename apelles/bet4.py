"""Bet 4: the log carries the painting (pre-registered in docs/bet4-prereg.md).

A reader sees only the log's prose: for each step, the kind of call ("fill", "ellipse",
"stroke"...), the why and the seen lines. It never sees coordinates, colors, primitives,
frames or the painting. From that alone it answers six questions about the composition.
The answers are scored against features computed from the finished painting with
cortex.perceive (no model). Everything here is fixed before any reader runs.

    python -m apelles.bet4 PAINTING_FOLDER --reader claude     # asks claude -p, scores, writes bet4.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict

from .cortex import perceive
from .session import read_log

READER_MODEL = "claude-haiku-5-5"
THRESHOLD = 4          # of 6 features, for the bet to hold on a painting
MAJOR = 0.03           # a shape covering at least 3% of the canvas
FAMILIES = ["red", "orange", "yellow", "green", "cyan", "blue", "purple", "gray"]
_FAM = {"R": "red", "O": "orange", "Y": "yellow", "G": "green", "C": "cyan", "B": "blue", "P": "purple",
        "K": "gray", "W": "gray", ".": "gray"}

QUESTIONS = {
    "value_key": ("Is the painting mostly dark, middle or light overall?", ["dark", "middle", "light"]),
    "darkest_side": ("Where is the darkest large shape, left, center or right?", ["left", "center", "right"]),
    "lightest_side": ("Where is the lightest large shape, left, center or right?", ["left", "center", "right"]),
    "top_hue": ("What color family covers most of the top half?", FAMILIES),
    "bottom_hue": ("What color family covers most of the bottom half?", FAMILIES),
    "shape_count": ("How many large shapes (each at least 3% of the canvas)?", ["1-3", "4-6", "7+"]),
}


def _third(x: float, w: float) -> str:
    return "left" if x < w / 3 else "right" if x >= 2 * w / 3 else "center"


def truth(painting) -> Dict[str, str]:
    """The six features of the finished painting, measured (cortex at 32x24)."""
    rd = perceive(painting, cols=32, rows=24)
    w = rd.size[0]
    mean = float(rd.value.mean())
    key = "dark" if mean < 3.5 else "light" if mean >= 6.5 else "middle"
    major = [s for s in rd.shapes if s.share >= MAJOR]
    dark = min(major, key=lambda s: (s.value, -s.share))
    light = max(major, key=lambda s: (s.value, s.share))
    cx = lambda s: (s.box[0] + s.box[2]) / 2

    def dominant(rows):
        c = Counter(_FAM.get(rd.hue[r][col].upper(), "gray") for r in rows for col in range(rd.cols))
        return c.most_common(1)[0][0]
    n = len(major)
    return {"value_key": key, "darkest_side": _third(cx(dark), w), "lightest_side": _third(cx(light), w),
            "top_hue": dominant(range(rd.rows // 2)), "bottom_hue": dominant(range(rd.rows // 2, rd.rows)),
            "shape_count": "1-3" if n <= 3 else "4-6" if n <= 6 else "7+"}


def prose(logpath) -> str:
    """What the reader sees: the kind of each call, its why and its seen. Nothing else."""
    head, steps = read_log(logpath)
    lines = [f"A painting in {len(steps)} steps. For each step: the kind of action, why, and what the "
             "painter saw just before."]
    for s in steps:
        lines.append(f"{s['step']}. {s['call'].get('do', '?')}. Why: {s.get('why', '')} Saw: {s.get('seen', '')}")
    return "\n".join(lines)


def prompt(text: str) -> str:
    qs = "\n".join(f'- "{k}": {q} One of: {", ".join(opts)}.' for k, (q, opts) in QUESTIONS.items())
    return (f"{text}\n\nYou have only the notes above, not the painting. Answer each question with one of "
            f"the options given, as a JSON object with these keys and nothing else:\n{qs}\n")


def parse(reply: str) -> Dict[str, str]:
    m = re.search(r"\{.*\}", reply or "", re.S)
    try:
        got = json.loads(m.group(0)) if m else {}
    except ValueError:
        got = {}
    return {k: str(got.get(k, "")).strip().lower() for k in QUESTIONS}


def score(answers: Dict[str, str], true: Dict[str, str]) -> Dict[str, Any]:
    per = {k: answers.get(k) == true[k] for k in QUESTIONS}
    n = sum(per.values())
    return {"per_feature": per, "correct": n, "of": len(QUESTIONS), "threshold": THRESHOLD, "holds": n >= THRESHOLD}


def claude_reader(text: str) -> str:
    """claude -p on the reader model; the API key is left out so it runs on the plan, not billed."""
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    r = subprocess.run(["claude", "-p", "--model", READER_MODEL, text], capture_output=True, text=True,
                       timeout=300, env=env)
    return r.stdout


def check(folder, reader: Callable[[str], str]) -> Dict[str, Any]:
    folder = Path(folder)
    text = prompt(prose(folder / "log.jsonl"))
    reply = reader(text)
    true = truth(folder / "painting.png")
    answers = parse(reply)
    return {"reader_model": READER_MODEL, "truth": true, "answers": answers, **score(answers, true),
            "reader_saw": text, "reader_said": reply}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Bet 4: can a reader recover the composition from the log alone?")
    ap.add_argument("folder")
    ap.add_argument("--reader", choices=["claude"], default="claude")
    ap.add_argument("-o", "--out", help="where to write bet4.json (default: the folder)")
    a = ap.parse_args(argv)
    res = check(a.folder, claude_reader)
    out = Path(a.out or a.folder) / "bet4.json"
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ("truth", "answers", "correct", "of", "holds")}, indent=1))


if __name__ == "__main__":
    main()
