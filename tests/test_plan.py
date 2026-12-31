import json

import pytest

from oem import naming
from oem import plan as P
from oem import profile
from oem.library import Library


@pytest.fixture(scope="module")
def lib():
    return Library.load()


def sdt_plan(lib):
    plan = P.empty_plan()
    plan["frameworks"] = ["sdt"]
    plan["constructs"] = P.framework_constructs(lib, ["sdt"]) + [
        {"id": "own.curiosity", "label": "Curiosity", "framework_id": None, "shared_construct_id": None, "definition": ""}]
    plan["relationships"] = P.default_relationships(lib, ["sdt"], {c["id"] for c in plan["constructs"]})
    plan["measures"] = [P.as_measure(c) for c in P.candidate_measures(lib, plan["constructs"])] + [
        {"construct": "sdt.autonomy", "kind": "question", "text": "I can choose how I learn.", "scale_id": "agree5"},
        {"construct": "own.curiosity", "kind": "code", "label": "Asks a question", "text": "Asks an unprompted question."},
    ]
    return P.normalize(plan)


def test_frameworks_supply_constructs_linked_to_shared_constructs(lib):
    constructs = {c["id"]: c for c in P.framework_constructs(lib, ["tpb", "sdt"])}
    assert constructs["tpb.subjective_norms"]["shared_construct_id"] == "subjective_norm"
    assert constructs["sdt.competence"]["shared_construct_id"] == "self_efficacy"
    assert {f["kind"] for f in lib.frameworks.values()} == {"theory", "lens", "own", "exploratory"}


def test_default_relationships_follow_the_theory_and_drop_removed_constructs(lib):
    kept = {c["id"] for c in P.framework_constructs(lib, ["tpb"])} - {"tpb.behavior"}
    rels = P.default_relationships(lib, ["tpb"], kept)
    assert {"from": "tpb.subjective_norms", "to": "tpb.behavioral_intention",
            "relationship": "Supports intention", "hypothesis": ""} in rels
    assert all("tpb.behavior" not in (r["from"], r["to"]) for r in rels)


def test_candidates_show_what_each_part_measures_and_mapping_status(lib):
    rows = P.candidate_measures(lib, P.framework_constructs(lib, ["sdt"]))
    mslq = next(r for r in rows if r["instrument_id"] == "mslq")
    assert mslq["construct"] == "sdt.competence" and mslq["dimension_id"] == "self-efficacy"
    assert mslq["measures"] == ["Self Efficacy"] and mslq["mapping_status"] == "provisional"
    assert set(P.as_measure(mslq)) == set(P.MEASURE_KEYS)


def test_climate_inventory_measures_climate_change_conceptual_understanding(lib):
    construct = {"id": "own.climate", "label": "Climate understanding", "framework_id": None,
                 "shared_construct_id": "climate_change_conceptual_understanding", "definition": ""}
    rows = P.candidate_measures(lib, [construct])
    assert [r["instrument_id"] for r in rows] == ["climate-change-concept-inventory"]
    assert lib.constructs["climate_change_conceptual_understanding"]["broader"] == "conceptual_understanding"


def test_codebook_from_framework_to_variables(lib):
    plan = sdt_plan(lib)
    plan["standard_variables"] = ["participant_id"]
    plan["timepoints"] = ["pre", "post"]
    assert P.problems(lib, plan) == []
    book = P.build_codebook(lib, plan)
    names = book.names()
    assert names[0] == "participant_id"
    assert {"mslq_self_efficacy_pre", "mslq_self_efficacy_post", "autonomy_01_pre", "code_asks_a_question_post"} <= set(names)
    assert all(naming.is_valid(n) for n in names) and len(names) == len(set(names))
    by_name = {v.name: v for v in book.variables}
    assert by_name["autonomy_01_pre"].question == "I can choose how I learn." and by_name["autonomy_01_pre"].scale_id == "agree5"
    assert "Measures construct: Curiosity" in by_name["code_asks_a_question_pre"].notes


def test_alignment_table(lib):
    rows = P.alignment(lib, sdt_plan(lib))
    competence = [r for r in rows if r["Construct"] == "Competence"]
    assert competence and all(r["Shared construct"] == "Self Efficacy" for r in competence)
    assert any(r["Mapping status"].startswith("Provisional") for r in competence)
    assert next(r for r in rows if r["Construct"] == "Curiosity")["Mapping status"] == "Researcher-defined"


