# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Data cards: how a deposit looks in the HuMeta library catalogue, and how to pick up its description again.

The HuMeta library catalogue website shows every deposit in the STEMEd+ Data collection as a *data card* (humeta-library's
``scripts/build_site.py``), built from the deposit's own public metadata files: ``humeta.json``, the data dictionary,
and the README that Module 7 writes. This module holds what the website and the portal share:

* :func:`dictionary_groups`: the card's "What's in the data" table, from a data dictionary;
* :func:`score_notes`: how calculated scores are worked out, from the README's "How measure scores are determined";
* :func:`card_facts`: what ``humeta.json`` says about collection, participants, and responsible use;
* :func:`preview_html`: a preview of the card, for Module 7's last step;
* :func:`fetch_humeta` and :func:`step3_answers`: reading a deposit's ``humeta.json`` back, so Module 7 can update its
  card (the Library's "Update this card in HuMeta" link opens Module 7 with ``?module=7&card=<record id>``).

Only metadata is read, never data files. Nothing here imports Streamlit.
"""
from __future__ import annotations

import csv
import io
import json
import re
import urllib.parse
import urllib.request
from html import escape

#: The STEMEd+ Commons Library's API (Knowledge Commons, which STEMEd+ Commons runs on)
KC_API = "https://works.hcommons.org/api"
#: A Knowledge Commons record id, such as a4qtp-had47
RECORD_ID = re.compile(r"^[a-z0-9]{5}-[a-z0-9]{5}$")
#: A calculated score's variable name: lics_mean, BuiltSum, total_score ...
SCORE_NAME = re.compile(r"(^|_)(mean|sum|total|score|avg|average|index)$|(sum|score|total|mean)$", re.I)
#: How Module 7's README lists calculated scores: "* **Name** (Construct): Method. Details. Score column: `col`."
SCORE_LINE = re.compile(r"^\*\s+\*\*(?P<name>[^*]+)\*\*\s+\((?P<construct>[^)]*)\):\s*(?P<text>.*?)\s*"
                        r"(?:Score column:\s*`(?P<column>[^`]+)`\.?)?\s*$")
TEXT_TYPES = {"text", "string", "free_text"}
#: The card's row for HuMeta's standard variables: named the same way in every data set HuMeta describes
STANDARD_GROUP = "Standard columns"
#: Families of standard variables, said once: race_eth_aian, race_eth_asian, ... -> "race and ethnicity (6 tick boxes)"
STANDARD_FAMILIES = {"race_eth_": "race and ethnicity", "gender_": "gender", "sex_": "sex"}
NUMBER_TYPES = {"numeric", "integer", "decimal"}


def h(value) -> str:
    return escape("" if value is None else str(value))


# ------------------------------------------------------------------ what's in the data
def letter_ranges(letters: list[str]) -> str:
    """Spreadsheet column letters as ranges: F, G, H, K -> "F–H, K"."""
    def num(c: str) -> int:
        n = 0
        for ch in c:
            n = n * 26 + ord(ch) - 64
        return n

    def letter(n: int) -> str:
        s = ""
        while n:
            n, r = divmod(n - 1, 26)
            s = chr(65 + r) + s
        return s
    nums = sorted({num(x) for x in letters})
    out, start = [], None
    for i, n in enumerate(nums):
        start = n if start is None else start
        if i + 1 == len(nums) or nums[i + 1] != n + 1:
            out.append(letter(start) if start == n else f"{letter(start)}–{letter(n)}")
            start = None
    return ", ".join(out)


def answer_summary(values: str) -> str:
    """A group's answer options in a few words: "1 = Strongly disagree; ...; 5 = Strongly agree" -> "1 Strongly
    disagree … 5 Strongly agree"; 0/1 codes as a tick box."""
    pairs = [p.split("=", 1) for p in (x.strip() for x in values.split(";")) if p]
    if pairs and all(len(p) == 2 for p in pairs):
        codes = [(a.strip(), b.strip()) for a, b in pairs]
        if {a for a, _ in codes} == {"0", "1"}:
            return "Tick box: 1 chosen, 0 not"
        if len(codes) > 3:
            return f"{codes[0][0]} {codes[0][1]} … {codes[-1][0]} {codes[-1][1]}"
    return values if len(values) <= 120 else values[:117] + "…"


def dictionary_groups(text: str, notes: list[dict] | None = None) -> list[dict]:
    """The "What's in the data" table of a data card, from a HuMeta data dictionary (Module 7's data-dictionary.csv):
    one entry per group of columns, in file order, the study's own groups first and then "Standard columns" (HuMeta's
    standard variables, named the same way in every data set, so data sets can be combined). A file in another shape gives [], and the card lists its variables instead.

    Each entry: group, columns (letters as ranges; "" if the file has none), count, answers, scores [(variable, how
    it is worked out)], free_text and identifying (variable names)."""
    reader = csv.DictReader(io.StringIO((text or "").lstrip("\ufeff")))
    if "humeta_variable" not in {(f or "").strip().lower() for f in reader.fieldnames or []}:
        return []
    notes = notes or []
    by_column = {(n.get("column") or "").lower(): n for n in notes if n.get("column")}
    by_construct = {(n.get("construct") or "").lower(): n for n in notes}
    groups: dict[str, dict] = {}
    for raw in reader:
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        var = r.get("humeta_variable")
        if not var:
            continue
        name = r.get("construct") or ""
        common = not name or name.lower() == "standard variable"
        g = groups.setdefault("" if common else name, {"group": STANDARD_GROUP if common else name, "letters": [],
                                                      "count": 0, "values": [], "types": [], "labels": [], "scores": [],
                                                      "free_text": [], "identifying": [], "variables": []})
        note = by_column.get(var.lower()) or by_column.get((r.get("original_header") or "").lower())
        if note or (not common and SCORE_NAME.search(var)):
            g["scores"].append((var, (note or by_construct.get(name.lower()) or {}).get("text", "")))
            continue
        if re.fullmatch(r"[A-Z]{1,3}", r.get("column") or ""):
            g["letters"].append(r["column"])
        g["count"] += 1
        g["values"].append(r.get("values") or "")
        g["types"].append((r.get("type") or "").lower())
        g["labels"].append(r.get("label") or var)
        g["variables"].append(var)
        if g["types"][-1] in TEXT_TYPES and not common:
            g["free_text"].append(var)
        if (r.get("sensitivity") or "none").lower() not in ("none", ""):
            g["identifying"].append(var)
    out = []
    for key, g in groups.items():
        values = {v for v in g["values"] if v}
        if not key:
            answers = standard_summary(g["variables"], g["labels"], g["types"])
        elif len(values) == 1:
            answers = answer_summary(values.pop())
        elif not values and set(g["types"]) <= TEXT_TYPES:
            answers = "Free text"
        elif not values and set(g["types"]) <= NUMBER_TYPES:
            answers = "Numbers"
        else:
            answers = "Varies by column" if values else ""
        scores = g["scores"]
        if not scores and key:
            note = by_construct.get(key.lower())
            scores = [("", note["text"])] if note and not note.get("column") else []
        out.append({"group": g["group"], "columns": letter_ranges(g["letters"]) if g["letters"] else "",
                    "count": g["count"], "answers": answers, "scores": scores,
                    "free_text": g["free_text"], "identifying": g["identifying"]})
    out.sort(key=lambda g: g["group"] == STANDARD_GROUP)  # the study's own groups first
    return out


def standard_summary(variables: list[str], labels: list[str], types: list[str]) -> str:
    """What the standard columns are, in a few words: each family of tick boxes said once.
    ["participant_id", "age", "race_eth_aian", ...] -> "Participant ID; Age in years; race and ethnicity (6 tick boxes)"."""
    out, seen = [], set()
    for var, label, kind in zip(variables, labels, types):
        family = next((p for p in STANDARD_FAMILIES if var.lower().startswith(p)), None)
        if family is None:
            out.append(label)
        elif family not in seen:
            seen.add(family)
            members = [(v, t) for v, t in zip(variables, types) if v.lower().startswith(family)]
            unit = "tick boxes" if all(t == "binary" for _, t in members) else "columns"
            out.append(f"{STANDARD_FAMILIES[family]} ({len(members)} {unit})" if len(members) > 1 else label)
    return "; ".join(out)


def score_notes(readme: str) -> list[dict]:
    """How calculated scores are worked out, from the "How measure scores are determined" section of the README that
    Module 7 writes: [{name, construct, text, column}]. [] without that section."""
    section = re.search(r"^## How measure scores are determined\s*$(.*?)(?=^## |\Z)", readme or "", re.M | re.S)
    out = []
    for line in (section.group(1) if section else "").splitlines():
        m = SCORE_LINE.match(line.strip())
        if m:
            out.append({"name": m["name"].strip(), "construct": m["construct"].strip(),
                        "text": m["text"].strip().rstrip("."), "column": (m["column"] or "").strip()})
    return out


# ------------------------------------------------------------------ what humeta.json says
def card_facts(record: dict) -> dict:
    """What a data card says about how the data were collected, who took part, and how to use them responsibly:
    vocabulary term ids and the depositor's own short texts. Only what humeta.json says; nothing is inferred."""
    study = (record or {}).get("study") or {}
    design, evidence = study.get("design") or {}, study.get("evidence") or {}
    population, ethics = study.get("population") or {}, study.get("ethics") or {}
    care = study.get("care") or {}

    def terms(node: dict, key: str) -> list:
        return [str(v) for v in node.get(key) or [] if v]

    def text(node: dict, key: str) -> str:
        return str(node.get(key) or "").strip()

    return {
        "research_questions": text(design, "research_questions"),
        "framework_description": text(design, "framework_description"),
        "data_collection_methods": terms(evidence, "data_collection_methods"),
        "analysis_methods": terms(evidence, "analysis_methods"),
        "unit_of_analysis": terms(design, "unit_of_analysis"),
        "sampling_procedure": terms(design, "sampling_procedure"),
        "locale": terms(study.get("context") or {}, "locale"),
        "population_description": text(population, "description"),
        "human_participants": text(population, "human_participants"),
        "human_subjects_review": text(ethics, "human_subjects_review"),
        "consent": text(ethics, "consent"),
        "identifiability": text(ethics, "identifiability"),
        "access_level": text(ethics, "access_level"),
        "sensitivity_flags": terms(ethics, "sensitivity_flags"),
        "governance_notes": text(ethics, "governance_notes"),
        "indigenous_data": text(care, "indigenous_data"),
    }


def care_items(record: dict, label) -> list[str]:
    """The card's "Using the data responsibly" lines. ``label(vocabulary, term id)`` gives a term's label."""
    f = card_facts(record)
    sharing = (((record or {}).get("study") or {}).get("ethics") or {}).get("consent_for_sharing")
    lines = [
        f"Ethics review: {label('human_subjects_review', f['human_subjects_review'])}." if f["human_subjects_review"] else "",
        f"Consent: {label('consent', f['consent'])}." if f["consent"] else "",
        f"Sharing: {label('consent_for_sharing', sharing)}." if sharing else "",
        f"Shared data are {label('identifiability', f['identifiability']).lower()}." if f["identifiability"] else "",
        f"Access: {label('access_level', f['access_level'])}." if f["access_level"] else "",
        ("Contains, so check before reuse: " + ", ".join(label("sensitivity_flag", x).lower()
                                                         for x in f["sensitivity_flags"]) + ".") if f["sensitivity_flags"] else "",
        f"Indigenous data: {label('indigenous_data', f['indigenous_data'])}." if f["indigenous_data"] else "",
        f["governance_notes"],
    ]
    return [x for x in lines if x]


def completeness(record: dict, groups: list[dict], doi: str = "") -> list[tuple[str, bool, str]]:
    """(section, filled in?, what would fill it) for each section of a data card, with where in Module 7 it's filled."""
    res = (record or {}).get("resource") or {}
    study = (record or {}).get("study") or {}
    f = card_facts(record)
    return [
        ("Summary", bool(res.get("description")), "a short description (Module 7, Step 3)"),
        ("What's in the data", bool(groups), "groups of columns (Module 7, Step 4)"),
        ("How it was collected", bool(f["data_collection_methods"] or (study.get("evidence") or {}).get("study_designs")),
         "the study design (Module 7, Step 3)"),
        ("Who took part", bool(f["population_description"] or (study.get("population") or {}).get("participant_roles")),
         "who took part (Module 7, Step 3)"),
        ("Using the data responsibly", bool(f["human_subjects_review"] or f["consent"] or f["access_level"]),
         "ethics and sharing (Module 7, Step 3)"),
        ("How to cite", bool(doi or (res.get("identifier") or {}).get("value")),
         "a DOI, which the STEMEd+ Library gives when you deposit"),
    ]


# ------------------------------------------------------------------ the preview
PREVIEW_STYLE = """<style>
.hm-card{font-family:inherit;color:inherit;border:1px solid rgba(128,128,128,.35);border-radius:12px;padding:18px 20px}
.hm-card h3{margin:0 0 4px;font-size:1.35rem;line-height:1.25}.hm-card h4{margin:18px 0 6px;font-size:1.02rem}
.hm-card .by{margin:0 0 10px;opacity:.85}.hm-card .badges{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 12px;font-size:.84rem}
.hm-card .badge{border:1px solid rgba(128,128,128,.45);border-radius:6px;padding:2px 9px}
.hm-card .tags{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px 20px;padding:12px 14px;
border-radius:10px;background:rgba(1,71,4,.07);border:1px solid rgba(1,71,4,.22)}
.hm-card .th{font-size:.7rem;font-weight:800;letter-spacing:.06em;text-transform:uppercase;margin-bottom:4px}
.hm-card .chip{display:inline-block;border:1px solid rgba(128,128,128,.45);border-radius:999px;padding:1px 9px;margin:0 4px 4px 0;font-size:.82rem}
.hm-card table{border-collapse:collapse;width:100%;font-size:.88rem}.hm-card th,.hm-card td{text-align:left;vertical-align:top;
padding:6px 8px;border-bottom:1px solid rgba(128,128,128,.3)}.hm-card ul{margin:4px 0;padding-left:20px}
.hm-card .invite{margin-top:16px;padding:10px 14px;border-radius:10px;background:rgba(214,140,0,.12);border:1px solid rgba(214,140,0,.45)}
.hm-card .note{opacity:.75;font-size:.85rem}.hm-card .flag{display:inline-block;margin-bottom:6px;padding:2px 10px;border-radius:999px;
font-size:.75rem;font-weight:700;background:rgba(214,140,0,.18)}
</style>"""


def preview_html(record: dict, dictionary_text: str, readme: str, label, construct_label=None, flag: str = "") -> str:
    """How the deposit will look in the HuMeta library catalogue: its data card, from the files Module 7 made.
    ``label(vocabulary, term id)`` gives a term's label; ``construct_label(id)`` a shared construct's name."""
    res = (record or {}).get("resource") or {}
    study = (record or {}).get("study") or {}
    edu = (record or {}).get("education") or {}
    groups = dictionary_groups(dictionary_text, score_notes(readme))
    f = card_facts(record)
    names = [c.get("label") or (construct_label(c["construct_id"]) if construct_label and c.get("construct_id")
                                else c.get("construct_id")) for c in study.get("constructs") or []]
    roles = [label("participant_role", x) for x in (study.get("population") or {}).get("participant_roles") or []]
    levels = [label("education_level", x) for x in edu.get("education_levels") or []]
    designs = [label("study_design", x) for x in (study.get("evidence") or {}).get("study_designs") or []]
    methods = [label("data_collection_method", x) for x in f["data_collection_methods"]]
    doi = (res.get("identifier") or {}).get("value") or ""
    n = (study.get("population") or {}).get("sample_size")
    n_cols = sum(g["count"] for g in groups) + sum(1 for g in groups for v, _ in g["scores"] if v)
    year = res.get("publication_year") or ""
    creators = "; ".join(c.get("name", "") for c in res.get("creators") or [] if c.get("name"))

    def chips(items):
        return "".join(f'<span class="chip">{h(x)}</span>' for x in items if x)

    tags = [(t, items) for t, items in (("What it measures", names), ("Who took part", roles + levels),
                                        ("How it was collected", methods + designs)) if any(items)]
    out = [PREVIEW_STYLE, '<div class="hm-card">', f'<span class="flag">{h(flag)}</span><br>' if flag else "",
           f'<h3>{h(res.get("title") or "Untitled data set")}</h3>',
           f'<p class="by">{h(" · ".join(str(x) for x in (creators, year) if x))}</p>',
           '<div class="badges">' + "".join(f'<span class="badge"><b>{h(k)}</b> {h(v)}</span>' for k, v in (
               ("DOI", doi or "given when you deposit"), ("Access", label("access_level", f["access_level"]) if f["access_level"] else ""),
               ("Size", " · ".join(x for x in (f"{n} participants" if n else "", f"{n_cols} columns" if n_cols else "") if x)))
               if v) + "</div>"]
    if tags:
        out.append('<div class="tags">' + "".join(f'<div><div class="th">{h(t)}</div>{chips(i)}</div>' for t, i in tags) + "</div>")
    out.append(f'<h4>Summary</h4><p>{h(res.get("description")) or "<span class=note>No summary yet.</span>"}</p>')
    if groups:
        rows = []
        for g in groups:
            cols = f'{g["columns"]} ({g["count"]})' if g["columns"] else str(g["count"])
            scores = "; ".join((f"<code>{h(v)}</code>: " if v else "") + h(how or "how it is calculated isn't recorded")
                               for v, how in g["scores"]) or "None"
            rows.append(f'<tr><th>{h(g["group"])}</th><td>{h(cols)}</td><td>{h(g["answers"])}</td><td>{scores}</td></tr>')
        rows = "".join(rows)
        out.append("<h4>What's in the data</h4><table><thead><tr><th>Group of columns</th><th>Columns</th>"
                   f"<th>Answer options</th><th>Calculated score</th></tr></thead><tbody>{rows}</tbody></table>"
                   + (f'<p class="note"><b>{STANDARD_GROUP}</b> are the ones HuMeta names the same way in every data set '
                      "it describes, so data sets can be combined.</p>" if any(g["group"] == STANDARD_GROUP for g in groups)
                      else ""))
    who = [f["population_description"]] if f["population_description"] else []
    who += [", ".join(roles + levels)] if roles or levels else []
    who += [f"{n} participants."] if n else []
    out.append("<h4>How it was collected</h4><p>" + (h("; ".join(methods + designs)) or '<span class="note">Not recorded yet.</span>') + "</p>")
    out.append("<h4>Who took part</h4><p>" + (h(" ".join(who)) or '<span class="note">Not recorded yet.</span>') + "</p>")
    free = [v for g in groups for v in g["free_text"]]
    care = care_items(record, label) + ([f"Free-text answers ({', '.join(free)}): read them for anything identifying "
                                         "before reuse."] if free else [])
    out.append("<h4>Using the data responsibly</h4>" + ("<ul>" + "".join(f"<li>{h(x)}</li>" for x in care) + "</ul>" if care
                                                         else '<p class="note">Not recorded yet.</p>'))
    missing = [(name, how) for name, ok, how in completeness(record, groups) if not ok]
    if missing:
        out.append('<div class="invite"><b>Help complete this card.</b> Still missing:<ul>'
                   + "".join(f"<li><b>{h(name)}</b>: {h(how)}</li>" for name, how in missing) + "</ul></div>")
    out.append("</div>")
    return "".join(out)


# ------------------------------------------------------------------ picking up a card again
def fetch_humeta(record_id: str, timeout: float = 15) -> dict:
    """The humeta.json of a public deposit in the STEMEd+ Commons Library. Raises ValueError for a bad id or a
    deposit without a readable humeta.json, and OSError on a network problem."""
    record_id = (record_id or "").strip().lower()
    if not RECORD_ID.match(record_id):
        raise ValueError("That isn't a STEMEd+ Commons Library record id (it looks like abcde-12345).")
    url = f"{KC_API}/records/{record_id}/files/{urllib.parse.quote('humeta.json')}/content"
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "HuMeta-Portal"})
    with urllib.request.urlopen(req, timeout=timeout) as response:  # noqa: S310 (fixed https host)
        data = json.loads(response.read().decode("utf-8"))
    return read_humeta(data)


