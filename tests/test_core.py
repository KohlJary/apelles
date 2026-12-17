import shutil
import pytest
from PIL import Image

from apelles.read import describe, region_box
from apelles.translate import translate, CallError
from apelles import session

WHY = {"why": "test", "seen": "test reading"}


def test_read_knows_a_known_canvas():
    im = Image.new("RGB", (40, 40), (255, 255, 255))
    im.paste((0, 0, 0), (0, 0, 20, 20))
    d = describe(im, grid=2)
    assert d["regions"]["r1c1"]["value"] == 0.0 and d["regions"]["r1c1"]["color"] == "#000000"
    assert d["regions"]["r2c2"]["value"] == 100.0
    assert d["darkest"] == "r1c1"
    assert d["value_bands"]["dark"] == 0.25 and d["value_bands"]["light"] == 0.75


def test_read_is_deterministic():
    im = Image.effect_noise((64, 48), 40).convert("RGB")
    assert describe(im) == describe(im)


def test_region_box():
    assert region_box("r1c1", 100, 80, 4) == (0, 0, 25, 20)
    assert region_box("r4c4", 100, 80, 4) == (75, 60, 100, 80)
    with pytest.raises(ValueError):
        region_box("r5c1", 100, 80, 4)


def test_every_call_needs_a_why_and_a_reading():
    with pytest.raises(CallError):
        translate({"do": "fill", "region": "r1c1", "color": "#000000", "seen": "x"}, (100, 100))
    with pytest.raises(CallError):
        translate({"do": "fill", "region": "r1c1", "color": "#000000", "why": "x"}, (100, 100))


def test_translator_is_fixed_and_named():
    fn, prims = translate({"do": "darken", "region": "r1c1", "amount": 20, **WHY}, (100, 100))
    assert fn == "translate.darken"
    assert ("shift_value", -20.0) in prims
    with pytest.raises(CallError):
        translate({"do": "make it pretty", **WHY}, (100, 100))


needs_gimp = pytest.mark.skipif(not shutil.which("gimp-console-3.0"), reason="GIMP 3 not installed")


@needs_gimp
def test_paint_log_and_replay(tmp_path):
    calls = [{"do": "fill", "region": "r1c1", "color": "#203060", **WHY},
             {"do": "stroke", "points": [[5, 70], [90, 10]], "size": 6, "color": "#a02020", **WHY},
             {"do": "soften", "region": "r1c2", "radius": 3, **WHY},
             {"do": "lighten", "rect": [0, 50, 100, 80], "amount": 30, **WHY}]
    out = session.paint(calls, tmp_path / "a", size=(100, 80), ground="#e0d0b0", painter="test")
    d = describe(out)
    assert d["regions"]["r1c1"]["color"] == "#203060"
    head, steps = session.read_log(tmp_path / "a" / "log.jsonl")
    assert len(steps) == 4 and all(s["why"] and s["seen"] and s["translator"] for s in steps)
    assert (tmp_path / "a" / "frames" / "0004.png").exists()
    r = session.replay(tmp_path / "a" / "log.jsonl", tmp_path / "b")
    assert r["identical"], r


def test_ophanic_map_sees_a_small_dark_shape_a_region_average_hides():
    from apelles.read import shapes, value_map
    im = Image.new("RGB", (480, 240), (230, 230, 230))
    im.paste((20, 20, 20), (300, 60, 340, 120))   # small dark "tree", inside one 4x4 region
    found = shapes(im)
    dark = [s for s in found if s["band"] == "dark"]
    assert len(dark) == 1
    x0, y0, x1, y1 = dark[0]["box"]
    assert abs(x0 - 300) <= 10 and abs(x1 - 340) <= 10 and abs(y0 - 60) <= 10 and abs(y1 - 120) <= 10
    m = value_map(im)
    assert "█" in m and m.splitlines()[0].startswith("┌ ◆Canvas 480x240")
    # the 4x4 region read barely moves: the region holding it stays "light-ish"
    assert describe(im)["regions"]["r2c3"]["value"] > 60