def test_instruments_with_item_files_expand_to_items(lib):
    plan = P.empty_plan()
    plan["constructs"] = [{"id": "own.understanding", "label": "Understanding", "framework_id": None,
                           "shared_construct_id": "conceptual_understanding", "definition": ""}]
    plan["measures"] = [P.as_measure(c) for c in P.candidate_measures(lib, plan["constructs"])]
    names = P.build_codebook(lib, plan).names()
    assert any(n.startswith("gci_q") for n in names)


def test_manifest_and_constructs_for_later_modules(lib):
    plan = sdt_plan(lib)
    rows = {r["Variable_Label"]: r for r in P.manifest(lib, plan)}
    assert set(P.MANIFEST_FIELDS) <= set(rows["Competence"])
    assert rows["Competence"]["Framework_Source"] == "Self-Determination Theory (SDT)"
    assert rows["Curiosity"]["Framework_Source"] == "Researcher-defined"
    assert P.shared_construct_ids(plan) == ["self_efficacy", "sense_of_belonging", "interest"]
    assert profile.suggest_constructs(lib, plan) == ["self_efficacy", "sense_of_belonging", "interest"]
    linked = {c["construct_id"]: c for c in P.profile_constructs(plan) if c.get("construct_id")}
    assert linked["self_efficacy"]["instrument_id"] in {"class", "mslq"}


def test_saving_the_plan_carries_constructs_into_the_profile(lib):
    plan = sdt_plan(lib)
    existing = [{"construct_id": "interest", "instrument_id": None, "version_id": None, "dimension_id": None},
                {"construct_id": "kept_from_module_3", "instrument_id": None, "version_id": None, "dimension_id": None}]
    merged, added = P.merge_profile_constructs(existing, plan)
    assert [c.get("construct_id") for c in merged[:2]] == ["interest", "kept_from_module_3"]  # nothing removed, order kept
    # Every plan construct arrives, linked or not: Autonomy (SDT, unlinked) and Curiosity (own) by name.
    by_name = {profile.construct_name(lib, c): c for c in merged}
    assert {"Autonomy", "Competence", "Relatedness", "Curiosity"} <= set(by_name)
    assert by_name["Autonomy"].get("construct_id") is None and by_name["Autonomy"]["framework_id"] == "sdt"
    assert by_name["Competence"]["construct_id"] == "self_efficacy" and by_name["Competence"]["framework_id"] == "sdt"
    assert merged[0]["framework_id"] == "sdt"  # details from the plan fill in a construct already listed
    assert added == len(merged) - 2
    assert "framework_id" not in existing[0]  # the caller's list is not changed
    again, added_again = P.merge_profile_constructs(merged, plan)
    assert again == merged and added_again == 0
    record = profile.empty_record(profile.load())
    record["study"]["constructs"] = merged
    assert not [i for i in profile.validate(record, lib) if i.element == "study.constructs" and i.severity == "error"]


def test_problems_are_reported(lib):
    plan = sdt_plan(lib)
    plan["measures"].append({"construct": "nope", "kind": "question", "text": "x", "name": "Bad Name"})
    plan["relationships"].append({"from": "sdt.autonomy", "to": "nowhere", "relationship": ""})
    issues = " ".join(P.problems(lib, plan))
    assert "choose one of the plan's constructs" in issues and "Bad Name" in issues and "both ends" in issues


def test_diagram_and_summary(lib):
    plan = sdt_plan(lib)
    dot = P.diagram_dot(lib, plan)
    assert dot.startswith("digraph") and '"sdt.autonomy" -> "sdt.intrinsic_motivation"' in dot
    shared = P.summary(lib, plan)
    assert shared["selected_theories"] == ["Self-Determination Theory (SDT)"]
    assert "I can choose how I learn." not in json.dumps(shared)  # item text is never published


