"""Timelapse and readable log (Plans deafb818), from a synthetic painting folder: no GIMP."""
import json

from PIL import Image

from apelles import timelapse as T
from apelles.session import pixel_hash


def _folder(tmp_path, n=3):
    f = tmp_path / "painting"
    (f / "frames").mkdir(parents=True)
    Image.new("RGB", (64, 48), "#ffffff").save(f / "frames" / "0000.png")
    steps = []
    for i in range(1, n + 1):
        p = f / "frames" / f"{i:04d}.png"
        Image.new("RGB", (64, 48), (255 - 60 * i, 200, 200)).save(p)
        steps.append({"step": i, "call": {"do": "fill", "rect": [0, 0, 10 * i, 10], "color": "#aa0000",
                                          "why": f"reason {i}", "seen": f"saw {i}"},
                      "why": f"reason {i}", "seen": f"saw {i}", "translator": "translate.fill",
                      "primitives": [["fill"]], "frame": f"frames/{i:04d}.png", "frame_hash": pixel_hash(p)})
    Image.open(f / "frames" / f"{n:04d}.png").save(f / "painting.png")
    head = {"apelles_log": 1, "title": "test piece", "painter": "nobody", "size": [64, 48], "ground": "#ffffff",
            "grid": 4, "environment": {"gimp": "x", "apelles": "y"}, "result": pixel_hash(f / "painting.png")}
    (f / "log.jsonl").write_text("\n".join(json.dumps(x) for x in [head, *steps]) + "\n")
    return f


def test_every_frame_in_order_with_the_ground_first_and_the_painting_held(tmp_path):
    f = _folder(tmp_path)
    res = T.render(f, tmp_path / "out")
    assert res["frames"] == 5 and res["mismatched_steps"] == []
    gif = Image.open(res["gif"])
    assert gif.n_frames == 5 and gif.size == (64, 48 + T.CAPTION_H)
    md = (tmp_path / "out" / "process.md").read_text()
    assert md.startswith("# test piece") and "## Step 2: fill rect [0, 0, 20, 10] color #aa0000" in md
    assert "- **Why:** reason 3" in md and "- **Saw:** saw 1" in md and "`translate.fill`" in md


def test_a_frame_that_doesnt_match_its_hash_is_named_and_left_out(tmp_path):
    f = _folder(tmp_path)
    Image.new("RGB", (64, 48), "#000000").save(f / "frames" / "0002.png")
    res = T.render(f, tmp_path / "out")
    assert res["mismatched_steps"] == [2] and res["frames"] == 4
    assert "don't match the log's hashes:** steps 2" in (tmp_path / "out" / "process.md").read_text()
