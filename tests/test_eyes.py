"""The eyes test (Plans 0e4200b4): its measurements are right on canvases where the answer is obvious."""
from apelles import eyes_test as E


def test_a_flat_canvas_has_no_shapes_but_the_ground_and_no_edges():
    rd = E.perceive(E.draw([]), cols=32, rows=24)
    assert len(rd.shapes) == 1 and int(rd.edge.max()) == 0


def test_a_large_square_is_found_with_its_own_value_inside():
    s = E.Shape((96, 96, 288, 256), (40, 40, 40), "K", "strong")
    g = E.measure([[s]], 32, 24)
    assert g["shapes_found"] == "1/1"
    assert g["value_interior_mae"] == 0.0
    assert g["box_error_px_mean"] < 16      # within a cell


def test_darkening_by_a_lot_is_always_named():
    out = E.change_detection(32, 24, deltas=(30,), trials=3)
    assert out["named_share_by_darkening"][30] == 1.0


def test_the_report_is_deterministic_and_has_every_feature():
    a, b = E.run(n_canvases=3), E.run(n_canvases=3)
    assert a == b
    keys = set(a["grids"][0])
    for k in ("value_interior_mae", "value_boundary_phantom_share", "hue_accuracy", "shapes_found",
              "extra_shapes_per_canvas", "box_error_px_mean", "edge_recall", "false_edge_share",
              "smallest_always_found_px", "named_share_by_darkening", "line_2px_own_shape"):
        assert k in keys
    assert "| feature |" in E.render(a)