def test_older_plans_are_migrated(lib):
    v1 = {"schema_version": 1, "selected_theories": ["Theory of Planned Behavior (TPB)"],
          "variables": [{"Variable_ID": "x", "Concept_Construct": "Subjective Norms"}],
          "custom_variables": [{"Concept_Construct": "Curiosity", "Item_Text": "I like asking questions."}]}
    plan = P.normalize(v1, lib)
    assert plan["schema_version"] == P.PLAN_VERSION and plan["frameworks"] == ["tpb"]
    assert {c["id"] for c in plan["constructs"]} == {"tpb.subjective_norms", "own.curiosity"}
    assert plan["measures"][0]["text"] == "I like asking questions."
    v2 = {"schema_version": 2, "frameworks": ["sdt"], "behavior": "x",
          "concepts": [{"id": "sdt.competence", "label": "Competence", "framework_id": "sdt", "construct_id": "self_efficacy"}],
          "measures": [{"concept_id": "sdt.competence", "kind": "instrument", "instrument_id": "mslq",
                        "dimension_id": "self-efficacy"}]}
    plan = P.normalize(v2, lib)
    assert plan["constructs"][0]["shared_construct_id"] == "self_efficacy"
    assert plan["measures"][0]["construct"] == "sdt.competence" and "behavior" not in plan
    assert P.problems(lib, plan) == []


def test_browse_frameworks_filters_and_search():
    from oem.library import Library
    lib = Library.load()
    every = P.browse_frameworks(lib)
    assert len(every) == len(lib.frameworks)
    assert [lib.frameworks[f]["kind"] for f in every][-2:] == ["own", "exploratory"]  # always offered, last
    humanities = P.browse_frameworks(lib, field="humanities", kind="lens")
    assert "narratology" in humanities and "tpb" not in humanities and "own_framework" in humanities
    assert "civic_voluntarism" in P.browse_frameworks(lib, discipline="anzsrc_4408")
    assert P.browse_frameworks(lib, query="Sweller")[0] == "cognitive_load"  # author names are searchable
    assert "community_of_inquiry" in P.browse_frameworks(lib, query="teaching presence")  # and construct names


def test_every_draft_framework_names_a_source_and_disciplines():
    from oem.library import Library
    for fw in Library.load().frameworks.values():
        if fw.get("status") == "draft":
            assert fw.get("citation") and fw.get("disciplines"), fw["id"]
            assert fw["kind"] == "lens" or fw["constructs"], fw["id"]  # paths are optional (e.g., TDF lists domains)


def test_discipline_filter_understands_anzsrc_divisions():
    from oem.library import Library
    lib = Library.load()
    assert P.discipline_matches("anzsrc_4410", "anzsrc_44") and P.discipline_matches("anzsrc_44", "anzsrc_4410")
    assert not P.discipline_matches("anzsrc_4410", "anzsrc_4408") and not P.discipline_matches("sociology", "anzsrc_44")
    whole = set(P.browse_frameworks(lib, discipline="anzsrc_44"))  # Human society (all)
    assert set(P.browse_frameworks(lib, discipline="anzsrc_4410")) <= whole and "civic_voluntarism" in whole


def test_constructs_without_a_measure_still_reach_the_profile(lib):
    plan = sdt_plan(lib)
    plan["constructs"].append(P.shared_list_construct(lib, "self_efficacy") | {"id": "own.x", "label": "X"})
    plan["constructs"].append(P.shared_list_construct(lib, "interest"))
    assert P.is_shared_list_construct(lib, plan["constructs"][-1])
    assert not P.is_shared_list_construct(lib, plan["constructs"][-2])  # renamed: stays an own construct
    plan["measures"] = []  # measures skipped
    linked = [c.get("construct_id") for c in P.profile_constructs(plan)]
    assert "self_efficacy" in linked and "interest" in linked
    assert "X" in [c.get("label") for c in P.profile_constructs(plan)]  # renamed: kept by its own name too
    assert all(c["instrument_id"] is None for c in P.profile_constructs(plan))


