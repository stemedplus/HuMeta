# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Survey files (REDCap data dictionary, Qualtrics Advanced Format) built from a Module 2 plan."""

import csv
import io
import json
import re
from pathlib import Path

import pytest

from oem import guided
from oem import plan as P
from oem import survey as SV
from oem.library import Library

EXAMPLES = Path(__file__).resolve().parent.parent / "oem" / "examples"


@pytest.fixture(scope="module")
def lib():
    return Library.load()


def _construct(cid, label, shared=None):
    return {"id": cid, "label": label, "framework_id": None, "shared_construct_id": shared, "definition": ""}


def mixed_plan():
    plan = P.empty_plan()
    plan["constructs"] = [_construct("own.u", "Understanding", "conceptual_understanding"),
                          _construct("own.v", "Task value", "task_value"),
                          _construct("own.b", "Belonging", "sense_of_belonging"),
                          _construct("own.c", "Curiosity")]
    plan["measures"] = [
        {"construct": "own.u", "kind": "instrument", "instrument_id": "climate-change-concept-inventory"},
        {"construct": "own.v", "kind": "instrument", "instrument_id": "mslq", "dimension_id": "task-value"},
        {"construct": "own.b", "kind": "instrument", "instrument_id": "math-sense-of-belonging"},
        {"construct": "own.c", "kind": "question", "text": "I like to ask questions in class.", "scale_id": "agree5"},
        {"construct": "own.c", "kind": "published", "label": "Curiosity Inventory", "doi": "10.1037/a0016615"},
        {"construct": "own.c", "kind": "code", "label": "Asks a question", "text": "Asks an unprompted question."},
        {"construct": "own.u", "kind": "instrument", "instrument_id": "copus"},
    ]
    plan["standard_variables"] = ["participant_id", "timepoint", "age_years", "race_eth", "gender_identity",
                                  "consent_share"]
    plan["timepoints"] = ["pre", "post"]
    return plan


def _redcap_rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def test_every_question_is_named_for_its_codebook_variable(lib):
    plan = mixed_plan()
    survey = SV.build(lib, plan, "post")
    names = {v.name for v in P.build_codebook(lib, P.normalize(plan, lib)).variables}
    for q in survey.questions:
        if q.placeholder:
            continue
        for column in q.columns or [q.name]:
            assert column in names, column
    assert all(q.name.endswith("_post") for q in survey.questions if q.block.startswith("Climate"))
    multi = next(q for q in survey.questions if q.name == "ccci_q05_post")
    assert multi.kind == SV.MULTI and multi.columns[0] == "ccci_q05_a_post"


def test_wording_only_when_the_terms_allow_it(lib):
    survey = SV.build(lib, mixed_plan(), "pre")
    ccci = [q for q in survey.questions if q.name.startswith("ccci_")]
    assert ccci and not any(q.placeholder for q in ccci)  # shareable, with items in the library
    belonging = [q for q in survey.questions if q.name.startswith("sbm_")]
    assert len(belonging) == 28 and all(q.placeholder for q in belonging)  # not shareable: placeholders
    assert belonging[0].name == "sbm_01_pre" and belonging[0].choices[0] == (1, "Strongly disagree")
    assert any("don't allow HuMeta to copy" in n and "Sense of Belonging" in n for n in survey.notes)
    mslq = [q for q in survey.questions if q.name.startswith("mslq_task_value_")]
    assert len(mslq) == 6 and mslq[0].choices[0] == (1, "Not at all true of me")  # the library's 7-point scale


def test_answer_keys_are_never_written(lib):
    for item in lib.items("climate-change-concept-inventory", "ccci-2018"):
        assert not ({"key", "answer", "correct"} & set(item)), "the library item file should hold no keys"
    text = SV.to_redcap(SV.build(lib, mixed_plan(), "pre")) + SV.to_qualtrics(SV.build(lib, mixed_plan(), "pre"))
    assert "correct" not in text.lower().replace("incorrect", "")


def test_codes_and_observation_protocols_are_left_out(lib):
    survey = SV.build(lib, mixed_plan(), "pre")
    assert not any(q.name.startswith(("code_", "copus")) for q in survey.questions)
    assert any("Left out" in n and "codes" in n for n in survey.notes)
    assert any("observation protocol" in n for n in survey.notes)
    info = next(q for q in survey.questions if q.kind == SV.INFO)
    assert "10.1037/a0016615" in info.text