def read_humeta(data) -> dict:
    """A humeta.json record, checked: raises ValueError if it isn't one."""
    if isinstance(data, (bytes, str)):
        try:
            data = json.loads(data)
        except ValueError:
            raise ValueError("That file isn't JSON. Upload the humeta.json from your deposit.") from None
    if not isinstance(data, dict) or data.get("profile") != "humeta":
        raise ValueError("That isn't a humeta.json file (HuMeta's description of a data set).")
    return data


def step3_answers(record: dict) -> dict:
    """Module 7's Step 3 answers (by the key after Module 7's prefix), from a humeta.json record: so updating a card
    starts from what it says. Only what the record has; nothing is guessed."""
    res, study = record.get("resource") or {}, record.get("study") or {}
    population, evidence = study.get("population") or {}, study.get("evidence") or {}
    ethics, care = study.get("ethics") or {}, study.get("care") or {}
    related = res.get("related") or []
    by = lambda relation: [r.get("identifier") for r in related  # noqa: E731
                           if r.get("relation") == relation and r.get("identifier")]
    ident = res.get("identifier") or {}
    out = {
        "title": res.get("title"),
        "authors": "\n".join(c["name"] + (f"; {c['orcid']}" if c.get("orcid") else "")
                             for c in res.get("creators") or [] if c.get("name")),
        "year": res.get("publication_year"),
        "publisher": res.get("publisher"),
        "n": population.get("sample_size"),
        "ddoi": ident.get("value") if ident.get("type") == "DOI" else None,
        "pdoi": next(iter(by("IsSupplementTo")), None),
        "sources": "\n".join(by("References")),
        "prev": next(iter(by("IsNewVersionOf")), None),
        "desc": res.get("description"),
        "kw": ", ".join(k for k in res.get("keywords") or [] if not str(k).startswith("humeta:")),
        "pop": population.get("description"),
        "fields": list(study.get("fields") or []),
        "roles": list(population.get("participant_roles") or []),
        "designs": list(evidence.get("study_designs") or []),
        "review": ethics.get("human_subjects_review"),
        "consent": ethics.get("consent"),
        "sharing": ethics.get("consent_for_sharing"),
        "ident": ethics.get("identifiability"),
        "access": ethics.get("access_level"),
        "gov": ethics.get("governance_notes"),
        "indigenous": care.get("indigenous_data"),
    }
    return {k: v for k, v in out.items() if v not in (None, "", [])}


def construct_definitions(record: dict) -> dict[str, str]:
    """{group name: definition} from a humeta.json record, for Module 7's groups of columns."""
    return {c["label"]: c["definition"] for c in (record.get("study") or {}).get("constructs") or []
            if c.get("label") and c.get("definition")}
