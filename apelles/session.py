"""A painting session: calls in, a painting and its log out. Replay checks it.

The log (log.jsonl) is the artwork's other half. Line 1 is the environment
(pinned so a replay can be judged); every next line is one call: what the
painter asked for, why, which reading of the canvas it came from, the
translator function that handled it, the exact GIMP primitives, the frame it
left, and that frame's hash. Replaying the calls in the same environment must
give the same pixels.
"""
from __future__ import annotations

import hashlib
import json
import platform
from pathlib import Path
from typing import Any, Dict, Iterable, List

import numpy as np
from PIL import Image

from . import __version__, gimp
from .read import describe
from .translate import translate

LOG = "log.jsonl"


def pixel_hash(path) -> str:
    """sha256 of the decoded RGB pixels (not the file bytes, which carry metadata)."""
    a = np.asarray(Image.open(path).convert("RGB"))
    return hashlib.sha256(a.tobytes() + str(a.shape).encode()).hexdigest()


def environment() -> Dict[str, Any]:
    return {"apelles": __version__, "gimp": gimp.version(), "python": platform.python_version(),
            "os": platform.platform()}


def paint(calls: Iterable[Dict[str, Any]], outdir, size=(512, 384), ground: str = "#ffffff",
          grid: int = 4, painter: str = "unknown", title: str = "") -> Path:
    """Translate every call (refusing the whole painting if any is bad), paint, log."""
    calls = list(calls)
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    translated = [translate(c, size, grid) for c in calls]  # raises before GIMP runs
    out = outdir / "painting.png"
    frames = outdir / "frames"
    gimp.paint(size, [prims for _, prims in translated], out, frames, ground=ground)
    head = {"apelles_log": 1, "title": title, "painter": painter, "size": list(size), "ground": ground,
            "grid": grid, "environment": environment(), "result": pixel_hash(out)}
    with open(outdir / LOG, "w") as f:
        f.write(json.dumps(head) + "\n")
        for i, (call, (fn, prims)) in enumerate(zip(calls, translated), 1):
            frame = frames / f"{i:04d}.png"
            f.write(json.dumps({"step": i, "call": call, "why": call["why"], "seen": call["seen"],
                                "translator": fn, "primitives": prims,
                                "frame": str(frame.relative_to(outdir)), "frame_hash": pixel_hash(frame)}) + "\n")
    return out


def read_log(logpath) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    lines = [json.loads(l) for l in Path(logpath).read_text().splitlines() if l.strip()]
    return lines[0], lines[1:]


def replay(logpath, outdir) -> Dict[str, Any]:
    """Re-run a log's calls from scratch and compare every frame and the result."""
    head, steps = read_log(logpath)
    out = paint([s["call"] for s in steps], outdir, size=tuple(head["size"]), ground=head["ground"],
                grid=head["grid"], painter=head.get("painter", "unknown"), title=head.get("title", ""))
    _, again = read_log(Path(outdir) / LOG)
    drift = [s["step"] for s, a in zip(steps, again) if s["frame_hash"] != a["frame_hash"]]
    env_now = environment()
    return {"identical": pixel_hash(out) == head["result"] and not drift,
            "drifted_steps": drift,
            "environment_matches": env_now == head["environment"],
            "environment_then": head["environment"], "environment_now": env_now}


def look(path, grid: int = 4) -> Dict[str, Any]:
    """What the painter sees: the structured read of a canvas."""
    return describe(path, grid)
