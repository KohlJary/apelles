"""The hands: run translated primitives in GIMP 3, headless.

One GIMP process per painting. A plan file lists the steps; GIMP runs each
step's primitives in order and saves a frame after every step, which is what
the timelapse is made from. Only the primitives in translate.py are executed.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

GIMP = os.environ.get("APELLES_GIMP") or shutil.which("gimp-console-3.0") or "gimp-console-3.0"

# Runs inside GIMP's Python. Reads the plan path from APELLES_PLAN.
_SCRIPT = r'''
import json, os
import gi
gi.require_version("Gimp", "3.0"); gi.require_version("Gegl", "0.4")
from gi.repository import Gimp, Gegl, Gio
plan = json.load(open(os.environ["APELLES_PLAN"]))
w, h = plan["size"]
img = Gimp.Image.new(w, h, Gimp.ImageBaseType.RGB)
layer = Gimp.Layer.new(img, "canvas", w, h, Gimp.ImageType.RGB_IMAGE, 100, Gimp.LayerMode.NORMAL)
img.insert_layer(layer, None, 0)
Gimp.context_set_antialias(True)
Gimp.context_set_opacity(100.0)
Gimp.context_set_paint_mode(Gimp.LayerMode.NORMAL)
Gimp.context_set_brush_hardness(1.0)
if plan.get("start"):
    src = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(plan["start"]))
    s = src.get_layers()[0]
    Gimp.edit_copy([s]); fl = Gimp.edit_paste(layer, False)[0]; Gimp.floating_sel_anchor(fl)
    src.delete()
else:
    Gimp.context_set_foreground(Gegl.Color.new(plan["ground"])); layer.edit_fill(Gimp.FillType.FOREGROUND)
def save(path):
    Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, img, Gio.File.new_for_path(path), None)
def run(p):
    k = p[0]
    if k == "select_rect":
        img.select_rectangle(Gimp.ChannelOps.REPLACE, p[1], p[2], p[3] - p[1], p[4] - p[2])
    elif k == "select_ellipse":
        img.select_ellipse(Gimp.ChannelOps.REPLACE, p[1], p[2], p[3] - p[1], p[4] - p[2])
    elif k == "select_none":
        Gimp.Selection.none(img)
    elif k == "fg":
        Gimp.context_set_foreground(Gegl.Color.new(p[1]))
    elif k == "fill":
        layer.edit_fill(Gimp.FillType.FOREGROUND)
    elif k == "brush":
        Gimp.context_set_brush_size(float(p[1])); Gimp.paintbrush_default(layer, [float(c) for c in p[2]])
    elif k == "shift_value":
        layer.brightness_contrast(max(-1.0, min(1.0, p[1] / 100.0)), 0.0)
    elif k == "blur":
        f = Gimp.DrawableFilter.new(layer, "gegl:gaussian-blur", "")
        c = f.get_config(); c.set_property("std-dev-x", float(p[1])); c.set_property("std-dev-y", float(p[1]))
        f.update(); layer.merge_filter(f)
    else:
        raise ValueError("unknown primitive " + str(k))
save(plan["frames"] + "/0000.png")
for i, step in enumerate(plan["steps"], 1):
    for p in step:
        run(p)
    save(plan["frames"] + "/%04d.png" % i)
save(plan["out"])
img.delete()
print("APELLES_OK")
'''


class GimpError(RuntimeError):
    pass


def version() -> str:
    try:
        out = subprocess.run([GIMP, "--version"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return out.strip().splitlines()[-1] if out.strip() else "unknown"


def paint(size, steps: List[List[Any]], out: Path, frames: Path, ground: str = "#ffffff",
          start: str | None = None, timeout: int = 600) -> None:
    """Run every step's primitives; write frames/0000.png .. NNNN.png and out."""
    out, frames = Path(out).resolve(), Path(frames).resolve()
    frames.mkdir(parents=True, exist_ok=True)
    plan_path = frames.parent / "gimp-plan.json"
    plan: Dict[str, Any] = {"size": list(size), "ground": ground, "steps": steps,
                            "frames": str(frames), "out": str(out),
                            "start": str(Path(start).resolve()) if start else None}
    plan_path.write_text(json.dumps(plan))
    script = frames.parent / "gimp-run.py"
    script.write_text(_SCRIPT)
    env = dict(os.environ, APELLES_PLAN=str(plan_path))
    try:
        r = subprocess.run([GIMP, "-i", "-n", "--quit", "--batch-interpreter", "python-fu-eval",
                            "-b", f"exec(open({str(script)!r}).read())"],
                           capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        raise GimpError(f"GIMP took longer than {timeout}s")
    if "APELLES_OK" not in r.stdout or not out.exists():
        raise GimpError("GIMP didn't finish the painting:\n" + (r.stderr or r.stdout)[-2000:])
