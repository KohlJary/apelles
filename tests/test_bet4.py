"""Bet 4's harness (docs/bet4-prereg.md): the reader sees prose only; truth and scoring are fixed."""
from apelles import bet4 as B
from tests.test_timelapse import _folder


def test_the_reader_sees_no_coordinates_colors_or_primitives(tmp_path):
    f = _folder(tmp_path)
    text = B.prose(f / "log.jsonl")
    assert "Why: reason 2" in text and "Saw: saw 1" in text and "2. fill." in text
    assert "#aa0000" not in text and "rect" not in text and "[0, 0" not in text and "primitives" not in text


def test_truth_is_measured_and_scoring_uses_the_written_threshold(tmp_path):
    f = _folder(tmp_path)
    true = B.truth(f / "painting.png")
    assert set(true) == set(B.QUESTIONS)
    assert B.score(true, true)["holds"] and B.score(true, true)["correct"] == 6
    wrong = {k: "nope" for k in true}
    assert B.score(wrong, true) == {"per_feature": {k: False for k in true}, "correct": 0, "of": 6,
                                    "threshold": 4, "holds": False}


def test_a_check_with_a_stand_in_reader(tmp_path):
    f = _folder(tmp_path)
    seen = {}

    def reader(text):
        seen["text"] = text
        return 'Here you go: {"value_key": "light", "top_hue": "red"}'
    res = B.check(f, reader)
    assert res["answers"]["value_key"] == "light" and res["answers"]["darkest_side"] == ""
    assert "only the notes above" in seen["text"] and res["reader_saw"] == seen["text"]
