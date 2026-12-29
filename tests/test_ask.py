"""apelles ask: words in, measurements out, checked against canvases whose truth is known."""
import json
import re

import pytest
from PIL import Image

from apelles.__main__ import main
from apelles.ask import AskError, Eyes, answer, split
from apelles.cortex import perceive

GROUND, DARK, NEAR = (200, 200, 200), (30, 30, 30), (190, 190, 190)


@pytest.fixture
def eyes():
    im = Image.new("RGB", (320, 240), GROUND)
    im.paste(DARK, (40, 40, 120, 120)); im.paste((200, 30, 30), (120, 40, 200, 120)); im.paste((120, 120, 120), (240, 160, 300, 220))
    return Eyes(perceive(im, fold=True))


def letter(e, x, y):
    return re.search(r"in (\w)$", e.ask(f"color at {x},{y}"))[1]


def test_an_edge_reports_the_contrast_that_was_painted(eyes):
    d, r = letter(eyes, 80, 80), letter(eyes, 160, 80)
    out = eyes.ask(f"edge between {d} and {r}")
    want = (0.2126 * 200 + 0.7874 * 30) / 2.55 - 30 / 2.55
    assert f"contrast: {want:.0f} value points on average, from {want:.0f} to {want:.0f}" in out
    assert f"{r} is the lighter side" in out and "about 1 px" in out and "lost" not in out


def test_a_soft_edge_is_wide_and_a_lost_edge_says_so():
    im = Image.new("RGB", (320, 240), (100, 100, 100)); im.paste((112, 112, 112), (160, 0, 320, 240))
    e = Eyes(perceive(im, fold=True))
    assert "lost (under 8 points) along 100%" in e.ask(f"where do {letter(e, 40, 100)} and {letter(e, 280, 100)} meet")


def test_shapes_apart_say_what_is_between(eyes):
    d, g = letter(eyes, 80, 80), letter(eyes, 270, 190)
    out = eyes.ask(f"edge between {d} and {g}")
    assert "don't touch" in out and "between them" in out


def test_parts_and_names(eyes):
    d = letter(eyes, 80, 80)
    whole, top, corner = eyes.box(d), eyes.box(f"the top of {d}"), eyes.box(f"bottom left of the {d}")
    assert top[3] < whole[3] and top[:3] == whole[:3]
    assert corner[0] == whole[0] and corner[3] == whole[3] and corner[2] < whole[2] and corner[1] > whole[1]
    eyes.ask(f"call {d} the door")
    assert eyes.box("the door") == whole
    with pytest.raises(AskError, match="names: door"):
        eyes.ask("zoom in on the window")


def test_a_close_look_finds_what_the_overview_missed():
    im = Image.new("RGB", (320, 240), GROUND); im.paste(DARK, (160, 120, 166, 126))
    assert "#1e1e1e" in Eyes(perceive(im, fold=True)).ask("look closer at 163,123")


def test_find_and_color_are_exact(eyes):
    assert eyes.ask("find darkest").startswith(letter(eyes, 80, 80)) and "#1e1e1e" in eyes.ask("color at 80,80")
    assert "red" in eyes.ask("find red")
    with pytest.raises(AskError, match="your call"):
        eyes.ask("find trees")


def test_one_bad_ask_does_not_stop_the_rest(tmp_path, capsys):
    p = tmp_path / "c.png"; Image.new("RGB", (64, 48), GROUND).save(p)
    text, bad = answer(p, "sing to me; color at 5,5")
    assert bad == 1 and "I know:" in text and "#c8c8c8" in text
    n = tmp_path / "names.json"
    assert main(["ask", str(p), "call a the sky", "--names", str(n)]) == 0 and "sky" in json.loads(n.read_text())
    assert main(["ask", str(p), "compare sky and sky; color of the sky", "--names", str(n)]) == 0


def test_split_takes_what_models_write():
    assert split("apelles ask c.png 'zoom a; edge between a and b'") == ["zoom a", "edge between a and b"]
    assert split("```\n- look closer at e.\n2. around b\n```") == ["look closer at e", "around b"]


def test_what_haiku_said_the_first_time(eyes):
    d = letter(eyes, 80, 80)
    assert "biggest jump" in eyes.ask(f"across {d} from 20,80 to 110,80")
    with pytest.raises(AskError, match="call . tree"):
        eyes.ask("edge between the tree and the hill")
    eyes.ask(f"call {d} the tree")
    assert "value" in eyes.ask("color at the tree")
