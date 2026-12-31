# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modules 1-6 one step at a time, and the made-up example across them."""

import re
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "openscience.py")


def _open(module: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=90)
    at.run()
    at.session_state["app_mode"] = module
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    return at


def _hidden(at, prefix: str) -> set[str]:
    return {k for h in at.get("html") for k in re.findall(rf"\.st-key-({prefix}\w+)", h.proto.body)}


def test_module_2_one_step_at_a_time():
    at = _open("2. Theory and Measures")
    assert at.session_state["m2_step"] == 1
    assert _hidden(at, "m2_") == {f"m2_step_{n}" for n in range(2, 7)}
    at.button(key="m2_next_1").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state["m2_step"] == 2
    assert "m2_intro" in _hidden(at, "m2_")
    at.button(key="m2_go_5").click().run()  # every step can be reached: they're all optional
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state["m2_step"] == 5


def test_the_example_runs_through_module_2_and_back():
    at = _open("2. Theory and Measures")
    at.button(key="example_start_m2").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state["humeta_example"]
    assert any("made-up study" in m.value for m in at.markdown)
    assert sum("Example walkthrough" in m.value for m in at.markdown) == 6  # a sign on every step
    assert any("2 construct(s)" in m.value for m in at.markdown), [m.value for m in at.markdown if "plan" in m.value]
    at.button(key="m2_go_6").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("question(s) in" in m.value for m in at.markdown)  # the survey files for REDCap and Qualtrics
    at.button(key="example_stop").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert "humeta_example" not in at.session_state
    assert not (at.session_state["project"] or {}).get("module2_plan") if "project" in at.session_state else True


@pytest.mark.parametrize("module", ["1. Describe Your Study", "3. Check, Register & Export",
                                    "4. Deposit Data in the STEMEd+ Commons Library", "5. Descriptive & Scale Analytics",
                                    "6. Find Related Data"])
def test_every_module_opens_with_the_example(module):
    at = _open("2. Theory and Measures")
    at.button(key="example_start_m2").click().run()
    at.session_state["app_mode"] = module
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("made-up study" in m.value for m in at.markdown)  # the banner, on every module


def test_module_1_waits_for_a_field():
    at = _open("1. Describe Your Study")
    assert at.session_state["m1_step"] == 1
    assert at.button(key="m1_go_2").disabled
    assert not [b for b in at.button if b.key == "m1_next_1"]


def test_module_1_with_the_example_keeps_answers_as_you_go():
    at = _open("1. Describe Your Study")
    at.button(key="example_start_m1").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert not at.button(key="m1_go_7").disabled  # a field is chosen: every step can be reached
    assert sum("Example walkthrough" in m.value for m in at.markdown) == 7
    title = next(t for t in at.text_input if t.key and t.key.startswith("profile_title_"))
    assert "Love for Ice Cream" in title.value
    title.set_value("Love for Ice Cream, retitled (made-up example)").run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state["profile_record"]["resource"]["title"].startswith("Love for Ice Cream, retitled")
    at.button(key="m1_go_7").click().run()
    assert any(m.value.startswith("**Profile check:**") for m in at.markdown)
    assert _hidden(at, "m1_") >= {f"m1_step_{n}" for n in range(1, 7)}


@pytest.mark.parametrize("module,prefix,last", [("3. Check, Register & Export", "m3_", 4),
                                                ("4. Deposit Data in the STEMEd+ Commons Library", "m4_", 6),
                                                ("5. Descriptive & Scale Analytics", "m5_", 5)])
def test_modules_3_to_5_one_step_at_a_time_with_the_example(module, prefix, last):
    at = _open(module)
    at.button(key=f"example_start_{prefix[:-1]}").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state[f"{prefix}step"] == 1
    assert _hidden(at, prefix) == {f"{prefix}step_{n}" for n in range(2, last + 1)}
    assert not at.button(key=f"{prefix}go_{last}").disabled, f"{module}: the example should reach every step"
    at.button(key=f"{prefix}go_{last}").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert sum("Example walkthrough" in m.value for m in at.markdown) == last


def test_module_6_offers_the_example_and_explains_its_tabs():
    at = _open("6. Find Related Data")
    assert any("Find variables across studies" in m.value for m in at.markdown)
    at.button(key="example_start_m6").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("made-up study" in m.value for m in at.markdown)
