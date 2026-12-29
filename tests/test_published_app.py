# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Module 7 page, end to end: upload a data file, fill in the study, and reach the download.

Streamlit's test runner can't click a file uploader, so the script swaps st.file_uploader for one that returns a small
CSV. Skipped when Streamlit is not installed."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

ROOT = str(Path(__file__).resolve().parent.parent)


def _page(root):
    import csv
    import io
    import sys

    import streamlit as st

    sys.path.insert(0, root)
    from oem.app.pages import published_data

    class Upload:
        name = "data.csv"

        def __init__(self, data):
            self.data = data

        def getvalue(self):
            return self.data

    header = ["ID", "CN_1.Oneness", "CN_2.Community", "River", "Plants", "Outside Activities", "Age",
              "White/ Caucasian", "NaturalSum"]
    rows = [[str(i), str(i % 4 + 1), str((i + 1) % 4 + 1), str(i % 2), str((i + 1) % 2), f"hiking near home {i}",
             str(18 + i % 5), "1" if i % 3 else "", "1"] for i in range(1, 30)]
    buf = io.StringIO()
    csv.writer(buf).writerows([header] + rows)
    original = st.file_uploader
    survey = Upload(b"Q2. What did you draw? Select all that apply.\nRiver\nPlants\n")
    survey.name = "survey.txt"

    def uploader(label, **kw):
        if label.startswith("Data"):
            return Upload(buf.getvalue().encode())
        if label.startswith("Upload your filled-in measures template"):
            if st.session_state.get("_no_template"):
                return None
            sys.path.insert(0, root + "/tests")
            from m7_helpers import fill_template
            from oem import measures_template as MT
            filled = Upload(fill_template(MT.make_template(st.session_state["m7_suggested"])))
            filled.name = "template.xlsx"
            return filled
        if label.startswith("Your instrument"):
            return [survey]
        if label == "humeta.json" and st.session_state.get("_card"):  # updating a Library card
            card = Upload(st.session_state["_card"])
            card.name = "humeta.json"
            return card
        return None
    st.file_uploader = uploader
    try:
        published_data.render(signed_in=False, publish_disabled=True, publish_hint="Sign in to send.")
    finally:
        st.file_uploader = original


def test_upload_to_download():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["m7_title"] = "Example data"
    at.session_state["m7_authors"] = "Libarkin, Julie C.; 0000-0003-2741-2737"
    at.session_state["m7_pasted"] = ("1. I often feel a sense of oneness with the natural world around me.\n"
                                     "2. I think of the natural world as a community to which I belong.")
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("Read **9 columns** and **29 rows**" in s.value for s in at.success)
    assert any(s.value.startswith("Ready: metadata for") for s in at.success), [e.value for e in at.error]
    assert [h.value for h in at.header][-1].startswith("Step 6")
    assert any("how your data set will look in the HuMeta library catalogue" in e.label for e in at.expander)


def test_updating_a_library_card_starts_from_its_humeta_json():
    import json
    card = {"profile": "humeta", "resource": {"title": "Love for ice cream (made-up example)",
                                             "creators": [{"name": "Example, Rosa"}], "description": "Made-up survey answers.",
                                             "keywords": ["ice cream", "humeta:construct:interest"]},
            "study": {"population": {"participant_roles": ["students"], "description": "Twenty pretend students."},
                      "ethics": {"human_subjects_review": "exempt"}}}
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["_card"] = json.dumps(card).encode()
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("Updating the Library card for *Love for ice cream (made-up example)*" in m.value for m in at.markdown)
    assert at.session_state["m7_title"] == "Love for ice cream (made-up example)"
    assert at.session_state["m7_desc"] == "Made-up survey answers." and at.session_state["m7_kw"] == "ice cream"
    assert at.session_state["m7_pop"] == "Twenty pretend students." and at.session_state["m7_review"] == "exempt"


def test_linking_an_instrument_gives_its_item_names():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["m7_title"] = "Example data"
    at.session_state["m7_authors"] = "Libarkin, Julie C."
    at.session_state["m7_instrument_Construct 1"] = "math-sense-of-belonging"  # the CN items, named in the template
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    names = [str(x) for df in at.dataframe for x in df.value.get("humeta_variable", [])]
    assert "sbm_q01" in names and "sbm_q02" in names, names
    assert any(b.label.startswith("⬇️ Data with HuMeta column names") for b in at.get("download_button"))


def test_contribute_the_instrument():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["m7_title"] = "Example data"
    at.session_state["m7_authors"] = "Libarkin, Julie C."
    at.session_state["m7_contribute"] = True
    at.session_state["m7_ci_name"] = "Campus Outdoors Survey"
    at.session_state["m7_ci_desc"] = "What students draw and why they go outdoors."
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("team-written item(s) under CC BY 4.0" in c.value for c in at.caption)



