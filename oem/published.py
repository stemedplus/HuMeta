# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Describe existing data: from a data file (and its paper or report) to HuMeta metadata.

For data already collected, published or not. A researcher uploads the data file (CSV or Excel) and, if there is one,
the paper or report. HuMeta then:

1. reads every column and works out what kind of data it holds (:func:`profile_columns`): an ID, a Likert-type
   item, a 0/1 checklist or code, a number, a category, or free text, and which rows look like summaries;
2. proposes metadata for each column (:func:`suggest`): a HuMeta variable name, a label, a construct, a response
   scale, the item wording found in the paper, the source scale, and how sensitive it is if shared. Standard
   variables (participant ID, age, race and ethnicity) are recognized;
3. lets the researcher review and correct every proposal (Module 7 shows them as a table);
4. builds the metadata package (:func:`build_package`): the HuMeta study record, the variable plan, the codebook,
   DDI-Codebook XML, DataCite metadata, a crosswalk from the original columns, a data dictionary, and a README;
5. gathers what is new to the HuMeta Library (:func:`library_additions`): constructs, instruments with their items,
   and response scales, sent as one reviewed suggestion.

Everything is rule-based: nothing is sent anywhere, and the data rows never leave the session. Only metadata (names,
labels, item wording, counts) goes into the package or a Library suggestion. Nothing here imports Streamlit.
"""

from __future__ import annotations

import copy
import csv
import io
import json
import re
import time
import zipfile
from dataclasses import dataclass

import pandas as pd

from oem import datasets, ddi, naming, plan as plan_model, profile
from oem.library import Library, Scale

TO_CONFIRM = "TO CONFIRM"

#: Kinds of column HuMeta recognizes, and the plain words shown for them
KINDS = {
    "identifier": "Participant ID",
    "likert": "Rating-scale item (Likert-type)",
    "binary": "Checklist or code (0/1)",
    "numeric": "Number",
    "categorical": "Category",
    "text": "Free text",
    "empty": "Empty",
}
SENSITIVITY = {
    "none": "Not sensitive",
    "quasi_identifier": "Indirect identifier (could identify someone when combined)",
    "direct_identifier": "Direct identifier (names, emails, student numbers)",
    "sensitive": "Sensitive information",
}

#: What researchers need to upload, and what they get back (shown in Module 7 and the docs)
WHAT_TO_UPLOAD = [
    ("Your data file", "required",
     "CSV or Excel (.xlsx), one row per participant (or per unit, such as a drawing or a school), with the column "
     "names in the first row. Excel files can have several sheets; you choose the one to describe."),
    ("The paper or report", "recommended",
     "A PDF of the article, preprint, draft, thesis, or report, or the survey itself: published or not. HuMeta looks "
     "in it for the wording of your items, the scales they came from, and the article's DOI. Without it, you type the "
     "item wording yourself."),
    ("A few facts about the study", "required",
     "Title, authors, year, DOIs for the paper and dataset (only if they have them), who took part, and how consent "
     "and ethics review were handled. HuMeta fills in what it can from the paper or report."),
]
WHAT_YOU_GET = [
    ("START-HERE.md", "What to do with these files, step by step. For you; don't upload it."),
    ("data-dictionary.csv", "One row per column: original name, HuMeta name, label, construct, type, values, item "
                            "wording, sensitivity, and notes. Opens in Excel. Start here."),
    ("README.md", "A plain description of the data and the files, the scoring, and anything still to confirm. "
                  "Upload it with your data."),
    ("ddi-codebook.xml", "Variable-level metadata (DDI-Codebook 2.5) that data archives and catalogs read."),
    ("datacite.json / datacite.xml", "Dataset metadata in the DataCite format behind DOIs."),
    ("humeta.json", "The HuMeta study record: design, population, constructs, ethics, and links to the paper."),
    ("variable-plan.json", "Constructs and measures, ready to open in Module 2."),
    ("codebook.csv / codebook.json", "The HuMeta codebook, with a metadata code linking each variable to its "
                                     "construct and measure across studies."),
    ("crosswalk.csv", "Every original column mapped to its HuMeta variable name."),
]

ID_HEADER = re.compile(r"^\s*(participant|respondent|student|subject|case|record)?\s*_?\s*id\b|^\s*id\s*\(", re.I)
AGE_HEADER = re.compile(r"^\s*age(\s*\(years\))?\s*$", re.I)
RACE_OPTIONS = [  # (pattern in a column name, standard variable)
    (r"american indian|alaska", "race_eth_aian"), (r"\basian\b", "race_eth_asian"),
    (r"black|african", "race_eth_black"), (r"latin|hispanic|hipanic", "race_eth_hisp"),
    (r"middle eastern|north african", "race_eth_mena"), (r"hawaiian|pacific islander", "race_eth_nhpi"),
    (r"white|caucasian", "race_eth_white"),
]
MISSING_WORDS = {"", "n/a", "na", "nan", "none", "null", "-", ".", "missing", "#n/a"}


# ------------------------------------------------------------------ reading the files
def read_table(filename: str, data: bytes) -> dict[str, pd.DataFrame]:
    """Every sheet of a CSV or Excel file, as text columns (cells kept as written). Raises ValueError if unreadable."""
    name = filename.lower()
    try:
        if name.endswith((".xlsx", ".xlsm", ".xls")):
            sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, dtype=str)
        elif name.endswith((".csv", ".tsv", ".txt")):
            text = data.decode("utf-8-sig", errors="replace")
            sep = "\t" if name.endswith(".tsv") or text.count("\t") > text.count(",") else ","
            sheets = {"data": pd.read_csv(io.StringIO(text), dtype=str, sep=sep, keep_default_na=False)}
        else:
            raise ValueError("Upload a CSV or an Excel (.xlsx) file.")
    except ValueError:
        raise
    except Exception as error:  # noqa: BLE001 - any parser failure is a file the user should check
        raise ValueError(f"HuMeta couldn't read that file ({type(error).__name__}). Check that it opens in Excel.") from error
    out = {}
    for sheet, df in sheets.items():
        df = df.dropna(axis=1, how="all").dropna(axis=0, how="all")
        df.columns = [str(c).strip() for c in df.columns]
        df = df.loc[:, [not c.lower().startswith("unnamed:") or df[c].notna().any() for c in df.columns]]
        out[str(sheet)] = df.fillna("").astype(str)
    return out


def paper_text(data: bytes) -> str:
    """The text of a PDF ('' if it has none, for example a scanned paper)."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception:  # noqa: BLE001 - an unreadable PDF just means no help from the paper
        return ""