def test_redcap_dictionary_reads_back(lib):
    text = SV.to_redcap(SV.build(lib, mixed_plan(), "pre"))
    rows = _redcap_rows(text)
    assert list(rows[0]) == list(SV.REDCAP_COLUMNS)
    assert rows[0]["Variable / Field Name"] == "participant_id"  # the record ID comes first
    by_name = {r["Variable / Field Name"]: r for r in rows}
    assert by_name["timepoint"]["Field Annotation"].startswith("@HIDDEN-SURVEY @DEFAULT='1'")
    assert by_name["age_years"]["Text Validation Type OR Show Slider Number"] == "integer"
    assert by_name["race_eth"]["Field Type"] == "checkbox"
    assert by_name["sbm_01_pre"]["Matrix Group Name"] == "sbm"
    assert {r["Form Name"] for r in rows} == {"humeta_survey_pre"}
    questions = {q["id"]: q for q in guided.read_redcap(text.encode())}  # HuMeta's own reader understands it
    assert questions["race_eth"]["columns"][0][0] == "race_eth___aian"
    assert questions["ccci_q01_pre"]["choices"][-1] == (5, "I do not know.")


def test_redcap_record_id_when_the_plan_has_no_participant_id(lib):
    plan = mixed_plan()
    plan["standard_variables"] = ["age_years"]
    rows = _redcap_rows(SV.to_redcap(SV.build(lib, plan, "pre")))
    assert rows[0]["Variable / Field Name"] == "record_id"


def test_qualtrics_advanced_format(lib):
    text = SV.to_qualtrics(SV.build(lib, mixed_plan(), "post"))
    assert text.startswith("[[AdvancedFormat]]\n")
    assert "[[ED:participant_id]]" in text and "[[ED:timepoint:2]]" in text
    assert "[[ID:ccci_q01_post]]" in text and "[[Block:Climate Change Concept Inventory" in text
    assert "[[Question:MC:MultipleAnswer:Vertical]]\n[[ID:race_eth]]" in text
    assert "[[Question:MC:SingleAnswer:Horizontal]]\n[[ID:mslq_task_value_01_post]]" in text
    # every tag on its own line, and every question has an ID
    for line in text.splitlines():
        if "[[" in line and not line.startswith("[["):
            pytest.fail(f"tag inside text: {line}")
    assert text.count("[[Question:") == text.count("[[ID:")
    ids = re.findall(r"\[\[ID:([^\]]+)\]\]", text)
    assert len(ids) == len(set(ids))


def test_the_example_plan_builds(lib):
    plan = json.loads((EXAMPLES / "ice-cream-project.json").read_text())["module2_plan"]
    plan = P.normalize(plan, lib)
    for tp in plan["timepoints"] or [None]:
        survey = SV.build(lib, plan, tp)
        assert survey.questions
        SV.to_redcap(survey), SV.to_qualtrics(survey)
    assert "question(s)" in SV.summary(survey)


def test_unknown_timepoint(lib):
    with pytest.raises(ValueError):
        SV.build(lib, mixed_plan(), "fu")


def test_qualtrics_text_is_safe_and_codes_keep_their_values():
    survey = SV.Survey([
        SV.Question("q_zero", SV.SINGLE, "Line one\n\nline [[two]]", "Block [[A]]",
                    choices=[("0", "None"), ("4", "All"), (True, "Yes")], note="A note\nover lines"),
        SV.Question("q_text", SV.TEXT, "Why?", "Block [[A]]"),
        SV.Question("q_next", SV.TEXT, "And?", "Second block"),
    ])
    text = SV.to_qualtrics(survey)
    assert "[[Choice:0]]" in text and "[[Choice:4]]" in text  # numeric strings keep their codes
    assert "[[Choice:3]]" in text  # True is not a code: its position instead
    assert "[[two]]" not in text and "[[A]]" not in text  # brackets can't be read as tags
    assert "Line one line [ [two] ]<br><i>A note over lines</i>" in text  # one line, no blank line inside
    assert "[[PageBreak]]" not in text  # blocks already start new pages
    assert text.count("[[Block:") == 2


def test_qualtrics_helpers_handle_odd_input():
    assert SV._recode("--1", 3) == 3 and SV._recode("\u00b2", 4) == 4  # malformed or non-ASCII: position, no error
    assert SV._recode("-2", 1) == -2 and SV._recode(" 7 ", 1) == 7
    for text in ("[[[note]]]", "[[[[x]]]]", "a [[b]] c"):
        assert "[[" not in SV._qualtrics_text(text) and "]]" not in SV._qualtrics_text(text)
    survey = SV.Survey([SV.Question("tp", SV.HIDDEN, "Timepoint", "About you", default="1\n[[x]]")])
    assert "[[ED:tp:1 x]]" in SV.to_qualtrics(survey)  # the default is one line, with no brackets inside the tag
