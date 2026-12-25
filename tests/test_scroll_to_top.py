# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Scrolling to the top on module and step navigation, through st.iframe.

The deprecated components html helper must not come back: Streamlit directs
that use to st.iframe, whose HTML runs with same-origin access to the app
page, so the script can still scroll window.parent.
"""

import types
from pathlib import Path

import pytest

common = pytest.importorskip("oem.app.common")


@pytest.fixture
def frames(monkeypatch):
    """Capture the frames scroll_to_top emits, with a fresh session state."""
    emitted = []
    fake_st = types.SimpleNamespace(
        session_state={},
        iframe=lambda html, **kwargs: emitted.append((html, kwargs)),
    )
    monkeypatch.setattr(common, "st", fake_st)
    return emitted


def test_scroll_to_top_uses_a_hidden_supported_frame(frames):
    common.scroll_to_top()
    assert len(frames) == 1
    html, kwargs = frames[0]
    assert kwargs == {"height": 1, "tab_index": -1}
    assert "window.parent.document" in html
    assert "el.scrollTop = 0" in html
    assert "window.parent.scrollTo(0, 0)" in html
    # Repeats while the new module finishes drawing.
    assert "[100, 300, 700]" in html


def test_every_navigation_emits_a_fresh_frame(frames):
    # A changed frame is what makes the browser run the script again, so
    # going Next (or to another module) lands at the top every time.
    common.scroll_to_top()
    common.scroll_to_top()
    assert frames[0][0] != frames[1][0]


def test_scroll_to_an_anchor_for_the_next_step(frames):
    common.scroll_to_top(".st-key-m2_where")
    html, _kwargs = frames[0]
    assert 'querySelector(".st-key-m2_where")' in html
    assert "scrollIntoView({block: 'start'})" in html


def test_a_new_module_scrolls_once(frames):
    common.scroll_to_top_on_new_module("1. Describe Your Study")
    common.scroll_to_top_on_new_module("1. Describe Your Study")
    assert len(frames) == 1
    common.scroll_to_top_on_new_module("2. Theory and Measures")
    assert len(frames) == 2


def test_the_deprecated_components_helper_is_gone():
    source = (Path(__file__).resolve().parent.parent / "oem" / "app" / "common.py").read_text(encoding="utf-8")
    assert "components.v1" not in source
    assert "components.html" not in source


def test_module_and_next_navigation_emit_the_scroll_script():
    """In the real app: opening a module scrolls to its top, and Next
    scrolls to that module's progress bar, each with a fresh frame."""
    testing = pytest.importorskip("streamlit.testing.v1")
    app = str(Path(__file__).resolve().parent.parent / "openscience.py")
    at = testing.AppTest.from_file(app, default_timeout=90)
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]

    def scroll_frames():
        return [e.proto.srcdoc for e in at.get("iframe") if "window.parent" in e.proto.srcdoc]

    at.session_state["app_mode"] = "2. Theory and Measures"
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    module_frames = scroll_frames()
    assert len(module_frames) == 1
    assert "el.scrollTop = 0" in module_frames[0]
    assert "scrollIntoView" not in module_frames[0]

    at.button(key="m2_next_1").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state["m2_step"] == 2
    next_frames = scroll_frames()
    assert len(next_frames) == 1
    assert next_frames != module_frames
    assert 'querySelector(".st-key-m2_where")' in next_frames[0]
    assert "scrollIntoView({block: 'start'})" in next_frames[0]
