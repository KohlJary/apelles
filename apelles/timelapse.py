"""A painting's log, rendered the way artists post their process (Plans deafb818).

From a painting folder (log.jsonl, frames/, painting.png) this writes:

  timelapse.gif   every frame in order, the blank ground first, the finished painting held
                  at the end; under each frame, the step number and what the call was.
  timelapse.mp4   the same, if ffmpeg is on the PATH (H.264, for posting).
  process.md      the readable log: for each step, what she did, why, and what she saw
                  before deciding, with the translator that turned it into GIMP operations.

Nothing is re-painted: frames come from the folder, and each one is checked against the hash
the log recorded when it was painted. A frame that doesn't match is named, never shown.

    python -m apelles.timelapse examples/smoke-robokohl/painting
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image, ImageDraw, ImageFont

from .session import pixel_hash, read_log

CAPTION_H = 44
FRAME_MS = 700
HOLD_MS = 2500


def _what(call: Dict[str, Any]) -> str:
    bits = [str(call.get("do", "?"))]
    for k in ("region", "rect", "color", "amount", "radius"):
        if k in call:
            bits.append(f"{k} {call[k]}")
    return " ".join(bits)


def _captioned(img: Image.Image, text: str) -> Image.Image:
    w, h = img.size
    out = Image.new("RGB", (w, h + CAPTION_H), (24, 24, 24))
    out.paste(img.convert("RGB"), (0, 0))
    d = ImageDraw.Draw(out)
    font = ImageFont.load_default()
    line = text if len(text) <= 80 else text[:79] + "…"
    d.text((8, h + 14), line, fill=(235, 235, 235), font=font)
    return out


def frames_checked(folder: Path) -> tuple[List[Dict[str, Any]], List[int]]:
    """The log's steps whose frame matches the recorded hash, and the steps that don't."""
    head, steps = read_log(folder / "log.jsonl")
    good, bad = [], []
    for s in steps:
        f = folder / s["frame"]
        if f.exists() and pixel_hash(f) == s["frame_hash"]:
            good.append(s)
        else:
            bad.append(s["step"])
    return good, bad


def process_md(folder: Path) -> str:
    head, steps = read_log(folder / "log.jsonl")
    _, bad = frames_checked(folder)
    env = head.get("environment", {})
    lines = [f"# {head.get('title') or 'Untitled'}",
             "",
             f"Painted by {head.get('painter', 'unknown')} on a {head['size'][0]}x{head['size'][1]} canvas, "
             f"ground {head.get('ground')}, in {len(steps)} steps. "
             f"GIMP: {env.get('gimp', '?')}; Apelles {env.get('apelles', '?')}. "
             f"The finished painting's hash is {head.get('result', '?')[:16]}…; `python -m apelles replay` "
             "repaints it from this log.",
             ""]
    if bad:
        lines += [f"**Frames that don't match the log's hashes:** steps {', '.join(map(str, bad))}. "
                  "They're left out of the timelapse.", ""]
    for s in steps:
        lines += [f"## Step {s['step']}: {_what(s['call'])}",
                  "",
                  f"- **Saw:** {s.get('seen', '')}",
                  f"- **Why:** {s.get('why', '')}",
                  f"- **How:** `{s.get('translator', '?')}`, {len(s.get('primitives') or [])} GIMP operation(s)",
                  ""]
    return "\n".join(lines)


def render(folder, out=None) -> Dict[str, Any]:
    folder = Path(folder)
    out = Path(out) if out else folder
    out.mkdir(parents=True, exist_ok=True)
    head, steps = read_log(folder / "log.jsonl")
    good, bad = frames_checked(folder)
    images: List[Image.Image] = []
    durations: List[int] = []
    blank = folder / "frames" / "0000.png"
    if blank.exists():
        images.append(_captioned(Image.open(blank), f"{head.get('title') or ''}: the ground"))
        durations.append(FRAME_MS)
    for s in good:
        images.append(_captioned(Image.open(folder / s["frame"]), f"{s['step']}/{len(steps)}  {_what(s['call'])}"))
        durations.append(FRAME_MS)
    final = folder / "painting.png"
    if final.exists() and pixel_hash(final) == head.get("result"):
        images.append(_captioned(Image.open(final), f"{head.get('title') or ''}, by {head.get('painter', '?')}"))
        durations.append(HOLD_MS)
    if not images:
        raise ValueError("no frames to show")
    gif = out / "timelapse.gif"
    images[0].save(gif, save_all=True, append_images=images[1:], duration=durations, loop=0, optimize=False)
    (out / "process.md").write_text(process_md(folder))
    mp4 = None
    if shutil.which("ffmpeg"):
        with tempfile.TemporaryDirectory() as td:
            listing = Path(td) / "frames.txt"
            rows = []
            for i, (im, ms) in enumerate(zip(images, durations)):
                p = Path(td) / f"{i:04d}.png"
                im.save(p)
                rows += [f"file '{p}'", f"duration {ms / 1000:.3f}"]
            rows.append(f"file '{Path(td) / f'{len(images) - 1:04d}.png'}'")
            listing.write_text("\n".join(rows) + "\n")
            mp4 = out / "timelapse.mp4"
            r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                                "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-pix_fmt", "yuv420p", "-c:v", "libx264",
                                str(mp4)], capture_output=True, text=True)
            if r.returncode != 0:
                mp4 = None
    return {"gif": str(gif), "mp4": str(mp4) if mp4 else None, "process": str(out / "process.md"),
            "frames": len(images), "mismatched_steps": bad}


def main(argv=None):
    ap = argparse.ArgumentParser(description="A painting's log as a timelapse and a readable process log")
    ap.add_argument("folder", help="a painting folder (log.jsonl, frames/, painting.png)")
    ap.add_argument("-o", "--out", help="where to write (default: the folder)")
    a = ap.parse_args(argv)
    res = render(a.folder, a.out)
    for k, v in res.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
