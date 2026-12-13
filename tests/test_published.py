# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Module 7: from existing data (and its paper or report) to HuMeta metadata."""
from __future__ import annotations

import csv
import io
import json
import zipfile

import pytest

from oem import published as P
from oem.library import Library

HEADER = ["ID (leave blank if no survey)", "CN_1.Oneness", "CN_2.Community", "NR_3.Wildlife", "River", "Plants",
          "Outside Activities", "Age", "White/ Caucasian", "Asian/ Asian American", "Notes column"]
ROWS = [
    ["1", "1", "2", "1", "1", "0", "Hiking with my sister on weekends near the lake", "19", "1", "", ""],
    ["2", "3", "4", "2", "0", "1", "Running", "20", "", "1", ""],
    ["3", "2", "2", "4", "1", "1", "Reading outside, photography, and long walks", "22", "1", "", ""],
    ["4", "4", "1", "3", "0", "0", "Soccer and frisbee on the quad most days", "19", "1", "", ""],
    ["", "0.5", "0.25", "0.5", "0.5", "0.5", "", "", "0.75", "0.25", ""],  # a summary row: no ID
]
PAPER = """Drawings as measures. DOI: 10.1080/13504622.2026.2708244
Participants (n=341) ... determined exempt by the Institutional Review Board (IRB# x12-956e).
Table 1. 1. I often feel a sense of oneness with the natural world around me. .614
2. I think of the natural world as a community to which I belong. .605
10. I take notice of wildlife wherever I am. .535
Mayer, F. S., and C. M. Frantz. 2004. https://doi.org/10.1016/j.jenvp.2004.10.001."""


def table():
    buf = io.StringIO()
    csv.writer(buf).writerows([HEADER] + ROWS)
    return P.read_table("data.csv", buf.getvalue().encode())["data"]


@pytest.fixture(scope="module")
def lib():
    return Library.load()


def test_reads_csv_and_spots_summary_rows():
    df = table()
    people, summary = P.participant_rows(df)
    assert len(people) == 4 and summary == [4]


def test_column_kinds():
    kinds = {c.header: c.kind for c in P.profile_columns(table())}
    assert kinds["ID (leave blank if no survey)"] == "identifier"
    assert kinds["CN_1.Oneness"] == "likert" and kinds["River"] == "binary"
    assert kinds["Outside Activities"] == "text" and kinds["Age"] == "numeric"
    assert kinds["Notes column"] == "empty"


def test_paper_facts_and_items():
    facts = P.paper_facts(PAPER)
    assert facts["doi"] == "10.1080/13504622.2026.2708244" and facts["sample_size"] == 341
    assert facts["exempt"] and facts["irb"] == "x12-956e"
    assert "10.1016/j.jenvp.2004.10.001" in facts["dois"]
    items = P.candidate_items(PAPER)
    assert P.match_item("CN_1.Oneness", items).startswith("I often feel a sense of oneness")
    assert P.match_item("NR_3.Wildlife", items) == "I take notice of wildlife wherever I am."
    assert P.match_item("River", items) == ""


def test_suggestions(lib):
    rows = {r["original"]: r for r in P.suggest(table(), PAPER, lib)}
    assert rows["ID (leave blank if no survey)"]["name"] == "participant_id"
    assert rows["Age"]["name"] == "age_years" and rows["Age"]["sensitivity"] == "quasi_identifier"
    assert rows["White/ Caucasian"]["name"] == "race_eth_white"
    one = rows["CN_1.Oneness"]
    assert one["construct"] == "Scale items (CN)" and one["scale"] == "likert4"
    assert one["item_text"].startswith("I often feel")
    assert rows["NR_3.Wildlife"]["construct"] == "Scale items (NR)"
    assert rows["River"]["construct"] == rows["Plants"]["construct"]  # consecutive codes grouped
    assert rows["Outside Activities"]["sensitivity"] == "quasi_identifier"
    assert not rows["Notes column"]["include"]


def study():
    return {"title": "Drawings study data", "creators": [{"name": "Libarkin, Julie C."}], "year": 2025,
            "dataset_doi": "10.17613/nb9f6-4hy59", "paper_dois": ["10.1080/13504622.2026.2708244"],
            "description": "Drawings and a survey.", "keywords": ["drawings"], "fields": ["education"],
            "participant_roles": ["students"], "sample_size": 341, "human_subjects_review": "exempt",
            "scale_anchors": {"likert4": ["Strongly agree", "Agree", "Disagree", "Strongly disagree"]},
            "construct_definitions": {"Scale items (CN)": "Feeling part of nature."}}