def test_variables_are_suggested_from_the_study_profile(lib):
    from oem import profile
    record = profile.empty_record(profile.load(), modules=("education",))
    assert "participant_id" not in P.suggest_variables(lib, record)
    record["study"]["population"]["human_participants"] = "direct"
    record["education"]["education_levels"] = ["bachelors"]
    record["study"]["ethics"]["consent_for_sharing"] = "broad_sharing"
    record["study"]["evidence"]["study_designs"] = ["pre_post"]
    suggested = P.suggest_variables(lib, record)
    assert {"participant_id", "age_years", "race_eth", "course_level", "consent_share", "timepoint"} <= set(suggested)
    assert "postsecondary" in suggested["course_level"]
    assert P.suggest_timepoints(record) == ["pre", "post"]
    assert P.suggest_variables(lib, None) == {} and P.suggest_timepoints(None) == []


def test_linked_variables_are_suggested_for_college_students(lib):
    from oem import profile
    record = profile.empty_record(profile.load(), modules=("education",))
    record["study"]["population"]["human_participants"] = "direct"
    record["education"]["education_levels"] = ["bachelors"]
    suggested = P.suggest_variables(lib, record)
    assert {"gender_identity", "class_standing", "first_gen", "major_cip"} <= set(suggested)
    record["education"]["education_levels"] = ["primary"]
    assert "major_cip" not in P.suggest_variables(lib, record)
    for name in ("gender_identity", "first_gen", "class_standing", "major_cip"):
        spec = lib.standard_variables[name]
        assert spec["icpsr_term"]["url"].startswith("https://www.icpsr.umich.edu/web/ICPSR/thesaurus/10001/terms/")
        assert "question" not in spec and "options" not in spec  # linked: wording lives at the source


def test_variables_from_icpsr_go_into_the_codebook(lib):
    url = "https://www.icpsr.umich.edu/web/RCMD/studies/7517/datasets/1/variables/V21?q=x"
    assert P.icpsr_variable(url) == {"study": "7517", "dataset": "1", "variable": "V21",
                                     "url": "https://www.icpsr.umich.edu/web/ICPSR/studies/7517/datasets/1/variables/V21"}
    assert P.icpsr_variable("https://example.org/V21") is None
    plan = P.empty_plan()
    plan["external_variables"] = [P.external_variable("eye_rule", "Eye for an eye is a good rule", url, "Is it?")]
    plan["timepoints"] = ["pre", "post"]  # ICPSR variables are not repeated per timepoint
    assert P.problems(lib, plan) == []
    book = P.build_codebook(lib, plan)
    (v,) = book.variables
    assert v.name == "eye_rule" and v.question == "Is it?"
    assert "ICPSR study 7517, variable V21" in v.notes and "/studies/7517/datasets/1/variables/V21" in v.notes
    assert P.normalize(plan)["external_variables"] == plan["external_variables"]  # survives save and reopen
    plan["external_variables"].append(P.external_variable("Bad Name", "x", "https://example.org"))
    issues = " ".join(P.problems(lib, plan))
    assert "Bad Name" in issues and "address of the variable's page at ICPSR" in issues


def test_shared_constructs_keep_matching_under_their_official_names(lib):
    """Shared constructs are named by ERIC, ICPSR or first use; plans saved under a former name still match."""
    named = lib.constructs["self_efficacy"]
    assert named["label"] == "Self Efficacy" and named["naming"]["authority"] == "eric"
    assert "Self-efficacy" in named["synonyms"]  # the former label
    old_plan_pick = {"id": "own.self_efficacy", "label": "Self-efficacy", "framework_id": None,
                     "shared_construct_id": "self_efficacy", "definition": ""}
    assert P.is_shared_list_construct(lib, old_plan_pick)
    assert lib.constructs["mindset"]["label"] == "Implicit theories of intelligence"
    assert lib.constructs["mindset"]["naming"]["doi"] == "10.1037/0033-295X.95.2.256"
    assert all(c.get("naming") for c in lib.constructs.values())


def test_theory_relationships_are_included_automatically(lib):
    plan = P.empty_plan()
    plan["frameworks"] = ["sct"]
    plan["constructs"] = P.framework_constructs(lib, ["sct"])
    expected = P.default_relationships(lib, ["sct"], {c["id"] for c in plan["constructs"]})
    assert expected
    # Just chose the theory: every expected relationship is new, so it is added without asking.
    assert P.missing_theory_relationships(lib, plan, set())["new"] == expected
    # Later the researcher deletes one: it is offered back, not re-added.
    plan["relationships"] = expected[1:]
    missing = P.missing_theory_relationships(lib, plan, {c["id"] for c in plan["constructs"]})
    assert missing == {"new": [], "removed": expected[:1]}


