"""Smoke test: open every page of the Streamlit app and fail on any exception.

Uses Streamlit's built-in headless test runner (no browser). Skipped when
Streamlit is not installed, so the library tests still run anywhere.
Run with:  python -m pytest tests/test_app_smoke.py -v
"""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "openscience.py")
PAGES = [
    "About this app",
    "1. Describe Your Study",
    "2. Theory and Measures",
    "3. Check, Register & Export",
    "4. Deposit Data in the STEMEd+ Commons Library",
    "5. Descriptive & Scale Analytics",
    "6. Find Related Data",
    "7. Describe Existing Data",
]


def _errors(at: AppTest) -> list[str]:
    return [str(e.value) for e in at.exception]


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_without_errors(page):
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not _errors(at), f"start page raised: {_errors(at)}"
    if page != "About this app":
        at.session_state["app_mode"] = page
        at.run()
    assert not _errors(at), f"{page} raised: {_errors(at)}"
    assert at.header, f"{page} rendered no header"


def test_beta_banner_shows_until_dismissed():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert any("Beta: an early release" in m.value for m in at.markdown), "beta notice missing"
    at.button(key="beta_banner_dismiss").click()
    at.run()
    assert not _errors(at)
    assert not any("Beta: an early release" in m.value for m in at.markdown), "beta notice still shown after Got it"


def test_module_pages_open_with_a_short_header():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.session_state["app_mode"] = "1. Describe Your Study"
    at.run()
    assert not _errors(at)
    text = " ".join(m.value for m in at.markdown)
    assert "Beta: an early release" not in text, "the full beta notice belongs on the About page only"
    assert "How do you want to start?" in text
    assert any("About this module" in e.label for e in at.expander)
    assert any(e.label.startswith("Notes: the HuMeta profile") for e in at.expander)


def test_module_1_points_published_studies_to_module_7():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.session_state["app_mode"] = "1. Describe Your Study"
    at.run()
    at.button(key="module1_to_module7").click()
    at.run()
    assert not _errors(at)
    assert at.session_state["app_mode"] == "7. Describe Existing Data"


def test_help_link_opens_the_no_coding_box():
    at = AppTest.from_file(APP, default_timeout=60)
    at.query_params["help"] = ""
    at.run()
    assert not _errors(at)
    box = next(e for e in at.sidebar.expander if e.label.startswith("🙋 Help shape HuMeta"))
    assert box.proto.expanded
    at.button(key="help_m7").click().run()
    assert not _errors(at)
    assert at.session_state["app_mode"] == "7. Describe Existing Data"


def test_link_opens_a_module():
    at = AppTest.from_file(APP, default_timeout=60)
    at.query_params["module"] = "7"
    at.run()
    assert not _errors(at)
    assert at.session_state["app_mode"] == "7. Describe Existing Data"
def test_invalid_study_file(monkeypatch):
    import io
    import streamlit as st

    monkeypatch.setattr(
        st, "file_uploader",
        lambda *args, **kwargs: (
            io.BytesIO(b"invalid json")
            if kwargs.get("key") == "module1_import"
            else None
        ),
    )

    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.session_state["app_mode"] = "1. Describe Your Study"
    at.run()
    at.button(key="module1_import_go").click().run()

    assert not at.exception
    assert any("This doesn't look like" in e.value for e in at.error)

    details = next(e for e in at.expander if e.label == "Technical details")
    assert not details.proto.expanded

def test_invalid_csv_file(monkeypatch):
    import io
    import streamlit as st
    from oem.app.pages.analytics import PRIVATE

    upload = io.BytesIO(b"")
    upload.name = "invalid.csv"

    monkeypatch.setattr(
        st, "file_uploader",
        lambda *args, **kwargs: (
            upload
            if kwargs.get("key") == "m5_upload"
            else None
        ),
    )

    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    at.session_state["app_mode"] = "5. Descriptive & Scale Analytics"
    at.session_state["m5_source"] = PRIVATE
    at.run()

    assert not at.exception
    assert any("We couldn't read this file" in e.value for e in at.error)

    details = next(e for e in at.expander if e.label == "Technical details")
    assert not details.proto.expanded

def test_each_page_links_to_peer_help_tagged_with_its_module():
    at = AppTest.from_file(APP, default_timeout=90)
    at.run()
    at.session_state["app_mode"] = "5. Descriptive & Scale Analytics"
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    stuck = [m.value for m in at.markdown if "Ask other HuMeta users" in m.value]
    assert stuck and "title=%5BModule+5%5D" in stuck[0] and "is%3Aanswered" in stuck[0]