def test_groups_come_from_the_survey_and_can_be_renamed():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["m7_title"] = "Example data"
    at.session_state["m7_authors"] = "Libarkin, Julie C."
    at.session_state["m7_sources"] = "10.1016/j.jenvp.2004.10.001\nnot a doi"
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("Not a DOI" in w.value for w in at.warning)
    wording = [str(x) for df in at.dataframe for x in df.value.get("item_wording", [])]
    assert any("What did you draw" in w for w in wording), wording


def test_move_a_column_to_another_group():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["m7_title"] = "Example data"
    at.session_state["m7_authors"] = "Libarkin, Julie C."
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    at.multiselect(key="m7_move_cols_0").set_value(["Plants"])
    at.selectbox(key="m7_move_to").set_value("__new__")
    at.run()
    at.text_input(key="m7_move_new").set_value("Plants drawn")
    at.run()
    at.button(key="m7_move_go").click()
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state["m7_moves"] == {"Plants": "Plants drawn"}
    constructs = [str(x) for df in at.dataframe for x in df.value.get("construct", [])]
    assert "Plants drawn" in constructs, constructs



def test_pauses_until_the_measures_template_is_uploaded():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["_no_template"] = True
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("Describe your measures to continue" in i.value for i in at.info)
    assert not any(h.value.startswith("Step 3") for h in at.header)
    assert any(b.label.startswith("⬇️ Download the measures template") for b in at.get("download_button"))


def _guided_page(root, answered):
    import sys
    from pathlib import Path

    import streamlit as st

    sys.path.insert(0, root)
    from oem.app.pages import published_data

    fixtures = Path(root) / "tests" / "fixtures"

    class Upload:
        def __init__(self, name, data):
            self.name, self.data = name, data

        def getvalue(self):
            return self.data

    def uploader(label, **kw):
        if label.startswith("Data"):
            return Upload("export.csv", (fixtures / "ice-cream-qualtrics.csv").read_bytes())
        if label.startswith("Your instrument"):
            return [Upload("ice-cream.qsf", (fixtures / "ice-cream.qsf").read_bytes())]
        if label.startswith("Continue from saved answers") and answered == "restore":
            sys.path.insert(0, root + "/tests")
            from test_guided import answers

            from oem import guided
            return Upload("HuMeta-answers.json", guided.answers_json(answers(), {}, "survey", {}, "", []))
        return None

    original = st.file_uploader
    st.file_uploader = uploader
    if answered is True and "m7_answers" not in st.session_state:
        sys.path.insert(0, root + "/tests")
        from test_guided import answers
        st.session_state["m7_answers"] = answers()
    try:
        published_data.render(signed_in=False, publish_disabled=True, publish_hint="Sign in to send.")
    finally:
        st.file_uploader = original


def test_guided_questions_pause_until_answered():
    at = AppTest.from_function(_guided_page, args=(ROOT, False), default_timeout=60)
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("found 3 group(s)" in m.value for m in at.markdown)
    assert any("Describe your measures to continue" in i.value for i in at.info)
    assert not any(h.value.startswith("Step 3") for h in at.header)


def test_guided_questions_answered_continue():
    at = AppTest.from_function(_guided_page, args=(ROOT, True), default_timeout=60)
    at.session_state["m7_title"] = "Ice cream"
    at.session_state["m7_authors"] = "Example, R."
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any(h.value.startswith("Step 3") for h in at.header)
    assert any("Love for ice cream" in m.value for m in at.markdown)
    assert any(b.label.startswith("⬇️ Save these answers") for b in at.get("download_button"))


def test_guided_questions_restored_from_saved_answers():
    at = AppTest.from_function(_guided_page, args=(ROOT, "restore"), default_timeout=60)
    at.session_state["m7_title"] = "Ice cream"
    at.session_state["m7_authors"] = "Example, R."
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("All 11 question column(s)" in m.value for m in at.success)
    assert any(h.value.startswith("Step 3") for h in at.header)
    assert any(b.label.startswith("💾 Save my answers so far") for b in at.get("download_button"))


def _dictionary_page(root, good):
    import sys

    import streamlit as st

    sys.path.insert(0, root)
    sys.path.insert(0, root + "/tests")
    from test_dictionary import GOOD, workbook

    from oem.app.pages import published_data

    class Upload:
        name = "icecream.xlsx"

        def getvalue(self):
            rows = [r[:] for r in GOOD]
            if not good:
                rows[0][4] = "LICS 2 (fun)"
            return workbook(rows, formula=False)

    st.file_uploader = lambda label, **kw: Upload() if label.startswith("Data") else None
    published_data.render(signed_in=False, publish_disabled=True, publish_hint=None)


@pytest.mark.parametrize("good", [True, False])
def test_data_dictionary_in_the_file_is_checked_and_used(good):
    at = AppTest.from_function(_dictionary_page, args=(ROOT, good), default_timeout=60)
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    labels = [e.label for e in at.expander]
    assert any(label.startswith("📋 Your data dictionary (sheet Data Dictionary): "
                                + ("looks good" if good else "1 thing(s) to fix")) for label in labels), labels
    assert not any(s.label == "Sheet to describe" for s in at.selectbox)  # the dictionary isn't offered as data