def test_diagram_layout_and_arrows(lib):
    plan = P.empty_plan()
    plan["frameworks"] = ["sct"]
    plan["constructs"] = P.framework_constructs(lib, ["sct"])
    plan["relationships"] = P.default_relationships(lib, ["sct"], {c["id"] for c in plan["constructs"]})
    places = P.default_positions(plan)
    assert set(places) == {c["id"] for c in plan["constructs"]}
    se, bf = "sct.self_efficacy", "sct.behavioral_factors"
    assert places[se][0] < places[bf][0]  # cause to the left of its outcome
    plan["relationships"][0]["relationship"] = "shapes"
    first = (plan["relationships"][0]["from"], plan["relationships"][0]["to"])
    edges = [first, (se, "sct.outcome_expectations"), (se, se), (se, "sct.outcome_expectations")]
    rels = P.relationships_from_edges(plan["relationships"], edges)
    assert [(r["from"], r["to"]) for r in rels] == edges[:2]  # deleted arrows dropped, loops and repeats ignored
    assert rels[0]["relationship"] == "shapes" and rels[1]["relationship"] == ""  # wording kept; new arrow blank
    plan["positions"] = {se: [10.0, 20.0]}
    assert P.normalize(plan)["positions"] == {se: [10.0, 20.0]}  # survives save and reopen


def test_two_way_relationships_are_one_arrow(lib):
    plan = P.empty_plan()
    plan["frameworks"] = ["sct"]
    plan["constructs"] = P.framework_constructs(lib, ["sct"])
    plan["relationships"] = P.default_relationships(lib, ["sct"], {c["id"] for c in plan["constructs"]})
    arrows = P.diagram_arrows(plan)
    two_way = [a for a in arrows if a["both"]]
    assert len(two_way) == 1 and len(arrows) == len(plan["relationships"]) - 1  # personal <-> behavioral
    assert two_way[0]["label"] == "Reciprocal influence"  # same wording both ways: shown once
    # Round trip: the drawn arrows give back every relationship, both directions included.
    edges = P.edges_from_diagram([(a["id"], a["source"], a["target"]) for a in arrows])
    assert sorted(edges) == sorted((r["from"], r["to"]) for r in plan["relationships"])
    # Deleting the two-way arrow removes both directions.
    kept = [(a["id"], a["source"], a["target"]) for a in arrows if not a["both"]]
    assert len(P.edges_from_diagram(kept)) == len(plan["relationships"]) - 2
    plan["relationships"][2]["relationship"] = "Shapes"  # different wording each way: both shown
    assert " / " in [a for a in P.diagram_arrows(plan) if a["both"]][0]["label"]
    places = P.default_positions(plan)
    assert len({tuple(xy) for xy in places.values()}) == len(places)  # no two boxes start in the same place


def test_diagram_area_fits_every_box(lib):
    plan = P.empty_plan()
    plan["frameworks"] = ["sct"]
    plan["constructs"] = P.framework_constructs(lib, ["sct"])
    plan["relationships"] = P.default_relationships(lib, ["sct"], {c["id"] for c in plan["constructs"]})
    places = P.default_positions(plan)
    ys = [y for _, y in places.values()]
    assert P.diagram_height(places) >= max(ys) - min(ys) + 60  # tallest column fits, box included
    assert P.diagram_height({}) == 420 and P.diagram_height({"a": [0, 0], "b": [0, 5000]}) == 900


def test_long_names_leave_room_for_the_timepoint(lib):
    plan = P.empty_plan()
    plan["constructs"] = [{"id": "own.c", "label": "Curiosity", "framework_id": None, "shared_construct_id": None,
                           "definition": ""}]
    plan["measures"] = [{"construct": "own.c", "kind": "published", "label": "Curiosity and Exploration Inventory",
                         "doi": "10.1037/a0016615"}]
    plan["timepoints"] = ["pre", "post"]
    names = P.build_codebook(lib, P.normalize(plan, lib)).names()
    assert names == ["curiosity_and_exploration_sc_pre", "curiosity_and_exploration_s_post"]
    assert all(naming.is_valid(n) for n in names)