def test_cortex_sees_the_tree_and_says_what_changed():
    from apelles import cortex
    before = Image.new("RGB", (320, 240), (160, 190, 220))
    before.paste((75, 107, 48), (0, 150, 320, 240))           # ground
    after = before.copy()
    after.paste((40, 70, 30), (180, 80, 240, 150))            # a dark crown
    prev = cortex.perceive(before)
    rd = cortex.perceive(after, previous=prev)
    crown = [s for s in rd.shapes if s.value <= 2]
    assert len(crown) == 1
    x0, y0, x1, y1 = crown[0].box
    assert abs(x0 - 180) <= 10 and abs(y1 - 150) <= 10
    ground = [s for s in rd.shapes if s.value == 3 and s.share > 0.2][0]
    assert ground.letter == [s for s in prev.shapes if s.value == 3][0].letter   # stable slug
    text = cortex.render(rd, previous=prev)
    assert "@value" in text and "@scene" in text and "@alerts" in text and "new shape" in text
    assert "touch at value" in text                            # crown vs ground: one shape from a distance


def test_expand_drills_into_a_shape():
    from apelles import cortex
    im = Image.new("RGB", (320, 240), (230, 230, 230))
    im.paste((20, 20, 20), (100, 60, 200, 180))
    rd = cortex.perceive(im)
    dark = [s for s in rd.shapes if s.value == 0][0]
    assert f"# expand {dark.letter}" in cortex.expand(im, dark.letter, rd)


def test_fovea_finds_what_the_grid_cant():
    """A 10 px dark square on a 512x384 canvas is under one 16 px cell: the overview
    can't name it, the fovea zooms there and does."""
    from PIL import Image, ImageDraw
    from apelles.cortex import perceive, fovea_targets, zoom
    im = Image.new("RGB", (512, 384), (220, 220, 220))
    ImageDraw.Draw(im).rectangle([203, 141, 212, 150], fill=(30, 30, 30))
    rd = perceive(im, 32, 24, fold=True)
    assert not any(s.value <= 3 for s in rd.shapes)
    boxes = fovea_targets(rd)
    assert boxes
    b = boxes[0]
    assert b[0] <= 203 and b[2] >= 213 and b[1] <= 141 and b[3] >= 151
    sub = zoom(rd.rgb, b, min(rd.cell_px) / 4)
    assert any(s.value <= 2 for s in sub.shapes)


def test_fold_drops_boundary_slivers_keeps_small_real_shapes():
    from PIL import Image, ImageDraw
    from apelles.cortex import perceive
    im = Image.new("RGB", (512, 384), (220, 220, 220))
    d = ImageDraw.Draw(im)
    d.rectangle([37, 29, 301, 251], fill=(60, 60, 140))      # edges off the cell grid
    d.rectangle([400, 300, 431, 331], fill=(10, 10, 10))      # small and darker than all around
    raw, folded = perceive(im, 32, 24), perceive(im, 32, 24, fold=True)
    assert folded.folded > 0 and len(folded.shapes) < len(raw.shapes)
    assert any(s.value == 0 and s.box[0] >= 384 for s in folded.shapes)


def test_drill_refuses_typed_values_and_scores_by_arithmetic():
    import pytest
    from PIL import Image, ImageDraw
    from apelles import drill
    from apelles.translate import CallError
    d = drill.new("hues", 1)
    with pytest.raises(CallError):
        drill.check(d, [{"do": "fill", "rect": d["swatches"][0]["rect"], "color": "#1a1a1a", "why": "w", "seen": "s"}])
    with pytest.raises(CallError):
        drill.check(d, [{"do": "darken", "rect": [0, 0, 10, 10], "amount": 5, "why": "w", "seen": "s"}])
    im = Image.new("RGB", tuple(d["size"]), (128, 128, 128))
    dr = ImageDraw.Draw(im)
    for s in d["swatches"]:
        g = int((s["target"] * 10 + 5) * 2.55)
        dr.rectangle([s["rect"][0], s["rect"][1], s["rect"][2] - 1, s["rect"][3] - 1], fill=(g, g, g))
    sc = drill.score(d, im)
    assert sc["hits"] == 10 and sc["mean_error"] < 1


def test_equal_value_drill_all_targets_five():
    from apelles import drill
    d = drill.new("equal")
    assert {s["target"] for s in d["swatches"]} == {5} and len({s["start"] for s in d["swatches"]}) == 10