def _paper_page(root):
    import sys

    import streamlit as st

    sys.path.insert(0, root)
    sys.path.insert(0, root + "/tests")
    from test_doi_lookup import RECORD, TEXT

    from oem import doi_lookup as DL
    from oem import published as PD
    from oem.app.pages import published_data

    DL.crossref = lambda doi, email="": DL.parse_crossref(RECORD["message"])
    DL.open_access_pdf = lambda meta, email="": (b"%PDF-made-up", "https://journal.example.org/pdf/1")
    PD.paper_text = lambda data: TEXT
    st.file_uploader = lambda label, **kw: None
    published_data.render(signed_in=False, publish_disabled=True, publish_hint=None)


def test_paper_doi_fills_in_the_study_details():
    at = AppTest.from_function(_paper_page, args=(ROOT,), default_timeout=60)
    at.run()
    at.text_input(key="m7_paper_doi_in").input("10.9999/icecream.2026.1").run()
    at.button(key="m7_paper_go").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    fill = at.session_state["m7_prefill"]  # Step 3 puts these in its boxes when it appears
    assert fill["title"] == "Data for: Love for ice cream in college students (doi:10.9999/icecream.2026.1)"
    assert fill["authors"] == "Example, Rosa; 0000-0000-0000-0001\nSample, Sam"
    assert fill["pdoi"] == "10.9999/icecream.2026.1"
    assert fill["sources"].splitlines()[0].startswith("10.9999/lics.2019")
    assert any("Love for ice cream in college students" in s.value for s in at.success)


def test_step_3_fills_in_from_the_paper():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["m7_prefill"] = {"title": "Data for: Love for ice cream in college students",
                                      "authors": "Example, Rosa; 0000-0000-0000-0001\nSample, Sam",
                                      "pdoi": "10.9999/icecream.2026.1"}
    at.session_state["m7_authors"] = "Typed, Already"  # a box the researcher filled stays as it is
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.text_input(key="m7_title").value == "Data for: Love for ice cream in college students"
    assert at.text_area(key="m7_authors").value == "Typed, Already"
    assert at.text_input(key="m7_pdoi").value == "10.9999/icecream.2026.1"


def test_step_5_lists_what_to_fix_in_plain_words():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.run()  # no title, no authors
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any(w.value.startswith("**Almost there.") and "No dataset title" in w.value for w in at.warning)
    assert any(e.label.startswith("📖 Words HuMeta uses") for e in at.expander)


def _plain_page(root):
    import sys

    sys.path.insert(0, root)
    from oem.app.pages import published_data
    published_data.render(signed_in=False, publish_disabled=True, publish_hint=None)


def test_try_the_made_up_example():
    at = AppTest.from_function(_plain_page, args=(ROOT,), default_timeout=60)
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    at.radio(key="m7_start").set_value("template").run()
    assert at.session_state["m7_route"] == "Upload a filled-in measures template (.xlsx)"
    at.button(key="m7_example_on").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert any("Read **16 columns**" in s.value for s in at.success), [s.value for s in at.success]
    assert any("found 3 group(s)" in m.value for m in at.markdown)
    assert any("3 of 3 group(s) answered" in m.value for m in at.markdown)  # the example comes answered
    assert not at.button(key="m7_go_4").disabled
    assert any("nothing can be sent to the Library" in i.value for i in at.info)
    walkthrough = [m.value for m in at.markdown if "Example walkthrough" in m.value]
    assert len(walkthrough) == 6, walkthrough  # a sign on every step
    at.button(key="m7_example_off").click().run()
    assert "m7_example" not in at.session_state
    assert not any("Read **16 columns**" in s.value for s in at.success)


def _hidden(at) -> set[str]:
    """The sections the page's style hides (one step shows at a time)."""
    import re
    return {k for h in at.get("html") for k in re.findall(r"\.st-key-(m7_\w+)", h.proto.body)}


def test_one_step_at_a_time():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["m7_title"] = "Example data"
    at.session_state["m7_authors"] = "Libarkin, Julie C."
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state["m7_step"] == 1
    assert _hidden(at) == {"m7_step_2", "m7_step_3", "m7_step_4", "m7_step_5", "m7_step_6"}
    assert not at.button(key="m7_go_6").disabled  # every step can be reached
    at.button(key="m7_next_1").click().run()
    assert at.session_state["m7_step"] == 2
    at.button(key="m7_go_4").click().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state["m7_step"] == 4
    assert _hidden(at) == {"m7_intro", "m7_step_1", "m7_step_2", "m7_step_3", "m7_step_5", "m7_step_6"}


def test_steps_wait_for_the_one_before():
    at = AppTest.from_function(_page, args=(ROOT,), default_timeout=60)
    at.session_state["m7_route"] = "Upload a filled-in measures template (.xlsx)"
    at.session_state["_no_template"] = True
    at.session_state["m7_step"] = 5  # can't be on a step that isn't reached
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert at.session_state["m7_step"] == 2
    assert at.button(key="m7_go_3").disabled
    assert not [b for b in at.button if b.key == "m7_next_2"]
