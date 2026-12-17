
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
