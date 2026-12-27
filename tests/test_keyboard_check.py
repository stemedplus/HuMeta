"""The keyboard check's rules for a focus stop nobody can see (scripts/keyboard_check.py)."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "keyboard_check", Path(__file__).resolve().parents[1] / "scripts" / "keyboard_check.py"
)
kc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kc)


def stop(left, width=100, label="x", hidden=False, vw=390):
    return {"label": label, "left": left, "right": left + width, "top": 10, "bottom": 40, "width": width, "height": 30,
            "vw": vw, "vh": 844, "hidden": hidden, "inSidebar": False}


def test_on_screen_is_fine():
    assert not kc.off_screen(stop(20))
    assert not kc.off_screen({"body": True})


def test_off_the_left_edge_counts():
    # A closed sidebar slides to the left: its buttons end at or before x = 0.
    assert kc.off_screen(stop(-300, width=280))


def test_off_the_right_edge_or_hidden_or_zero_size_counts():
    assert kc.off_screen(stop(400))
    assert kc.off_screen(stop(20, hidden=True))
    assert kc.off_screen(stop(20, width=0) | {"height": 0})


def test_hidden_stops_lists_labels_in_order():
    stops = [stop(20, label="Skip to main content"), stop(-300, label="Words HuMeta uses"), stop(-300, label="About this app")]
    assert kc.hidden_stops(stops) == ["Words HuMeta uses", "About this app"]


def test_report_marks_failures():
    text = kc.report([{"page": "About", "size": "phone", "stops": 30, "hidden": ["Words HuMeta uses"]},
                      {"page": "About", "size": "laptop", "stops": 50, "hidden": []}])
    assert "| About | phone | 30 | 1 | FAIL |" in text
    assert "| About | laptop | 50 | 0 | pass |" in text
    assert "Words HuMeta uses" in text