def test_package(lib):
    rows = P.suggest(table(), PAPER, lib)
    for r in rows:
        if r["original"].startswith(("CN_", "NR_")):
            r["construct"], r["source"] = "Environmental connectedness", "Connectedness to Nature Scale"
    files = P.build_package(rows, study(), lib)
    assert {"humeta.json", "variable-plan.json", "codebook.csv", "ddi-codebook.xml", "datacite.json", "datacite.xml",
            "crosswalk.csv", "data-dictionary.csv", "README.md"} <= set(files)
    dictionary = list(csv.DictReader(io.StringIO(files["data-dictionary.csv"].decode())))
    names = [d["humeta_variable"] for d in dictionary]
    assert "participant_id" in names and "race_eth_white" in names and "race_eth_aian" not in names
    oneness = next(d for d in dictionary if d["original_header"] == "CN_1.Oneness")
    assert "1 = Strongly agree" in oneness["values"] and oneness["item_wording"].startswith("I often feel")
    assert "Original column B" in oneness["notes"]
    assert "<var " in files["ddi-codebook.xml"].decode()
    record = json.loads(files["humeta.json"])
    assert record["resource"]["identifier"]["value"] == "10.17613/nb9f6-4hy59"
    assert "indirect_identifiers" in record["study"]["ethics"]["sensitivity_flags"]
    assert any(c["label"] == "Environmental connectedness" for c in record["study"]["constructs"])
    with zipfile.ZipFile(io.BytesIO(P.zip_package(files))) as z:
        assert "README.md" in z.namelist()


def test_problems_stop_the_package(lib):
    rows = P.suggest(table(), "", lib)
    rows[1]["name"] = "1bad name"
    with pytest.raises(ValueError, match="name"):
        P.build_package(rows, {"title": "", "creators": []}, lib)


def test_library_additions(lib):
    rows = P.suggest(table(), PAPER, lib)
    for r in rows:
        if r["original"].startswith(("CN_", "NR_")):
            r["construct"], r["source"] = "Environmental connectedness", "Connectedness to Nature Scale"
    rec = P.library_additions(rows, study(), lib)
    assert rec["recommendation"] == "additions" and not P.additions_problems(rec)
    inst = rec["instruments"][0]
    assert inst["name"] == "Connectedness to Nature Scale" and len(inst["items"]) == 3
    assert any(c["label"] == "Environmental connectedness" for c in rec["constructs"])
    assert rec["scales"] == [{"id": "likert4", "points": ["Strongly agree", "Agree", "Disagree", "Strongly disagree"]}]
    assert "Hiking" not in json.dumps(rec)  # metadata only: no data values


def test_start_here_says_what_to_do(lib):
    rows = P.suggest(table(), PAPER, lib)
    for r in rows:
        if r["original"].startswith("CN_"):
            r["construct"] = "Environmental connectedness"
    s = study()
    s["shared_constructs"] = {"Environmental connectedness": next(iter(lib.constructs))}
    files = P.build_package(rows, s, lib)
    guide = files["START-HERE.md"].decode()
    assert "New version" in guide and "10.1080/13504622.2026.2708244" in guide
    assert f"humeta:construct:{next(iter(lib.constructs))}" in guide
    assert "START-HERE" not in files["README.md"].decode()


def test_group_names_match_library_constructs(lib):
    assert P.match_construct("Belonging", lib) == "sense_of_belonging"
    assert P.match_construct("Sense of belonging scale", lib) == "sense_of_belonging"
    assert P.match_construct("Scale items (CN)", lib) is None
    assert P.match_instrument(["Sense of Belonging to Math Scale"], lib) == "math-sense-of-belonging"
    assert P.match_instrument(["My own survey"], lib) is None
    assert P.instrument_choices("sense_of_belonging", lib)[0] in {
        i["id"] for i in lib.instruments_for_constructs(["sense_of_belonging"])}


def test_two_studies_with_different_instruments_connect_through_the_construct(lib):
    """Study A links a Library instrument; study B uses its own items. Both carry the construct keyword."""
    from oem import datasets
    keywords = []
    for instrument in ("math-sense-of-belonging", None):
        rows = P.suggest(table(), PAPER, lib)
        for r in rows:
            if r["original"].startswith(("CN_", "NR_")):
                r["construct"] = "Belonging"
        s = study()
        s["shared_constructs"] = {"Belonging": "sense_of_belonging"}
        if instrument:
            s["shared_instruments"] = {"Belonging": instrument}
        files = P.build_package(rows, s, lib)
        keywords.append(datasets.linking_keywords(json.loads(files["humeta.json"])))
        if instrument:
            assert "humeta:instrument:math-sense-of-belonging" in files["START-HERE.md"].decode()
            assert not P.library_additions(rows, s, lib)["instruments"]  # already in the Library
    assert "humeta:construct:sense_of_belonging" in keywords[0] and "humeta:construct:sense_of_belonging" in keywords[1]
    assert "humeta:instrument:math-sense-of-belonging" in keywords[0]
    assert not any(k.startswith("humeta:instrument:") for k in keywords[1])