DOI_IN_TEXT = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+?)(?=[\s\"<>]|[.,;)]\s|[.,;)]?$)", re.M)


def find_dois(text: str) -> list[str]:
    seen = []
    for m in DOI_IN_TEXT.finditer(text or ""):
        doi = m.group(1).rstrip(".,;)")
        if doi not in seen:
            seen.append(doi)
    return seen


def paper_facts(text: str) -> dict:
    """What the paper says about itself: its DOI, title (best guess), sample size, and ethics review."""
    facts: dict = {"dois": find_dois(text)}
    m = re.search(r"DOI:\s*(10\.\d{4,9}/\S+)", text or "")
    facts["doi"] = (m.group(1).rstrip(".,;") if m else (facts["dois"][0] if facts["dois"] else ""))
    m = re.search(r"\bn\s*=\s*(\d{2,6})\b", text or "", re.I)
    facts["sample_size"] = int(m.group(1)) if m else None
    low = (text or "").lower()
    facts["exempt"] = "exempt" in low and ("irb" in low or "review board" in low)
    m = re.search(r"IRB\s*#?\s*([A-Za-z0-9-]{3,20})", text or "")
    facts["irb"] = m.group(1) if m else ""
    return facts


# ------------------------------------------------------------------ what each column holds
@dataclass
class Column:
    position: int
    letter: str
    header: str
    kind: str
    n: int
    distinct: int
    sample: list[str]
    low: float | None = None
    high: float | None = None


def column_letter(index: int) -> str:
    out, index = "", index + 1
    while index:
        index, rem = divmod(index - 1, 26)
        out = chr(65 + rem) + out
    return out


def _number(text: str) -> float | None:
    try:
        return float(str(text).strip())
    except ValueError:
        return None


def participant_rows(df: pd.DataFrame) -> tuple[pd.DataFrame, list[int]]:
    """The participant rows, and the positions of rows that look like summaries (counts, percentages, repeated headers).

    With an ID column, rows without an ID are summaries; otherwise, rows where most numbers are fractions are."""
    id_col = next((c for c in df.columns if ID_HEADER.search(c)), None)
    summary = []
    for pos, (_, row) in enumerate(df.iterrows()):
        cells = [str(v).strip() for v in row.tolist()]
        if id_col is not None:
            if not str(row[id_col]).strip():
                summary.append(pos)
            continue
        nums = [x for x in (_number(c) for c in cells if c) if x is not None]
        repeats_header = sum(1 for c, h in zip(cells, df.columns) if c and c == h) >= 3
        fractions = nums and sum(1 for x in nums if 0 < x < 1 and x != round(x, 0)) > len(nums) / 2
        if repeats_header or fractions:
            summary.append(pos)
    keep = [i for i in range(len(df)) if i not in set(summary)]
    return df.iloc[keep], summary


def profile_columns(df: pd.DataFrame) -> list[Column]:
    rows, _ = participant_rows(df)
    out = []
    for pos, header in enumerate(df.columns):
        values = [str(v).strip() for v in rows[header].tolist()]
        given = [v for v in values if v.lower() not in MISSING_WORDS]
        nums = [x for x in (_number(v) for v in given) if x is not None]
        distinct = sorted(set(given))
        col = Column(pos, column_letter(pos), header, "empty", len(given), len(distinct), distinct[:8])
        if nums:
            col.low, col.high = min(nums), max(nums)
        all_numeric = given and len(nums) >= 0.9 * len(given)
        integers = all_numeric and all(x == int(x) for x in nums)
        if not given:
            col.kind = "empty"
        elif ID_HEADER.search(header) and integers and len(set(nums)) >= 0.9 * len(nums):
            col.kind = "identifier"
        elif integers and set(nums) <= {0, 1}:
            col.kind = "binary"
        elif integers and 1 <= col.low and col.high <= 7 and 3 <= col.high and len(set(nums)) >= 3:
            col.kind = "likert"
        elif all_numeric:
            col.kind = "numeric"
        elif len(distinct) <= max(12, len(given) // 20) and max(len(v) for v in distinct) <= 40:
            col.kind = "categorical"
        else:
            col.kind = "text"
        out.append(col)
    return out


# ------------------------------------------------------------------ proposals
STOP = {"the", "a", "an", "of", "to", "and", "or", "in", "on", "for", "with", "my", "i", "is", "be", "it", "as", "at",
        "by", "that", "this", "am", "are", "was", "me", "q", "item", "score"}


def _words(text: str) -> list[str]:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(text))  # WebOfLife -> Web Of Life
    return [w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and len(w) > 2]


def _stem(word: str) -> str:
    return re.sub(r"(ness|ing|edly|ed|ly|es|s)$", "", word)[:6]


def candidate_items(text: str) -> list[str]:
    """Sentences in the paper that read like survey items: first-person statements or numbered item lines."""
    flat = re.sub(r"\s+", " ", (text or "").replace("- ", ""))
    found = []
    for m in re.finditer(r"(?:\b\d{1,2}\.\s+)?((?:I|My|When I|After I|The more|Like when|Sometimes I|Learning about)\b[^.?!]{12,220}[.?!])", flat):
        sentence = m.group(1).strip()
        if sentence not in found:
            found.append(sentence)
    return found


def match_item(header: str, items: list[str]) -> str:
    """The paper's item wording that best fits a column name ('' if nothing fits well)."""
    words = {_stem(w) for w in _words(header.split(".", 1)[-1] if "." in header else header)}
    if not words:
        return ""
    best, score = "", 0.0
    for sentence in items:
        stems = {_stem(w) for w in _words(sentence)}
        overlap = len(words & stems) / len(words)
        if overlap > score:
            best, score = sentence, overlap
    return best if score >= 0.5 else ""


def _prefix(header: str) -> str:
    """'CN_2.Community' -> 'CN'; 'NR_13.AffectEnvir' -> 'NR'; 'Q3.Disconnected' -> 'Q'; '' when none."""
    m = re.match(r"^([A-Za-z]{1,4})[_\s-]?\d+[._\s]", header.strip())
    return m.group(1).upper() if m else ""


def suggest(df: pd.DataFrame, text: str = "", lib: Library | None = None) -> list[dict]:
    """One proposal per column, for the researcher to review. Keys match the Module 7 review table."""
    lib = lib or Library.load()
    columns = profile_columns(df)
    items = candidate_items(text)
    rows, used = [], set()
    run_label, run_kind = None, None
    for col in columns:
        h = col.header
        clean = re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", h)).strip() or h
        name, standard, construct, scale, item_text, sensitivity, notes = "", "", "", "", "", "none", ""
        if col.kind == "identifier":
            name, standard, construct = "participant_id", "participant_id", "Standard variable"
            notes = "Study code. Never share student numbers, emails, or names."
        elif AGE_HEADER.match(h):
            name, standard, construct, sensitivity = "age_years", "age_years", "Standard variable", "quasi_identifier"
        elif col.kind == "binary" and any(re.search(p, h, re.I) for p, _ in RACE_OPTIONS):
            standard = next(v for p, v in RACE_OPTIONS if re.search(p, h, re.I))
            name, construct, sensitivity = standard, "Standard variable", "quasi_identifier"
        if not name:
            prefix = _prefix(h)
            if col.kind == "likert":
                construct = f"Scale items ({prefix})" if prefix else "Rating-scale items"
                scale = f"likert{int(col.high or 5)}"
                item_text = match_item(h, items)
            elif col.kind == "binary":
                # consecutive 0/1 columns usually belong together (a checklist, or a set of codes)
                if run_kind != "binary":
                    run_label = f"Checklist or codes starting at column {col.letter} ({clean[:30]})"
                construct, scale = run_label, "selected"
            elif col.kind == "text":
                construct, sensitivity = "Free-text answers", "quasi_identifier"
                notes = "Free text written by participants. Review before sharing: free text can identify people."
            elif col.kind == "empty":
                construct = ""
            elif re.search(r"\b(sum|total|score|mean|average|count|index)\b|sum$|score", h, re.I):
                construct, notes = "Derived scores", f"{TO_CONFIRM}: how this was calculated."
            else:
                construct = "Other measures"
            base = naming.slugify(clean, naming.MAX_LENGTH) or f"var_{col.letter.lower()}"
            name = base if base[0].isalpha() else f"v_{base}"[: naming.MAX_LENGTH]
        if name in used:
            name = naming.deduplicate(list(used) + [name])[-1]
        used.add(name)
        run_kind = col.kind
        rows.append({
            "include": col.kind != "empty",
            "column": col.letter,
            "original": h,
            "kind": col.kind,
            "name": name,
            "label": clean if not standard else lib.standard_variable(standard)["label"] if standard in lib.standard_variables else clean,
            "construct": construct,
            "scale": scale,
            "item_text": item_text,
            "source": "",
            "sensitivity": sensitivity,
            "notes": notes,
            "observed": _observed(col),
            "standard": standard,
        })
    # name each run of 0/1 columns by its first and last column, e.g. "Checklist: To Relax ... To reduce Tension"
    runs: dict[str, list[dict]] = {}
    for r in rows:
        if r["construct"].startswith("Checklist or codes starting at"):
            runs.setdefault(r["construct"], []).append(r)
    for label, members in runs.items():
        first, last = members[0]["label"][:28], members[-1]["label"][:28]
        new = f"Checklist or codes: {first}" + (f" ... {last}" if len(members) > 1 else "")
        for r in members:
            r["construct"] = new
    return rows


def _observed(col: Column) -> str:
    if col.kind in ("likert", "binary", "numeric") and col.low is not None:
        return f"{col.n} answers, {col.low:g} to {col.high:g}"
    if col.kind == "categorical":
        return f"{col.n} answers: " + ", ".join(col.sample[:6]) + (" ..." if col.distinct > 6 else "")
    return f"{col.n} answers" + (f", {col.distinct} different" if col.kind == "text" else "")


# ------------------------------------------------------------------ links to the Library
GENERIC = re.compile(r"\b(scale|subscale|items?|score|scores|measure|measures|survey|questionnaire|index|total)\b", re.I)


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", GENERIC.sub(" ", str(text or "")).lower()).strip()


def match_construct(label: str, lib: Library) -> str | None:
    """The Library construct a group name means, by its id, name, or a synonym ('Belonging' -> sense_of_belonging).

    Only an exact match (ignoring case and words such as 'scale' or 'items') counts: the researcher confirms it."""
    want = _key(label)
    if not want:
        return None
    for cid, c in lib.constructs.items():
        names = [cid.replace("_", " "), c.get("label", "")] + list(c.get("synonyms") or [])
        if want in {_key(n) for n in names if n}:
            return cid
    return None


def match_instrument(texts: list[str], lib: Library) -> str | None:
    """The Library instrument a source names, by its name or acronym ('Sense of Belonging to Math Scale', 'CLASS')."""
    wanted = {_key(t) for t in texts if t and _key(t)} | {str(t).strip().lower() for t in texts if t and str(t).strip()}
    for iid, inst in lib.instruments.items():
        names = {_key(inst.get("name", "")), str(inst.get("acronym") or "").strip().lower(), iid.lower()} - {""}
        if wanted & names:
            return iid
    return None


def instrument_choices(construct_id: str | None, lib: Library) -> list[str]:
    """Library instruments to offer for a construct: those that measure it first, then the rest by name."""
    first = [i["id"] for i in lib.instruments_for_constructs([construct_id])] if construct_id else []
    rest = sorted((i for i in lib.instruments if i not in first), key=lambda i: lib.instruments[i].get("name", i).lower())
    return first + rest


# ------------------------------------------------------------------ checking the reviewed table
def problems(rows: list[dict], study: dict) -> list[str]:
    issues = []
    if not (study.get("title") or "").strip():
        issues.append("Give the dataset a title.")
    if not study.get("creators"):
        issues.append("List at least one author.")
    seen = {}
    for r in included(rows):
        where = f"Column {r['column']} ({r['original']})"
        for p in naming.problems(r["name"]):
            issues.append(f"{where}: the name {r['name']!r} {p}.")
        if r["name"] in seen:
            issues.append(f"{where}: the name {r['name']!r} is also used for column {seen[r['name']]}.")
        seen[r["name"]] = r["column"]
        if not (r.get("label") or "").strip():
            issues.append(f"{where}: give it a label.")
        if not (r.get("construct") or "").strip():
            issues.append(f"{where}: say what it measures (a construct), or untick it.")
    return issues


def included(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r.get("include")]


# ------------------------------------------------------------------ the package
def _scales_for(rows: list[dict], anchors: dict[str, list[str]], lib: Library) -> None:
    """Add this study's rating scales (likert3 ... likert7) to a copy of the Library, with the anchors given."""
    for r in included(rows):
        s = r.get("scale") or ""
        m = re.fullmatch(r"likert(\d)", s)
        if m and s not in lib.scales:
            k = int(m.group(1))
            given = anchors.get(s) or []
            points = tuple((i, (given[i - 1] if i - 1 < len(given) and given[i - 1] else f"Point {i} ({TO_CONFIRM}: anchor)"))
                           for i in range(1, k + 1))
            lib.scales[s] = Scale(s, f"{k}-point rating scale", "ordinal", points, ())
    if "present01" not in lib.scales:
        lib.scales["present01"] = Scale("present01", "Present", "binary", ((0, "Absent"), (1, "Present")), ())


def study_record(study: dict, rows: list[dict], p: profile.Profile) -> dict:
    """The HuMeta study record for the dataset, from the study facts the researcher gave."""
    rec = profile.empty_record(p, modules=[m for m in study.get("modules", []) if m in profile.MODULES])
    res, st = rec["resource"], rec["study"]
    res.update({"title": study["title"].strip(), "creators": study.get("creators", []),
                "publisher": study.get("publisher") or "Knowledge Commons", "publication_year": study.get("year"),
                "resource_type": "Dataset", "keywords": study.get("keywords", []),
                "description": study.get("description", "")})
    if study.get("dataset_doi"):
        res["identifier"] = {"type": "DOI", "value": study["dataset_doi"]}
    related = [{"identifier": d, "identifier_type": "DOI", "relation": "IsSupplementTo"} for d in study.get("paper_dois", [])]
    related += [{"identifier": d, "identifier_type": "DOI", "relation": "References"} for d in study.get("source_dois", [])]
    res["related"] = related
    st["fields"] = study.get("fields") or ["education"]
    st["population"].update({"participant_roles": study.get("participant_roles", []),
                             "human_participants": "direct" if study.get("human_participants", True) else "none",
                             "sample_size": study.get("sample_size"),
                             "description": study.get("population", "")})
    st["design"]["topic"] = study.get("topic") or None
    ethics = st["ethics"]
    ethics.update({k: study[k] for k in ("human_subjects_review", "consent", "consent_for_sharing", "identifiability",
                                         "access_level", "governance_notes") if study.get(k)})
    flags = {"quasi_identifier": "indirect_identifiers", "direct_identifier": "direct_identifiers",
             "sensitive": "sensitive_information"}
    found = {flags[r["sensitivity"]] for r in included(rows) if r.get("sensitivity") in flags}
    ethics["sensitivity_flags"] = sorted(set(ethics.get("sensitivity_flags") or []) | found)
    return rec


def variable_plan(rows: list[dict], study: dict, lib: Library) -> dict:
    pl = plan_model.empty_plan()
    defs = study.get("construct_definitions", {})
    labels = []
    for r in included(rows):
        if r["construct"] != "Standard variable" and r["construct"] not in labels:
            labels.append(r["construct"])
    keys = {}
    for label in labels:
        key = plan_model.construct_key(None, label)
        keys[label] = key
        pl["constructs"].append({"id": key, "label": label, "definition": defs.get(label, ""), "framework_id": None,
                                 "shared_construct_id": study.get("shared_constructs", {}).get(label)})
    for r in included(rows):
        if r["construct"] == "Standard variable":
            base = r["standard"] if not r["standard"].startswith("race_eth_") else "race_eth"
            if base and base not in pl["standard_variables"]:
                pl["standard_variables"].append(base)
            continue
        pl["measures"].append({"construct": keys[r["construct"]], "kind": "question", "name": r["name"],
                               "label": r["label"], "text": r.get("item_text", ""),
                               "scale_id": r["scale"] if r.get("scale") in lib.scales else None,
                               "instrument_id": None, "version_id": None, "dimension_id": None, "target": ""})
    pl["framework_description"] = study.get("framework", "")
    return pl


def build_package(rows: list[dict], study: dict, lib: Library | None = None,
                  p: profile.Profile | None = None) -> dict[str, bytes]:
    """The metadata package: file name -> bytes. Raises ValueError listing what to fix first."""
    issues = problems(rows, study)
    if issues:
        raise ValueError(" ".join(issues))
    p = p or profile.load()
    lib = copy.deepcopy(lib or Library.load())
    _scales_for(rows, study.get("scale_anchors", {}), lib)
    rec = study_record(study, rows, p)
    pl = variable_plan(rows, study, lib)
    plan_issues = plan_model.problems(lib, pl)
    if plan_issues:
        raise ValueError(" ".join(plan_issues))
    rec["study"]["constructs"], _ = plan_model.merge_profile_constructs(rec["study"]["constructs"], pl)
    for label, iid in (study.get("shared_instruments") or {}).items():
        if iid and iid in lib.instruments:
            for c in rec["study"]["constructs"]:
                if (c.get("label") or "") == label:
                    c.update({"instrument_id": iid, "version_id": None, "dimension_id": None})

    book = plan_model.build_codebook(lib, pl)
    wanted = {r["name"]: r for r in included(rows)}
    keep_race = {r["standard"] for r in included(rows) if r["standard"].startswith("race_eth_")}
    book.variables[:] = [v for v in book.variables if not (v.standard_variable == "race_eth" and v.name not in keep_race)]
    for v in book.variables:
        r = wanted.get(v.name)
        if not r:
            continue
        if r["kind"] == "text":
            v.data_type = "text"
        elif r["kind"] == "numeric" and not v.values:
            v.data_type = "numeric"
        elif r["kind"] == "categorical" and not v.values:
            v.data_type = "categorical"
        if r.get("sensitivity") and r["sensitivity"] != "none":
            v.sensitivity = r["sensitivity"]
        linked = (study.get("shared_instruments") or {}).get(r["construct"])
        source = r.get("source") or (lib.instruments[linked]["name"] if linked in lib.instruments else "")
        extra = [x for x in (f"Source: {source}" if source else "", r.get("notes", ""),
                             f"Original column {r['column']}: {r['original']}") if x]
        v.notes = ". ".join(x.strip().rstrip(".") for x in [v.notes or ""] + extra if x) + "."
    original = plan_model.build_codebook
    plan_model.build_codebook = lambda _lib, _plan: book  # DDI writes the reviewed codebook
    try:
        xml = ddi.to_ddi_codebook_xml(rec, pl, lib, p)
    finally:
        plan_model.build_codebook = original

    files: dict[str, bytes] = {
        "humeta.json": json.dumps(rec, indent=2, ensure_ascii=False).encode(),
        "variable-plan.json": json.dumps(pl, indent=2, ensure_ascii=False).encode(),
        "codebook.csv": book.to_csv().encode(),
        "codebook.json": book.to_json().encode(),
        "ddi-codebook.xml": xml.encode(),
        "datacite.json": json.dumps(profile.to_datacite_json(rec, lib, p, resource_type="Dataset"), indent=2,
                                    ensure_ascii=False).encode(),
    }
    if rec["resource"].get("identifier"):
        files["datacite.xml"] = profile.to_datacite_xml(rec, lib, p, resource_type="Dataset").encode()
    files["crosswalk.csv"] = _csv([["column", "original_header", "humeta_variable"]]
                                  + [[r["column"], r["original"], r["name"]] for r in included(rows)])
    by = {v.name: v for v in book.variables}
    dictionary = [["column", "original_header", "humeta_variable", "label", "construct", "type", "values",
                   "item_wording", "sensitivity", "notes"]]
    for r in included(rows):
        v = by.get(r["name"])
        if v is None:
            continue
        dictionary.append([r["column"], r["original"], v.name, v.label, r["construct"], v.data_type,
                           "; ".join(f"{c} = {lab}" for c, lab in v.values), v.question or "", v.sensitivity, v.notes or ""])
    files["data-dictionary.csv"] = _csv(dictionary)
    files["README.md"] = readme(rec, rows, study, profile.validate(rec)).encode()
    files["START-HERE.md"] = start_here(rec).encode()
    return files


def _csv(rows: list[list]) -> bytes:
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    return out.getvalue().encode()


def zip_package(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def readme(rec: dict, rows: list[dict], study: dict, checks) -> str:
    res = rec["resource"]
    authors = "; ".join(c["name"] for c in res["creators"])
    lines = [f"# {res['title']}", "", authors + (f" ({res['publication_year']})" if res.get("publication_year") else "")]
    if res.get("identifier"):
        lines.append(f"Dataset DOI: [{res['identifier']['value']}](https://doi.org/{res['identifier']['value']})")
    for d in study.get("paper_dois", []):
        lines.append(f"Supplement to: [{d}](https://doi.org/{d})")
    lines += ["", "## About the data", "", (res.get("description") or "").strip() or "(Add a description.)", "",
              "## The metadata files", "", "Made with the [HuMeta Portal](https://humeta.streamlit.app/), following the "
              "[HuMeta profile](https://github.com/stemedplus/humeta-profile).", "", "| File | What it is |", "|---|---|"]
    lines += [f"| `{name}` | {what} |" for name, what in WHAT_YOU_GET if name != "START-HERE.md"]
    groups: dict[str, list[str]] = {}
    for r in included(rows):
        groups.setdefault(r["construct"], []).append(r["name"])
    lines += ["", "## Variables by construct", ""]
    lines += [f"* **{g}**: {', '.join(f'`{n}`' for n in names)}" for g, names in groups.items()]
    todo = [f"`{r['name']}` (column {r['column']}): {r['notes']}" for r in included(rows) if TO_CONFIRM in (r.get("notes") or "")]
    lines += ["", "## Still to confirm", ""] + ([f"* {t}" for t in todo] or ["Nothing marked."])
    sensitive = [r["name"] for r in included(rows) if r.get("sensitivity") not in (None, "", "none")]
    lines += ["", "## Sharing and privacy", ""]
    if sensitive:
        lines.append("These variables could identify participants when combined, so review them before wider sharing: "
                     + ", ".join(f"`{n}`" for n in sensitive) + ".")
    flagged = [f"{i.element}: {i.message}" for i in checks if i.severity == "error" and "ethics" in i.element]
    lines += [f"* HuMeta check: {m}" for m in flagged]
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ what to do with the files
def next_steps(rec: dict) -> list[tuple[str, str]]:
    """What to do with the package, step by step: (title, Markdown). On the page and in START-HERE.md."""
    res = rec["resource"]
    doi = (res.get("identifier") or {}).get("value", "")
    papers = [r["identifier"] for r in res.get("related", []) if r.get("relation") == "IsSupplementTo"]
    keywords = datasets.linking_keywords(rec)
    record = f"your dataset's record ([doi.org/{doi}](https://doi.org/{doi}))" if doi else "your dataset's record"
    return [
        ("Check the two files people will read",
         "Open `data-dictionary.csv` (in Excel) and `README.md` (in any text editor). Correct anything wrong and settle "
         f"everything marked **{TO_CONFIRM}** (listed under *Still to confirm* in the README). These two files are how "
         "other researchers will understand your data."),
        ("Check the data file before sharing it",
         "Delete the columns you unticked in HuMeta (names, emails, student numbers) and remove or explain summary "
         "rows. If the README lists variables that could identify people, share a version without them or restrict "
         "access to the files."),
        ("Upload three files next to your data",
         f"Already deposited? On {record}, add `README.md`, `data-dictionary.csv`, and `ddi-codebook.xml`. On Knowledge "
         "Commons: open the record, choose **New version** (or **Edit** if it isn't published yet), upload the files, "
         "keep the data file, and publish. Not deposited yet (published or not)? "
         f"[Start a deposit in the STEMEd+ Data collection]({datasets.DATA_DEPOSIT_URL}) and upload the data with these "
         "three files; the deposit gives the data a DOI to cite in your paper."),
        ("Fill in the record's form",
         "Paste the README's *About the data* text as the description. "
         + (f"Under **Related works**, add the paper's DOI ({', '.join(papers)}) as *Is supplement to*. " if papers
            else "Once the paper is out, add its DOI under **Related works** as *Is supplement to*. ")
         + ("Under **Keywords**, add these exactly; they link your data to other studies of the same constructs and "
            "instruments in HuMeta: " + ", ".join(f"`{k}`" for k in keywords) + "." if keywords
            else "Tip: linking a construct to a HuMeta Library construct (Step 4) gives you HuMeta keywords that connect "
                 "your data to other studies of it.")),
        ("Put it in the STEMEd+ Commons Library",
         f"If the record isn't in the [STEMEd+ Data collection]({datasets.DATA_COLLECTION_URL}) yet, submit it to the "
         "collection from the record's page, so HuMeta's Module 6 lists it beside related datasets."),
        ("Keep the rest",
         "`humeta.json` and `variable-plan.json` are your HuMeta project: open them in Module 1 and Module 2 to change "
         "anything later. `datacite.json`/`.xml` are for repositories that take DataCite metadata (Knowledge Commons "
         "makes its own from the form). `codebook.csv` and `crosswalk.csv` help anyone re-analyzing the data; upload "
         "them too if you like. Other archives (ICPSR, Dataverse, OSF) accept `ddi-codebook.xml` as documentation."),
    ]


def start_here(rec: dict) -> str:
    """START-HERE.md: the steps, for the researcher (not for upload)."""
    lines = ["# Start here: what to do with these files", "",
             "For you, not for upload. Made by the HuMeta Portal, Module 7.", ""]
    lines += [f"{n}. **{t}.** {b}\n" for n, (t, b) in enumerate(next_steps(rec), 1)]
    return "\n".join(lines)


# ------------------------------------------------------------------ new to the Library
def library_additions(rows: list[dict], study: dict, lib: Library | None = None) -> dict:
    """What this dataset could add to the HuMeta Library, as one suggestion file for maintainers to review.

    * constructs: the dataset's own constructs (not linked to a shared construct), with definitions;
    * instruments: each source scale named in the review table, with its items' wording and response scale;
    * scales: rating scales with their anchors;
    * variable_names: the HuMeta names the researcher chose, for the shared naming guide.
    Only metadata: no data rows."""
    lib = lib or Library.load()
    defs = study.get("construct_definitions", {})
    shared = study.get("shared_constructs", {})
    groups: dict[str, list[dict]] = {}
    for r in included(rows):
        if r["construct"] not in ("Standard variable", "Free-text answers", "Other measures", ""):
            groups.setdefault(r["construct"], []).append(r)
    constructs = [{"label": g, "definition": defs.get(g, ""), "variables": [r["name"] for r in rs]}
                  for g, rs in groups.items() if not shared.get(g)]
    instruments: dict[str, dict] = {}
    linked = {g for g, i in (study.get("shared_instruments") or {}).items() if i}
    for r in included(rows):
        if r["construct"] in linked or match_instrument([r.get("source", "")], lib):
            continue  # already in the Library
        if r.get("source") and r.get("item_text"):
            inst = instruments.setdefault(r["source"], {"name": r["source"], "construct": r["construct"],
                                                        "response_scale": r.get("scale", ""), "items": []})
            inst["items"].append({"variable": r["name"], "text": r["item_text"]})
    anchors = study.get("scale_anchors", {})
    scales = [{"id": s, "points": anchors.get(s, [])} for s in sorted({r["scale"] for r in included(rows)
                                                                        if re.fullmatch(r"likert\d", r.get("scale") or "")})]
    return {"recommendation": "additions", "format_version": 1,
            "submitted_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "name": study.get("title", "").strip(), "dataset_doi": study.get("dataset_doi", ""),
            "paper_dois": study.get("paper_dois", []), "constructs": constructs,
            "instruments": list(instruments.values()), "scales": scales,
            "variable_names": [{"name": r["name"], "label": r["label"], "construct": r["construct"]} for r in included(rows)],
            "item_text_note": "Item wording as published in the paper. Check the source instrument's license before "
                              "adding item text to the Library."}


def additions_problems(rec: dict) -> list[str]:
    if not (rec["constructs"] or rec["instruments"] or rec["scales"]):
        return ["Nothing new for the Library: every construct and instrument is already in it."]
    return []
