# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The variable plan built in Module 2 (Theory and Measures).

A plan runs from theory to data, and each step builds on the one before:

1. ``frameworks``: theories, lenses, the researcher's own framework, or an
   exploratory approach (ids from ``library/frameworks.json``).
2. ``constructs``: what the framework says matters. A theory's constructs are
   copied in, and the researcher can add their own. A plan construct may link
   to the shared construct vocabulary (``library/constructs.json``) through
   ``shared_construct_id``.
3. ``measures``: how each construct is measured or coded. There are three kinds:

   * ``instrument``: a library instrument, optionally one version or subscale
   * ``question``: a researcher-written item
   * ``code``: a code in a coding scheme, for texts, images, media, or interviews

4. ``relationships``: expected links between constructs. They start from the
   framework's paths and the researcher can edit them; the diagram is drawn
   from them.

The researcher decides whether an instrument fits a construct as they define
it. :func:`candidate_measures` only lists library instruments whose recorded
construct mapping matches, together with that mapping's review status.
Mappings are provisional until the HuMeta governance committee approves them.

From a plan you can build a :class:`oem.codebook.Codebook`, the variable
matrix that Module 5 reads, the constructs that Module 3 uses, and a diagram.
Nothing here imports Streamlit.
"""

from __future__ import annotations

import copy
import re
from typing import Any

from oem import codebook, metacode, naming
from oem.library import Library

PLAN_VERSION = 3
MEASURE_KINDS = {
    "instrument": "Library instrument",
    "published": "Published instrument not in the library",
    "question": "Researcher-written question",
    "code": "Code in a coding scheme",
}
DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$")
FRAMEWORK_KINDS = {
    "theory": "Theories",
    "lens": "Theoretical lenses and perspectives",
    "own": "Your own framework",
    "exploratory": "No framework in advance",
}
MAPPING_STATUS = {
    "provisional": "Provisional (not yet reviewed by the governance committee)",
    "approved": "Approved by the governance committee",
}
OWN_PREFIX = "own"
# Variables taken from ICPSR's Social Science Variables Database (DDI-documented variables from ICPSR studies).
ICPSR_VARIABLE_SEARCH = "https://www.icpsr.umich.edu/web/ICPSR/search/variables"
ICPSR_VARIABLE_PAGE = re.compile(
    r"^https?://(?:www\.)?icpsr\.umich\.edu/web/[A-Za-z]+/studies/(\d+)/datasets/(\d+)/variables/([^/?#\s]+)")
EXTERNAL_TYPES = {"categorical": "Categorical", "numeric": "Numeric", "text": "Text"}
MANIFEST_FIELDS = ("Variable_ID", "Variable_Label", "Framework_Source", "Construct", "Measure", "Items")


# --------------------------------------------------------------------- plans
def empty_plan() -> dict:
    return {
        "schema_version": PLAN_VERSION,
        "frameworks": [],
        "framework_description": "",
        "constructs": [],
        "measures": [],
        "relationships": [],
        "standard_variables": [],
        "timepoints": [],
        "external_variables": [],
        "positions": {},  # construct id -> [x, y] on the Step 5 diagram, as the researcher arranged it
        "narrative": "",
    }


def normalize(plan: dict | None, lib: Library | None = None) -> dict:
    """Return a current-version plan, migrating an older plan if needed."""
    if not plan:
        return empty_plan()
    version = plan.get("schema_version", 1)
    if version < 2:
        return migrate_v1(plan, lib or Library.load())
    if version == 2:
        plan = migrate_v2(plan)
    out = empty_plan()
    out.update(copy.deepcopy({k: v for k, v in plan.items() if k in out}))
    out["schema_version"] = PLAN_VERSION
    return out


def icpsr_variable(url: str | None) -> dict | None:
    """Study, dataset and variable from an ICPSR variable page address (None if it isn't one)."""
    match = ICPSR_VARIABLE_PAGE.match((url or "").strip())
    if not match:
        return None
    study, dataset, variable = match.groups()
    return {"study": study, "dataset": dataset, "variable": variable,
            "url": f"https://www.icpsr.umich.edu/web/ICPSR/studies/{study}/datasets/{dataset}/variables/{variable}"}


def external_variable(name: str, label: str, url: str, question: str = "", data_type: str = "categorical") -> dict:
    """A plan variable taken from an ICPSR study, linked to its ICPSR variable page."""
    found = icpsr_variable(url) or {}
    return {"name": name.strip(), "label": label.strip(), "question": question.strip(),
            "data_type": data_type if data_type in EXTERNAL_TYPES else "categorical",
            "source": "ICPSR", "source_url": found.get("url") or url.strip(),
            "study": found.get("study"), "variable": found.get("variable")}


def construct_key(framework_id: str | None, label_or_id: str) -> str:
    """Plan-wide construct key: '<framework>.<construct>' or 'own.<slug>'."""
    local = re.sub(r"[^a-z0-9]+", "_", str(label_or_id).lower()).strip("_") or "construct"
    return f"{framework_id or OWN_PREFIX}.{local}"


FRAMEWORK_KIND_ORDER = ("theory", "lens", "own", "exploratory")


def discipline_matches(tag: str, wanted: str) -> bool:
    """A framework's discipline tag matches a chosen discipline when they are the same ANZSRC term, or one is the
    division the other belongs to (e.g. 'Human society (all)' and 'Sociology')."""
    if tag == wanted:
        return True
    a, b = tag.removeprefix("anzsrc_"), wanted.removeprefix("anzsrc_")
    return tag.startswith("anzsrc_") and wanted.startswith("anzsrc_") and (a.startswith(b) or b.startswith(a))


def browse_frameworks(lib: Library, field: str | None = None, kind: str | None = None, discipline: str | None = None,
                      query: str = "") -> list[str]:
    """Framework ids matching the filters (any filter left as None or "" is ignored), theories first.

    The search matches the name, description, citation (so authors' names work), and construct names.
    'My own framework' and 'Exploratory' are kept whatever the filters, because they suit every study.
    """
    words = [w for w in re.split(r"\s+", (query or "").lower()) if w]
    out = []
    for fid, fw in lib.frameworks.items():
        always = fw["kind"] in ("own", "exploratory")
        if not always:
            if field and field not in fw.get("fields", []):
                continue
            if kind and fw["kind"] != kind:
                continue
            if discipline and not any(discipline_matches(d, discipline) for d in fw.get("disciplines", [])):
                continue
            if words:
                text = " ".join([fw["label"], fw.get("description", ""), fw.get("citation", "")]
                                + [c["label"] for c in fw.get("constructs", [])]).lower()
                if not all(w in text for w in words):
                    continue
        out.append(fid)
    return sorted(out, key=lambda fid: (FRAMEWORK_KIND_ORDER.index(lib.frameworks[fid]["kind"]),
                                        lib.frameworks[fid]["label"].lower()))


def framework_constructs(lib: Library, framework_ids: list[str]) -> list[dict]:
    """Constructs supplied by the chosen frameworks, in framework order."""
    constructs = []
    for fid in framework_ids:
        for c in lib.frameworks.get(fid, {}).get("constructs", []):
            constructs.append({
                "id": construct_key(fid, c["id"]),
                "label": c["label"],
                "framework_id": fid,
                "shared_construct_id": c.get("shared_construct_id"),
                "definition": c.get("definition", ""),
            })
    return constructs


def shared_list_construct(lib: Library, shared_id: str) -> dict:
    """A plan construct taken straight from the shared construct list (no theory needed)."""
    shared = lib.constructs[shared_id]
    return {"id": construct_key(None, shared["label"]), "label": shared["label"], "framework_id": None,
            "shared_construct_id": shared_id, "definition": shared.get("definition", "")}


def is_shared_list_construct(lib: Library, construct: dict) -> bool:
    """True for a construct added from the shared list as is (not renamed or redefined).

    A plan saved before a shared construct got its official name still counts: its
    label is one of the construct's synonyms.
    """
    from oem.profile import names_shared_construct
    sid = construct.get("shared_construct_id")
    return not construct.get("framework_id") and names_shared_construct(lib, construct.get("label") or "", sid)


# Study designs with more than one measurement occasion, and the timepoints they usually need.
REPEATED_DESIGNS = {"pre_post": ["pre", "post"], "quasi_experimental": ["pre", "post"],
                    "randomized_experiment": ["pre", "post"], "longitudinal": ["t1", "t2"], "time_series": ["t1", "t2"]}
POSTSECONDARY_LEVELS = {"short_cycle_tertiary", "bachelors", "masters", "doctoral", "postsecondary_non_tertiary"}


def suggest_variables(lib: Library, record: dict | None) -> dict[str, str]:
    """Standard variables suggested by the study profile (Module 1): name -> why it is suggested.

    Suggestions only: nothing is added to the plan until the researcher ticks it.
    """
    if not record:
        return {}
    study = record.get("study") or {}
    participants = (study.get("population") or {}).get("human_participants")
    levels = set((record.get("education") or {}).get("education_levels") or [])
    sharing = (study.get("ethics") or {}).get("consent_for_sharing")
    designs = set((study.get("evidence") or {}).get("study_designs") or [])
    out: dict[str, str] = {}
    if participants in ("direct", "indirect"):
        out["participant_id"] = "People take part in your study: give each person a random study ID."
    if participants == "direct":
        out["age_years"] = "A common demographic for studies where people take part."
        out["race_eth"] = ("A common demographic, with the US federal categories (OMB SPD 15, 2024) so studies can be "
                           "compared. Outside the US, add your country's own question as a study variable.")
    if participants == "direct":
        out["gender_identity"] = "A common demographic for studies where people take part."
    if levels:
        out["course_level"] = ("Your study is in postsecondary education." if levels & POSTSECONDARY_LEVELS
                               else "Your study is in an education setting.")
    if participants == "direct" and levels & POSTSECONDARY_LEVELS:
        out["class_standing"] = "Common for college students: their year in college."
        out["first_gen"] = "Common for college students, especially in equity and retention research."
        out["major_cip"] = "Common for college students, recorded as a US CIP code (NCES) so majors match across studies."
    if participants in ("direct", "indirect") and sharing in ("broad_sharing", "restricted_sharing", "not_addressed"):
        out["consent_share"] = "Records who agreed to data sharing, so only they go into a shared dataset."
    if designs & set(REPEATED_DESIGNS):
        out["timepoint"] = "Your design measures more than once; use this if your data have one row per timepoint."
    return {name: why for name, why in out.items() if name in lib.standard_variables}


def suggest_timepoints(record: dict | None) -> list[str]:
    """Timepoints suggested by the study design (Module 1), e.g. pre and post for a pre-post design."""
    designs = ((record or {}).get("study") or {}).get("evidence", {}).get("study_designs") or []
    for design in designs:
        if design in REPEATED_DESIGNS:
            return list(REPEATED_DESIGNS[design])
    return []


def default_positions(plan: dict, column: int = 340, row: int = 150) -> dict[str, list[float]]:
    """Starting places for the diagram: causes on the left, outcomes to the right.

    Each construct's column is the length of the longest chain of relationships
    leading to it (cycles are cut), so arrows mostly point right. Every other
    column is shifted down half a row, so arrows between neighbouring columns are
    not level with each other and their labels do not sit on top of one another.
    """
    keys = [c["id"] for c in plan["constructs"]]
    into: dict[str, set[str]] = {k: set() for k in keys}
    for r in plan["relationships"]:
        if r["from"] in into and r["to"] in into and r["from"] != r["to"]:
            into[r["to"]].add(r["from"])
    depth: dict[str, int] = {}

    def level(k: str, seen: frozenset) -> int:
        if k not in depth:
            parents = [p for p in into[k] if p not in seen]
            depth[k] = 1 + max((level(p, seen | {k}) for p in parents), default=-1)
        return depth[k]

    rows: dict[int, int] = {}
    out: dict[str, list[float]] = {}
    for k in keys:
        col = level(k, frozenset())
        out[k] = [float(col * column), float(rows.get(col, 0) * row + (col % 2) * row / 2)]
        rows[col] = rows.get(col, 0) + 1
    return out


def diagram_height(positions: dict, box: int = 60, margin: int = 160, low: int = 420, high: int = 900) -> int:
    """Height (pixels) of the Step 5 diagram area, so every box fits without scrolling or zooming."""
    ys = [xy[1] for xy in positions.values()]
    if not ys:
        return low
    return int(max(low, min(high, max(ys) - min(ys) + box + margin)))


TWO_WAY = "<->"


def diagram_arrows(plan: dict) -> list[dict]:
    """The arrows to draw: one per relationship, except that a two-way relationship
    (A to B and B to A) is one arrow with heads at both ends and one label, so the
    two arrows and their labels are not drawn on top of each other."""
    by_pair = {(r["from"], r["to"]): (r.get("relationship") or "").strip() for r in plan["relationships"]
               if r["from"] != r["to"]}
    out, done = [], set()
    for (a, b), label in by_pair.items():
        if (a, b) in done:
            continue
        if (b, a) in by_pair:
            back = by_pair[(b, a)]
            done |= {(a, b), (b, a)}
            out.append({"id": f"{a}{TWO_WAY}{b}", "source": a, "target": b, "both": True,
                        "label": label if not back or back == label else (f"{label} / {back}" if label else back)})
        else:
            done.add((a, b))
            out.append({"id": f"{a}->{b}", "source": a, "target": b, "both": False, "label": label})
    return out


def edges_from_diagram(edges: list[tuple[str, str, str]]) -> list[tuple[str, str]]:
    """Relationships (from, to) from the diagram's arrows, given as (id, source, target):
    a two-way arrow stands for both directions."""
    out: list[tuple[str, str]] = []
    for edge_id, source, target in edges:
        out.append((source, target))
        if TWO_WAY in (edge_id or ""):
            out.append((target, source))
    return out


def relationships_from_edges(relationships: list[dict], edges: list[tuple[str, str]]) -> list[dict]:
    """The plan's relationships after arrows were drawn or deleted on the diagram.

    Arrows that already were relationships keep their wording; new arrows become
    relationships with no wording yet; deleted arrows are dropped. Self-loops and
    repeats are ignored.
    """
    existing = {(r["from"], r["to"]): r for r in relationships}
    out, seen = [], set()
    for source, target in edges:
        if source == target or (source, target) in seen:
            continue
        seen.add((source, target))
        out.append(existing.get((source, target)) or {"from": source, "to": target, "relationship": "", "hypothesis": ""})
    return out


def missing_theory_relationships(lib: Library, plan: dict, earlier_construct_ids: set[str]) -> dict[str, list[dict]]:
    """The theory's expected relationships that the plan does not have yet.

    ``new``: ones touching a construct that was not in the plan before (just added,
    e.g. by choosing a theory): include these automatically. ``removed``: ones
    between constructs that were already there, so the researcher deleted them:
    offer to restore, never re-add on their own.
    """
    have = {(r["from"], r["to"]) for r in plan["relationships"]}
    keys = {c["id"] for c in plan["constructs"]}
    out: dict[str, list[dict]] = {"new": [], "removed": []}
    for r in default_relationships(lib, plan["frameworks"], keys):
        if (r["from"], r["to"]) not in have:
            fresh = r["from"] not in earlier_construct_ids or r["to"] not in earlier_construct_ids
            out["new" if fresh else "removed"].append(r)
    return out


def default_relationships(lib: Library, framework_ids: list[str], included: set[str]) -> list[dict]:
    """The frameworks' expected paths between the constructs that were kept."""
    rows = []
    for fid in framework_ids:
        for path in lib.frameworks.get(fid, {}).get("paths", []):
            a, b = construct_key(fid, path["from"]), construct_key(fid, path["to"])
            if a in included and b in included:
                rows.append({"from": a, "to": b, "relationship": path["relationship"], "hypothesis": ""})
    return rows


def mapping_status(instrument: dict) -> str:
    """Review status of an instrument's construct mapping (provisional unless approved)."""
    return (instrument.get("construct_mapping") or {}).get("status", "provisional")


def candidate_measures(lib: Library, constructs: list[dict]) -> list[dict]:
    """Library instruments (or subscales) recorded as measuring each construct's shared construct.

    These are candidates for the researcher to judge, not recommendations: each
    row carries the mapping's review status and what the instrument part was
    developed to measure.
    """
    rows = []
    for c in constructs:
        cid = c.get("shared_construct_id")
        if not cid:
            continue
        for inst in lib.instruments_for_constructs([cid]):
            version_id = (inst.get("versions") or [{}])[0].get("version_id")
            dims = [d for d in inst.get("dimensions", []) if cid in d.get("construct_ids", [])]
            parts = [(d["dimension_id"], d["name"], d.get("construct_ids", [])) for d in dims]
            if not parts and cid in inst.get("construct_ids", []):
                parts = [(None, "Whole instrument", inst.get("construct_ids", []))]
            for dimension_id, part, measured in parts:
                rows.append({
                    "construct": c["id"], "kind": "instrument", "instrument_id": inst["id"], "version_id": version_id,
                    "dimension_id": dimension_id, "name": "", "label": "", "text": "", "scale_id": None,
                    "part": part,
                    "measures": [lib.constructs[m]["label"] for m in measured if m in lib.constructs],
                    "mapping_status": mapping_status(inst),
                })
    return rows


MEASURE_KEYS = ("construct", "kind", "instrument_id", "version_id", "dimension_id", "name", "label", "text", "scale_id",
                "target", "citation", "doi")


def normalize_doi(text: str | None) -> str:
    """'https://doi.org/10.1037/a0026659', 'doi:10.1037/a0026659' -> '10.1037/a0026659' ('' if not a DOI)."""
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", (text or "").strip(), flags=re.I)
    return doi if DOI_PATTERN.match(doi) else ""


def published_measure(construct: str, name: str, citation: str = "", doi: str = "", target: str = "",
                      variable: str = "") -> dict:
    """A published instrument that is not in the library: its name, first author and year, and DOI.

    Studies that use the same one are matched by its DOI, and its metadata code is built from the
    author and year, as for library instruments.
    """
    return {"construct": construct, "kind": "published", "instrument_id": None, "version_id": None,
            "dimension_id": None, "name": variable.strip(), "label": name.strip(), "text": "", "scale_id": None,
            "target": target.strip(), "citation": citation.strip(), "doi": normalize_doi(doi)}


def search_instruments(lib: Library, query: str) -> list[dict]:
    """Library instruments and subscales matching every word of ``query``.

    Every part matches on the instrument's name, acronym, developers, and metadata code. The whole
    instrument also matches on its description and all its constructs; a subscale on its own name and
    the constructs it measures (names and synonyms). One row per part: the whole instrument, then
    each subscale.
    """
    words = [w for w in re.findall(r"[a-z0-9]+", (query or "").lower()) if w]
    if not words:
        return []

    def construct_text(ids):
        return " ".join(" ".join([lib.constructs[c]["label"], *lib.constructs[c].get("synonyms", [])])
                        for c in ids if c in lib.constructs)

    rows = []
    for iid, inst in sorted(lib.instruments.items(), key=lambda kv: kv[1]["name"]):
        version_id = (inst.get("versions") or [{}])[0].get("version_id")
        common = " ".join([inst["name"], inst.get("acronym") or "", iid, metacode.instrument_code(lib, iid),
                           " ".join(d.get("name", "") for d in inst.get("developers", []))])
        parts = [(None, "Whole instrument", inst.get("construct_ids", []))] + [
            (d["dimension_id"], d["name"], d.get("construct_ids", [])) for d in inst.get("dimensions", [])]
        for dimension_id, part, ids in parts:
            own = part if dimension_id else (inst.get("description") or "")
            text = " ".join([common, own, construct_text(ids)]).lower()
            if all(w in text for w in words):
                rows.append({"instrument_id": iid, "version_id": version_id, "dimension_id": dimension_id,
                             "instrument": inst["name"] + (f" ({inst['acronym']})" if inst.get("acronym") else ""),
                             "part": part, "construct_ids": [c for c in ids if c in lib.constructs],
                             "measures": [lib.constructs[c]["label"] for c in ids if c in lib.constructs]})
    return rows


def as_measure(row: dict) -> dict:
    """Keep only the fields a plan measure stores (drops candidate display fields)."""
    return {k: row.get(k) for k in MEASURE_KEYS}


# ------------------------------------------------------------------ checking
def problems(lib: Library, plan: dict) -> list[str]:
    """Things to fix before the plan's codebook can be built."""
    issues = []
    keys = {c["id"] for c in plan["constructs"]}
    for fid in plan["frameworks"]:
        if fid not in lib.frameworks:
            issues.append(f"Unknown framework {fid!r}.")
    for c in plan["constructs"]:
        if c.get("shared_construct_id") and c["shared_construct_id"] not in lib.constructs:
            issues.append(f"Construct {c['label']!r}: unknown shared construct {c['shared_construct_id']!r}.")
    for i, m in enumerate(plan["measures"], start=1):
        where = f"Measure {i}"
        if m.get("construct") not in keys:
            issues.append(f"{where}: choose one of the plan's constructs.")
        if m.get("kind") not in MEASURE_KINDS:
            issues.append(f"{where}: choose a measure type.")
        elif m["kind"] == "instrument":
            if m.get("instrument_id") not in lib.instruments:
                issues.append(f"{where}: choose a library instrument.")
        elif m["kind"] == "published":
            if not (m.get("label") or "").strip():
                issues.append(f"{where}: give the published instrument's name.")
            elif not (metacode.author_year(m.get("citation")) or m.get("doi")):
                issues.append(f"{where}: give the published instrument's first author and year, or its DOI.")
        elif not (m.get("text") or m.get("label") or "").strip():
            issues.append(f"{where}: write the question or the code's label.")
        if (m.get("name") or "").strip():
            for problem in naming.problems(m["name"].strip()):
                issues.append(f"{where}: variable name {m['name']!r} {problem}.")
        if m.get("scale_id") and m["scale_id"] not in lib.scales:
            issues.append(f"{where}: unknown response scale {m['scale_id']!r}.")
    for r in plan["relationships"]:
        if r.get("from") not in keys or r.get("to") not in keys:
            issues.append(f"Relationship {r.get('from')} -> {r.get('to')}: both ends must be constructs in the plan.")
    for name in plan["standard_variables"]:
        if name not in lib.standard_variables:
            issues.append(f"Unknown standard variable {name!r}.")
    for x in plan.get("external_variables") or []:
        where = f"Variable from ICPSR {x.get('name') or '(no name)'!r}"
        for problem in naming.problems(x.get("name") or ""):
            issues.append(f"{where}: variable name {problem}.")
        if not icpsr_variable(x.get("source_url")):
            issues.append(f"{where}: paste the address of the variable's page at ICPSR.")
    for tp in plan["timepoints"]:
        if tp not in naming.TIMEPOINT_SUFFIXES:
            issues.append(f"Unknown timepoint {tp!r}.")
    if not issues:
        try:
            build_codebook(lib, plan)
        except (naming.NamingError, KeyError, ValueError) as error:
            issues.append(str(error))
    return issues


# ----------------------------------------------------------------- codebook
def _constructs(plan: dict) -> dict[str, dict]:
    return {c["id"]: c for c in plan["constructs"]}


def _score_name(prefix: str, dimension_id: str | None) -> str:
    if not dimension_id:
        return naming.check(f"{prefix}_score")
    room = naming.MAX_LENGTH - len(prefix) - 1
    return naming.check(f"{prefix}_{naming.slugify(dimension_id, room)}")


def _published_score_name(title: str) -> str:
    """'Science Self-Efficacy Scale' -> 'science_self_efficacy_score': whole words that fit, then _score."""
    words = re.findall(r"[a-z0-9]+", title.lower()) or ["published"]
    if not words[0][0].isalpha():
        words.insert(0, "i")
    room = naming.MAX_LENGTH - len("_score")
    kept: list[str] = []
    for w in words:
        if len("_".join([*kept, w])) > room:
            break
        kept.append(w)
    stem = "_".join(kept) or words[0][:room]
    stem = re.sub(r"_(scale|inventory|questionnaire|survey|test|instrument)$", "", stem) or stem
    return naming.check(stem + "_score")


def measure_groups(lib: Library, plan: dict) -> list[dict]:
    """One group per (construct, measure): the variables that measure it, before timepoints."""
    constructs = _constructs(plan)
    counters: dict[str, int] = {}
    groups = []
    for m in plan["measures"]:
        construct = constructs.get(m.get("construct"))
        if not construct or m.get("kind") not in MEASURE_KINDS:
            continue
        c_code, m_code = metacode.construct_code(lib, construct), metacode.measure_code(lib, m)
        target = metacode.target_code(m.get("target"))
        shared = [construct["shared_construct_id"]] if construct.get("shared_construct_id") else []
        notes = f"Measures construct: {construct['label']}"
        variables: list[codebook.Variable] = []
        if m["kind"] == "instrument":
            inst = lib.instruments.get(m.get("instrument_id"))
            if not inst:
                continue
            version_id = m.get("version_id") or (inst.get("versions") or [{}])[0].get("version_id")
            dim = next((d for d in inst.get("dimensions", []) if d["dimension_id"] == m.get("dimension_id")), None)
            title = inst["name"] + (f": {dim['name']}" if dim else "")
            if lib.items(inst["id"], version_id) and not dim:
                variables = codebook.instrument_items(lib, inst["id"], version_id)
                for v in variables:
                    v.construct_ids = sorted(set(v.construct_ids) | set(shared))
                    v.notes = notes
                    number = lib.item(inst["id"], version_id, v.item_id)["number"]
                    item = metacode.join(metacode.item_code(number, v.question), metacode.camel(v.option or "", 2))
                    v.metadata_code = metacode.join(c_code, m_code, item, target)
                    v.code_level = metacode.level(measure=True, item=True, target=bool(target))
            else:
                name = (m.get("name") or "").strip() or _score_name(inst["variable_prefix"], m.get("dimension_id"))
                variables = [codebook.Variable(
                    name=name, label=f"{title} (scale score)", data_type="numeric",
                    instrument_id=inst["id"], version_id=version_id,
                    construct_ids=sorted(set(shared) | set((dim or inst).get("construct_ids", []))),
                    notes=notes + "; scale score (item-level variables are not in the library for this instrument)",
                    metadata_code=metacode.join(c_code, m_code, target),
                    code_level=metacode.level(measure=True, target=bool(target)))]
            group_label = title
        elif m["kind"] == "published":
            title = (m.get("label") or "").strip()
            name = (m.get("name") or "").strip() or _published_score_name(title)
            source = "; ".join(x for x in [(m.get("citation") or "").strip(),
                                           f"https://doi.org/{m['doi']}" if m.get("doi") else ""] if x)
            variables = [codebook.Variable(
                name=name, label=f"{title} (scale score)", data_type="numeric", construct_ids=shared,
                notes=notes + f"; published instrument not in the HuMeta library catalogue: {title}"
                + (f" ({source})" if source else "") + ". Item-level variables can be added as researcher-written "
                "questions if you record items.",
                metadata_code=metacode.join(c_code, m_code, target),
                code_level=metacode.level(measure=True, target=bool(target)))]
            group_label = title
        elif m["kind"] == "question":
            counters[construct["id"]] = counters.get(construct["id"], 0) + 1
            name = (m.get("name") or "").strip() or naming.custom_variable(construct["label"], counters[construct["id"]])
            scale = lib.scales.get(m.get("scale_id") or "")
            variables = [codebook.Variable(
                name=name, label=(m.get("label") or "").strip() or f"{construct['label']} item {counters[construct['id']]}",
                # a tick box (selected or not) is counted, not averaged: Module 5 shows how often each is chosen
                data_type={"ordinal": "ordinal", "binary": "binary"}.get(scale.level, "categorical") if scale else "numeric",
                values=list(scale.points) if scale else [], missing=list(scale.missing) if scale else [],
                scale_id=scale.id if scale else None, question=(m.get("text") or "").strip() or None,
                construct_ids=shared, notes=notes,
                metadata_code=metacode.join(c_code, m_code, metacode.item_code(counters[construct["id"]], m.get("text")),
                                            target),
                code_level=metacode.level(measure=True, item=True, target=bool(target)))]
            group_label = f"{construct['label']} (researcher-written items)"
        else:  # code
            label = (m.get("label") or m.get("text") or "").strip()
            name = (m.get("name") or "").strip() or naming.check("code_" + naming.slugify(label, naming.MAX_LENGTH - 5))
            selected = lib.scales.get("selected")
            variables = [codebook.Variable(
                name=name, label=f"Code: {label}", data_type="binary",
                values=list(selected.points) if selected else [(0, "Absent"), (1, "Present")],
                missing=list(selected.missing) if selected else [],
                scale_id="selected" if selected else None,
                question=(m.get("text") or "").strip() or None, construct_ids=shared,
                notes=notes + "; code in a coding scheme (1 = present in the unit of analysis)",
                metadata_code=metacode.join(c_code, m_code, metacode.camel(label, metacode.ITEM_WORDS), target),
                code_level=metacode.level(measure=True, item=True, target=bool(target)))]
            group_label = f"{construct['label']} (codes)"
        groups.append({"construct": construct, "measure": m, "label": group_label, "variables": variables})
    return groups


def build_codebook(lib: Library, plan: dict) -> codebook.Codebook:
    """The plan's codebook: standard variables, then every measure, repeated per timepoint."""
    variables: list[codebook.Variable] = []
    for name in plan["standard_variables"]:
        for v in codebook.standard_variable(lib, name):
            v.metadata_code, v.code_level = name, "standard_variable"
            variables.append(v)
    for x in plan.get("external_variables") or []:
        source = (f"From ICPSR study {x['study']}, variable {x['variable']}" if x.get("study") else "From ICPSR")
        variables.append(codebook.Variable(
            name=x["name"], label=x.get("label") or x["name"], data_type=x.get("data_type") or "categorical",
            question=x.get("question") or None,
            notes=f"{source} ({x['source_url']}). Question wording and codes are documented there.",
            metadata_code=f"ICPSR{x['study']}_{x['variable']}" if x.get("study") else None,
            code_level="icpsr_variable"))
    timepoints = plan["timepoints"] or [None]
    for group in measure_groups(lib, plan):
        for tp in timepoints:
            for v in group["variables"]:
                copy_v = copy.deepcopy(v)
                # a long name is shortened to leave room for the timepoint (names that fit are unchanged)
                room = naming.MAX_LENGTH - (len(tp) + 1 if tp else 0)
                copy_v.name = naming.with_timepoint(v.name[:room].rstrip("_"), tp)
                copy_v.timepoint = tp
                variables.append(copy_v)
    names = naming.deduplicate([v.name for v in variables])
    for v, name in zip(variables, names):
        v.name = name
    measured = {m.get("construct") for m in plan["measures"]}
    unmeasured = [{"metadata_code": metacode.construct_code(lib, c), "label": c["label"],
                   "construct_ids": [c["shared_construct_id"]] if c.get("shared_construct_id") else []}
                  for c in plan["constructs"] if c["id"] not in measured]
    return codebook.Codebook(variables, unmeasured)


def alignment(lib: Library, plan: dict) -> list[dict]:
    """Construct -> measure -> variables, one row per measure, for review in Module 2."""
    rows = []
    for group in measure_groups(lib, plan):
        m, c = group["measure"], group["construct"]
        inst = lib.instruments.get(m.get("instrument_id") or "")
        rows.append({
            "Construct": c["label"],
            "Shared construct": lib.constructs.get(c.get("shared_construct_id") or "", {}).get("label", ""),
            "Measure": group["label"],
            "Variables": ", ".join(v.name for v in group["variables"]),
            "Mapping status": MAPPING_STATUS[mapping_status(inst)] if inst else "Researcher-defined",
        })
    return rows


def manifest(lib: Library, plan: dict) -> list[dict]:
    """The variable matrix Module 5 reads: one row per construct, listing its variables."""
    frameworks = {fid: lib.frameworks.get(fid, {}).get("label", fid) for fid in plan["frameworks"]}
    by_construct: dict[str, dict] = {}
    for group in measure_groups(lib, plan):
        c = group["construct"]
        row = by_construct.setdefault(c["id"], {
            "Variable_ID": naming.slugify(c["label"], 24),
            "Variable_Label": c["label"],
            "Framework_Source": frameworks.get(c.get("framework_id"), "Researcher-defined"),
            "Construct": c.get("shared_construct_id") or c["label"],
            "Measure": [],
            "Items": [],
        })
        row["Measure"].append(group["label"])
        row["Items"] += [v.name for v in group["variables"]]
    return [{**row, "Measure": "; ".join(dict.fromkeys(row["Measure"])), "Items": "; ".join(row["Items"])}
            for row in by_construct.values()]


def shared_construct_ids(plan: dict) -> list[str]:
    """Shared constructs in the plan (for Module 3), in plan order.

    A construct counts whether or not a measure has been chosen for it yet: the
    study still addresses it, and the measure can be added later.
    """
    return list(dict.fromkeys(c["shared_construct_id"] for c in plan["constructs"] if c.get("shared_construct_id")))


def _profile_key(entry: dict) -> str:
    """Identity of a study-profile construct: its own name, else its shared construct (as in profile.construct_key)."""
    label = (entry.get("label") or "").strip().lower()
    return f"label:{label}" if label else entry.get("construct_id") or ""


def _same_construct(a: dict, b: dict) -> bool:
    """As profile.same_construct: same name, or the same shared construct when one has no name."""
    if _profile_key(a) == _profile_key(b):
        return True
    no_name = not (a.get("label") or "").strip() or not (b.get("label") or "").strip()
    return no_name and bool(a.get("construct_id")) and a.get("construct_id") == b.get("construct_id")


def profile_constructs(plan: dict) -> list[dict]:
    """Every construct in the plan, as study-profile constructs (Module 3).

    A construct linked to the shared list carries its ``construct_id``; every
    construct carries its own name (``label``) and, when it came from a theory,
    the ``framework_id``. The first library instrument chosen for it is added.
    """
    out: dict[str, dict] = {}
    by_plan_id: dict[str, dict] = {}
    for c in plan["constructs"]:
        entry = {k: v for k, v in {
            "construct_id": c.get("shared_construct_id"), "label": (c.get("label") or "").strip() or None,
            "framework_id": c.get("framework_id"), "definition": (c.get("definition") or "").strip() or None,
        }.items() if v}
        if not entry.get("construct_id") and not entry.get("label"):
            continue
        entry.update({"instrument_id": None, "version_id": None, "dimension_id": None})
        by_plan_id[c["id"]] = out.setdefault(_profile_key(entry), entry)
    for m in plan["measures"]:
        entry = by_plan_id.get(m.get("construct"))
        if entry and m.get("kind") == "instrument" and not entry["instrument_id"]:
            entry.update({"instrument_id": m.get("instrument_id"), "version_id": m.get("version_id"),
                          "dimension_id": m.get("dimension_id")})
    return list(out.values())


#: DataCite relation from a study or dataset to an instrument that collected its data
INSTRUMENT_RELATION = "IsCollectedBy"


def published_dois(plan: dict) -> list[dict]:
    """The published instruments (not in the library) in the plan that have a DOI: name and DOI, once each."""
    out: dict[str, dict] = {}
    for m in plan.get("measures") or []:
        if m.get("kind") == "published" and m.get("doi"):
            out.setdefault(m["doi"].lower(), {"name": (m.get("label") or "").strip(), "doi": m["doi"]})
    return list(out.values())


def merge_related_dois(existing: list[dict] | None, plan: dict) -> tuple[list[dict], int]:
    """Add the DOIs of the plan's published instruments to a study profile's related works (``resource.related``).

    Each is added with the DataCite relation IsCollectedBy (the data were collected by that instrument), which is
    how HuMeta links studies that used the same published instrument when it isn't in the Library (keyword
    ``humeta:instrument-doi:<doi>``). Entries already listed are left as they are. Returns the merged list and how
    many were added.
    """
    merged = [dict(r) for r in existing or []]
    listed = {((r.get("identifier") or "").lower(), r.get("relation")) for r in merged if r.get("identifier_type") == "DOI"}
    added = 0
    for p in published_dois(plan):
        if (p["doi"].lower(), INSTRUMENT_RELATION) not in listed:
            merged.append({"identifier": p["doi"], "identifier_type": "DOI", "relation": INSTRUMENT_RELATION})
            listed.add((p["doi"].lower(), INSTRUMENT_RELATION))
            added += 1
    return merged, added


def merge_profile_constructs(existing: list[dict], plan: dict) -> tuple[list[dict], int]:
    """Add the plan's constructs to a study profile's constructs (Module 2 → Module 3).

    Constructs already in the profile are kept as they are, except that details
    from the plan (its name, theory, definition, library instrument) fill in what
    the profile does not have yet. Nothing is removed. Returns the merged list and
    how many constructs were added.
    """
    merged = [dict(c) for c in existing or []]
    added = 0
    for entry in profile_constructs(plan):
        current = next((c for c in merged if _same_construct(c, entry)), None)
        if current is None:
            merged.append(dict(entry))
            added += 1
            continue
        for k in ("label", "framework_id", "definition"):
            if entry.get(k) and not current.get(k):
                current[k] = entry[k]
        if not current.get("instrument_id") and entry.get("instrument_id"):
            current.update({k: entry[k] for k in ("instrument_id", "version_id", "dimension_id")})
    return merged, added


# ------------------------------------------------------------------ diagram
def _dot_text(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace('"', '\\"')


def diagram_dot(lib: Library, plan: dict) -> str:
    """Graphviz DOT source: constructs grouped by framework, with relationships."""
    counts: dict[str, int] = {}
    for m in plan["measures"]:
        counts[m.get("construct")] = counts.get(m.get("construct"), 0) + 1
    lines = ["digraph plan {", '  rankdir=LR; node [shape=box, style="rounded,filled", fillcolor="#f4f6fb", fontname="Helvetica"];',
             '  edge [fontname="Helvetica", fontsize=10];']
    groups: dict[str, list[dict]] = {}
    for c in plan["constructs"]:
        groups.setdefault(c.get("framework_id") or OWN_PREFIX, []).append(c)
    for i, (fid, constructs) in enumerate(groups.items()):
        title = lib.frameworks.get(fid, {}).get("label", "Researcher-defined constructs")
        lines.append(f'  subgraph cluster_{i} {{ label="{_dot_text(title)}"; style=dashed; color="#9aa3b5";')
        for c in constructs:
            n = counts.get(c["id"], 0)
            note = f"{n} measure{'s' if n != 1 else ''}" if n else "no measure yet"
            lines.append(f'    "{_dot_text(c["id"])}" [label="{_dot_text(c["label"])}\\n({note})"];')
        lines.append("  }")
    for r in plan["relationships"]:
        lines.append(f'  "{_dot_text(r["from"])}" -> "{_dot_text(r["to"])}" [label="{_dot_text(r.get("relationship") or "")}"];')
    lines.append("}")
    return "\n".join(lines)


# ---------------------------------------------------------------- migration
def migrate_v2(old: dict) -> dict:
    """Version 2 called constructs 'concepts'; rename the keys."""
    plan = copy.deepcopy(old)
    plan["constructs"] = [
        {"id": c["id"], "label": c["label"], "framework_id": c.get("framework_id"),
         "shared_construct_id": c.get("construct_id"), "definition": c.get("definition", "")}
        for c in plan.pop("concepts", [])]
    for m in plan.get("measures", []):
        m["construct"] = m.pop("concept_id", m.get("construct"))
    plan.pop("behavior", None)
    plan["schema_version"] = PLAN_VERSION
    return plan


def migrate_v1(old: dict, lib: Library) -> dict:
    """Convert a plan saved by the earliest Module 2 (schema_version 1)."""
    plan = empty_plan()
    by_label = {f["label"]: fid for fid, f in lib.frameworks.items()}
    plan["frameworks"] = [by_label[t] for t in old.get("selected_theories", []) if t in by_label]
    plan["framework_description"] = str(old.get("other_theory_sources") or "")
    plan["narrative"] = str(old.get("narrative") or "")
    known = {c["label"].lower(): c for c in framework_constructs(lib, plan["frameworks"])}
    constructs: dict[str, dict] = {}
    for row in list(old.get("variables") or []) + list(old.get("custom_variables") or []):
        if not isinstance(row, dict):
            continue
        label = str(row.get("Concept_Construct") or row.get("Variable_Label") or "").strip()
        if not label:
            continue
        c = known.get(label.lower()) or {"id": construct_key(None, label), "label": label, "framework_id": None,
                                         "shared_construct_id": None, "definition": ""}
        constructs.setdefault(c["id"], c)
        text = str(row.get("Item_Text") or row.get("Question") or "").strip()
        if text:
            plan["measures"].append({**{k: None for k in MEASURE_KEYS}, "construct": c["id"], "kind": "question",
                                     "name": "", "label": "", "text": text})
    plan["constructs"] = list(constructs.values())
    plan["relationships"] = default_relationships(lib, plan["frameworks"], set(constructs))
    return plan


def summary(lib: Library, plan: dict) -> dict[str, Any]:
    """What a shareable summary of the plan holds: no item text, no data."""
    frameworks = [lib.frameworks[f]["label"] for f in plan["frameworks"] if f in lib.frameworks]
    variables = [{"Variable_ID": row["Variable_ID"], "Construct": row["Construct"], "Variable_Label": row["Variable_Label"],
                  "Framework_Source": row["Framework_Source"], "Instrument_Name": row["Measure"]}
                 for row in manifest(lib, plan)]
    return {"selected_theories": frameworks, "framework_ids": list(plan["frameworks"]), "variables": variables}
