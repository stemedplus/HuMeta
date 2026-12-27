# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The HuMeta measures template (Module 7): how a study's data columns relate to what it measured.

A study measures **constructs**. Each construct is measured by a **measure** (a published instrument, cited by DOI
or reference, or items written for THIS STUDY). A measure is made of **items**, and each item has **response
options**. A **derived score** is calculated from items, with a definition of how. The template lays this out in
three linked sheets, pre-filled from the researcher's own data file so they correct rather than type:

1. **Constructs**: construct, one-sentence definition.
2. **Measures**: measure, the construct it measures, reference (DOI or citation, or THIS STUDY), the usual
   response options.
3. **Columns**: one row per data column: what it is (item, derived score, participant ID, demographic, other, or
   leave out), its measure, item number, item wording, response options (if different from the measure's), and for
   a derived score how it is calculated.

:func:`make_template` writes the workbook; :func:`read_template` reads a filled one back and reports problems;
:func:`apply_template` turns it into Module 7's column proposals. No Streamlit here.
"""

from __future__ import annotations

import io
import re

from oem import naming

THIS_STUDY = "THIS STUDY"
#: What a data column can be. Items, codes, and rubric criteria belong to a measure and have response options;
#: a score is calculated from a measure's items, and a theme is built from codes.
KINDS = ["Item", "Code", "Rubric criterion", "Open response", "Score", "Theme", "Participant ID", "Demographic",
         "Other", "Leave out"]
MEASURED_KINDS = {"Item", "Code", "Rubric criterion", "Open response"}
OPTION_KINDS = {"Item", "Code", "Rubric criterion"}
DERIVED_KINDS = {"Score", "Theme"}
MEASURES_SHEET, ITEMS_SHEET = "Measures", "Items"
#: HuMeta's groups that are demographics, not measures (named by oem.published.GROUPS)
DEMOGRAPHIC_GROUPS = {"Gender", "Race and ethnicity", "College or major", "Language", "Year in school"}
NOT_MEASURES = DEMOGRAPHIC_GROUPS | {"Standard variable", "Derived scores", "Other measures", "Free-text answers", ""}
PLACEHOLDER = "✏️ Name this measure"
MEASURE_HEAD = ["Construct", "Construct definition (one sentence)", "Measure", "Kind of measure",
                "Reference (DOI, citation, or THIS STUDY)", "Measure score: how it is determined",
                "Score details (reverse-scored items, weights, factor model, how codes form themes)",
                "Score column in your data (if any)"]
#: How a measure's overall score (or result) is determined
SCORE_METHODS = ["Sum of items", "Mean of items", "Factor score", "IRT or Rasch score", "Count of codes present",
                 "Qualitative theme(s)", "Rubric total or level", "Other (describe in details)",
                 "No overall score (items used separately)"]
NEEDS_DETAILS = {"Factor score", "IRT or Rasch score", "Qualitative theme(s)", "Rubric total or level",
                 "Other (describe in details)"}
ITEM_HEAD = ["Column", "What is this column?", "Header in your data", "Measure", "Construct (fills in)",
             "Item or code number", "Wording (item), definition (code), or description",
             "Response options (code = label; code = label)", "Score or theme: how it is calculated or built",
             "Time point (if repeated: pre, post, mid, fu, t1 … t6)"]
#: Items sheet fields, by header (older templates had another order: reading goes by the header row)
ITEM_FIELDS = {"column": "column", "what is this column?": "kind", "header in your data": "header",
               "measure": "measure", "construct (fills in)": "construct", "item or code number": "number",
               "wording (item), definition (code), or description": "wording",
               "response options (code = label; code = label)": "options",
               "score or theme: how it is calculated or built": "calculation",
               "time point (if repeated: pre, post, mid, fu, t1 … t6)": "timepoint"}
LISTS_SHEET = "Dropdown choices"
#: The kinds of measure: the HuMeta profile's data collection methods, the list Module 1 uses (id, label)
METHODS = [
    ("survey", "Survey or questionnaire"), ("assessment", "Test or assessment"), ("interview", "Interview"),
    ("focus_group", "Focus group"), ("observation", "Observation (non-participant)"),
    ("ethnography", "Ethnography / participant observation"), ("diaries", "Diaries, journals, or reflective writing"),
    ("recording", "Audio or video recording"), ("visual_methods", "Visual or arts-based methods (e.g., photo "
     "elicitation, photovoice, drawing)"), ("artifacts", "Work samples, documents, or artifacts produced by "
     "participants (e.g., student work)"), ("experiment", "Experiment (laboratory, field, or web-based)"),
    ("archival_research", "Archival research"), ("corpus_collection", "Assembling a corpus of texts, images, or media"),
    ("web_platform_data", "Web or platform data collection"), ("learning_analytics", "Learning analytics or system "
     "log data"), ("institutional_records", "Institutional or administrative records"),
    ("practice_based", "Practice-based or creative making"), ("other_method", "Other"),
]
METHOD_BY_LABEL = {label.lower(): mid for mid, label in METHODS} | {mid: mid for mid, _ in METHODS}
HELP = [
    ("Describe your measures in two steps", ""),
    ("", "Construct  →  Measure  →  Items  →  Response options"),
    ("", ""),
    ("Step 1 · Measures",
     "One row per measure. Construct: what you measured, with a one-sentence definition. Measure: what you used to "
     "measure it (a survey or scale, an interview coding scheme, an observation protocol, a rubric, drawing codes). "
     "Kind of measure: pick from the list. Reference: the DOI or citation of a published measure, or THIS STUDY if "
     "your team made it. Two measures of one construct? Use two rows with the same construct.\n"
     "Measure score: how the measure's overall result is determined: the sum or mean of its items, a factor score, an "
     "IRT or Rasch score, a count of codes present, qualitative themes, a rubric total, or no overall score. Score "
     "details: what someone needs to reproduce it, e.g. Mean of items 1-21; items 3, 11, 12 reverse-scored; or "
     "Two-factor CFA, loadings in Table 2 of the paper; or Themes built from codes by two coders, agreement 0.82. "
     "Score column: the column in your data that holds the score, if there is one."),
    ("Step 2 · Items",
     "One row per column of your data, already listed. Pick each column's Measure (its construct fills in). Then say "
     "what the column is and give its wording and response options:\n"
     "• Item: a question or prompt. Wording: the item as participants saw it. Response options: e.g. 1 = Strongly "
     "agree; 2 = Agree; 3 = Disagree; 4 = Strongly disagree.\n"
     "• Code: a category applied when coding interviews, observations, drawings, or other work. Definition: what "
     "counts, e.g. a river, stream, or creek is drawn. Response options: e.g. 0 = Absent; 1 = Present.\n"
     "• Rubric criterion: a criterion scored at levels, e.g. 0 = Missing; 1 = Emerging; 2 = Proficient.\n"
     "• Open response: free text, such as an answer to an open question or a quote.\n"
     "  Answers that are numbers or letters? Describe them in Response options, e.g. Number of hours per week, "
     "or A = Very close; B = Close; ... (letter codes are kept as written).\n"
     "• Score: calculated from a measure's items. Say how, e.g. Mean of items 1-21, items 3, 11, 12 reverse-scored.\n"
     "• Theme: built from codes (qualitative). Say how, e.g. Present if Peer support or Faculty support is coded.\n"
     "• Participant ID, Demographic, Other, or Leave out (not shared): no measure needed."),
    ("", ""),
    ("Tips",
     "Rows starting ✏️ Name this measure are columns HuMeta thinks belong together: give the measure its real name "
     "and its construct (the Items sheet follows). Gender, race and ethnicity, and similar columns are Demographics, "
     "not measures. "
     "HuMeta filled in what it could from your column names and any document you uploaded: correct it. Response "
     "options show the values found in your data (e.g. 1 = ; 2 = ; 3 = ; 4 =): add the labels. Copy a filled "
     "Response options cell down to items that share it. Save as .xlsx and upload it to Module 7."),
    ("", ""),
    ("Examples",
     "Survey: Environmental connectedness → Connectedness to Nature Scale (Survey; 10.1016/j.jenvp.2004.10.001) → items "
     "CN_1 … CN_14, each 1 = Strongly agree … 5 = Strongly disagree → Score: EC = mean of the items.\n"
     "Interview: Sense of belonging → Belonging coding scheme (Interview; THIS STUDY) → codes Peer support, Faculty "
     "support, Isolation, each 0 = Absent; 1 = Present → Theme: Support = Peer or Faculty support coded.\n"
     "Drawings: Natural environment model → Drawing codes (Visual or arts-based methods; THIS STUDY) → codes River, "
     "Plants, Animals → Score: NaturalSum = number of natural features coded.\n"
     "Observation: Instructor practices → COPUS (Observation; DOI) → codes Lec, PQ, CQ per 2-minute interval, 0/1."),
]


# ------------------------------------------------------------------ writing
def make_template(rows: list[dict], groups: dict[str, dict] | None = None, doc: dict | None = None,
                  observed: dict[str, list[str]] | None = None) -> bytes:
    """The workbook, pre-filled from Module 7's proposals (one per data column), group definitions, the researcher's
    own constructs-measures-items document (:func:`read_document`), and the values found in each column."""
    if doc and (doc.get("items") or doc.get("measures")):
        rows = _rows_from_document(rows, doc)
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    groups, doc, observed = groups or {}, doc or {}, observed or {}
    wb = Workbook()
    ws = wb.active
    ws.title = "Start here"
    for r in HELP:
        ws.append(list(r))
    ws["A1"].font = Font(bold=True, size=14)
    ws["B2"].font = Font(bold=True, size=13)
    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 120
    for row in ws.iter_rows(min_row=3):
        row[0].font = Font(bold=True)
        row[1].alignment = Alignment(wrap_text=True, vertical="top")

    head = PatternFill("solid", fgColor="E8EEF7")
    auto = PatternFill("solid", fgColor="F3F3F3")
    labels = {mid: label for mid, label in METHODS}
    doc_measures = doc.get("measures") or {}
    measures = list(doc_measures)
    # HuMeta's own groups of columns become placeholder measures, plainly marked for the researcher to name
    placeholder: dict[str, str] = {}
    for g in dict.fromkeys(r.get("construct") or "" for r in rows if r.get("include")):
        if g in NOT_MEASURES or g in doc_measures:
            continue
        members = [r for r in rows if r.get("construct") == g and r.get("include")]
        span = members[0]["column"] + (f"–{members[-1]['column']}" if len(members) > 1 else "")
        ends = members[0]["original"] + (f" … {members[-1]['original']}" if len(members) > 1 else "")
        placeholder[g] = f"{PLACEHOLDER} (columns {span}: {ends})"[:120]
        measures.append(g)

    ms = wb.create_sheet(MEASURES_SHEET)
    ms.append(MEASURE_HEAD)
    measure_row: dict[str, int] = {}
    for g in measures:
        dm = doc_measures.get(g) or {}
        members = [r for r in rows if r.get("construct") == g]
        construct = dm.get("construct") or g
        definition = (doc.get("constructs") or {}).get(construct) or (groups.get(g) or {}).get("definition", "")
        method = METHOD_BY_LABEL.get((dm.get("method") or "").lower()) or _method_guess(dm.get("method") or (g if dm else ""))
        reference = dm.get("reference") or next((r.get("source") for r in members if r.get("source")), "")
        if g in placeholder:  # HuMeta's guess: the researcher names the measure and its construct
            construct = ""
        ms.append([construct, definition, placeholder.get(g, g), labels.get(method, ""), reference,
                   dm.get("score", ""), dm.get("score_details", ""), ""])
        measure_row[g] = ms.max_row

    its = wb.create_sheet(ITEMS_SHEET)
    its.append(ITEM_HEAD)
    for i, r in enumerate(rows, start=2):
        hit = r.get("_doc")
        kind = hit["kind"] if hit else (
            "Participant ID" if r.get("standard") == "participant_id" else
            "Demographic" if r.get("standard") or r.get("construct") in DEMOGRAPHIC_GROUPS else
            "Leave out" if not r.get("include") else
            "Score" if r.get("construct") == "Derived scores" else
            "Open response" if r.get("kind") == "text" else
            "Other" if r.get("construct") in ("Other measures", "") else
            "Code" if r.get("kind") == "binary" and not r.get("group_question") else "Item")
        measured = kind in MEASURED_KINDS
        number = (hit or {}).get("number") or (_guess_number(r["original"]) if kind == "Item" else "")
        wording = re.sub(r"\s*\[[^\]]*\]$", "", r.get("item_text") or "") if kind in ("Item", "Code") else ""
        options = (hit or {}).get("options") or (_options_text(r, observed.get(r["original"])) if kind in OPTION_KINDS
                                                 else "")
        # a formula pointing at the measure's row, so renaming the measure renames it here too
        measure = f"={MEASURES_SHEET}!$C${measure_row[r['construct']]}" if measured and r["construct"] in measure_row else ""
        its.append([r["column"], kind, r["original"], measure,
                    f'=IFERROR(INDEX({MEASURES_SHEET}!$A:$A,MATCH(D{i},{MEASURES_SHEET}!$C:$C,0)),"")',
                    number, wording, options, ""])
        its.cell(row=i, column=5).fill = auto

    # the menus' choices: a sheet HuMeta needs, hidden, that says what it is if someone opens it
    lists = wb.create_sheet(LISTS_SHEET)
    lists.append(["HuMeta uses this sheet for the template's dropdown menus. You don't need to look at it or change it."])
    lists.append(["Kinds of measure (Module 1)", "What a column can be", "Measure scores", "Columns in your data"])
    headers = [r["original"] for r in rows]
    for i in range(max(len(METHODS), len(KINDS), len(SCORE_METHODS), len(headers))):
        lists.append([METHODS[i][1] if i < len(METHODS) else None, KINDS[i] if i < len(KINDS) else None,
                      SCORE_METHODS[i] if i < len(SCORE_METHODS) else None, headers[i] if i < len(headers) else None])
    lists["A1"].font = Font(bold=True, color="9C0006")
    lists.sheet_state = "hidden"
    ref = lambda col, n: f"='{LISTS_SHEET}'!${col}$3:${col}${n + 2}"  # noqa: E731

    # scores and themes stand out (yellow), as do columns left out (grey), whatever the researcher picks
    from openpyxl.formatting.rule import FormulaRule
    span = f"A2:J{len(rows) + 201}"
    its.conditional_formatting.add(span, FormulaRule(formula=['OR($B2="Score",$B2="Theme")'],
                                                    fill=PatternFill("solid", fgColor="FFF2CC"), font=Font(bold=True)))
    its.conditional_formatting.add(span, FormulaRule(formula=['$B2="Leave out"'],
                                                    fill=PatternFill("solid", fgColor="EDEDED"),
                                                    font=Font(color="808080", italic=True)))
    for sheet, widths in ((ms, [32, 60, 36, 40, 44, 30, 60, 30]), (its, [8, 18, 32, 32, 28, 10, 60, 50, 50, 22])):
        for i, w in enumerate(widths):
            sheet.column_dimensions[chr(65 + i)].width = w
        for cell in sheet[1]:
            cell.font, cell.fill = Font(bold=True), head
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        sheet.freeze_panes = "A2"
    last = max(len(rows) + 1, 2) + 200
    methods = DataValidation(type="list", formula1=ref("A", len(METHODS)), allow_blank=True)
    ms.add_data_validation(methods)
    methods.add("D2:D300")
    scores = DataValidation(type="list", formula1=ref("C", len(SCORE_METHODS)), allow_blank=True)
    ms.add_data_validation(scores)
    scores.add("F2:F300")
    score_cols = DataValidation(type="list", formula1=ref("D", max(len(headers), 1)), allow_blank=True)
    ms.add_data_validation(score_cols)
    score_cols.add("H2:H300")
    kinds = DataValidation(type="list", formula1=ref("B", len(KINDS)), allow_blank=True)
    its.add_data_validation(kinds)
    kinds.add(f"B2:B{last}")
    measure_list = DataValidation(type="list", formula1=f"={MEASURES_SHEET}!$C$2:$C$300", allow_blank=True)
    its.add_data_validation(measure_list)
    measure_list.add(f"D2:D{last}")
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _rows_from_document(rows: list[dict], doc: dict) -> list[dict]:
    """Proposals with the document's measures, wording, and numbers applied, for pre-filling."""
    matches = match_document(rows, doc)
    out = []
    for r in rows:
        r = dict(r)
        hit = matches.get(r["original"])
        if hit:
            r["construct"] = hit["measure"]
            r["item_text"] = hit["wording"]
            r["_doc"] = hit
        out.append(r)
    return out


def _method_guess(text: str) -> str:
    """A kind of measure from words in the document: 'semi-structured interview protocol' -> interview."""
    low = (text or "").lower()
    for word, mid in (("focus group", "focus_group"), ("interview", "interview"), ("observ", "observation"),
                      ("drawing", "visual_methods"), ("photo", "visual_methods"), ("rubric", "artifacts"),
                      ("artifact", "artifacts"), ("work sample", "artifacts"), ("journal", "diaries"),
                      ("diar", "diaries"), ("test", "assessment"), ("inventory", "assessment"),
                      ("assessment", "assessment"), ("survey", "survey"), ("questionnaire", "survey"),
                      ("scale", "survey")):
        if word in low:
            return mid
    return ""


def _guess_number(header: str):
    found = re.findall(r"\d{1,3}", re.sub(r"\(.*?\)", "", header or ""))
    return int(found[-1]) if found else ""


def _options_text(r: dict, values: list[str] | None = None) -> str:
    """Pre-filled response options: checklists and codes get labels; rating items get the values found, to label."""
    if r.get("kind") == "binary":
        return "0 = Not selected; 1 = Selected" if r.get("group_question") else "0 = Absent; 1 = Present"
    nums = sorted({int(float(v)) for v in values or [] if re.fullmatch(r"-?\d+(\.0+)?", str(v).strip())})
    if nums and len(nums) <= 11:
        return "; ".join(f"{n} = " for n in nums)
    return ""


# ------------------------------------------------------------------ reading
def parse_options(text: str) -> list[tuple[int, str]]:
    """'1 = Strongly agree; 2 = Agree' -> [(1, 'Strongly agree'), (2, 'Agree')]. Also '1: x, 2: y' and line breaks."""
    out = []
    for part in re.split(r"[;\n]|,\s*(?=-?\d+\s*[=:])", (text or "")[:MAX_OPTIONS_TEXT]):
        option = _code_and_label(part)
        if option and option[1]:
            out.append(option)
    return out


#: Longest answer-options cell read; a real one is a few hundred characters
MAX_OPTIONS_TEXT = 5000


def _code_and_label(part: str) -> tuple[int, str] | None:
    """'2 = Agree' -> (2, 'Agree'); also '2: Agree', '2 - Agree', '2 – Agree'. None if it doesn't start with a code.

    Read character by character rather than with a regular expression, so no input can make it slow
    (CodeQL: polynomial regular expression)."""
    text = part.strip()
    i = 1 if text.startswith("-") else 0
    j = i
    while j < len(text) and text[j].isascii() and text[j].isdigit():
        j += 1
    if j == i:
        return None
    k = j
    while k < len(text) and text[k].isspace():
        k += 1
    if k == len(text) or text[k] not in "=:-–":
        return None
    return int(text[:j]), text[k + 1:].strip()


def unlabelled_options(text: str) -> list[str]:
    """Codes written without a label: '1 = ; 2 = Agree' -> ['1']."""
    return re.findall(r"(?:^|;)\s*(-?\d+)\s*[=:]\s*(?=;|$)", (text or "")[:MAX_OPTIONS_TEXT])


def _cell(v) -> str:
    return "" if v is None else str(v).strip()


def read_template(data: bytes) -> tuple[dict, list[str]]:
    """(template, problems) from a filled workbook. The template: constructs {name: definition}, measures {name:
    {construct, definition, method, reference}}, columns [{column, header, kind, measure, number, wording, options,
    calculation}]."""
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(data), data_only=True)
        formulas = load_workbook(io.BytesIO(data))
    except Exception:  # noqa: BLE001 - shown as a problem
        return {}, ["HuMeta couldn't open that file. Upload the template as an Excel (.xlsx) file."]
    missing = [n for n in (MEASURES_SHEET, ITEMS_SHEET) if n not in wb.sheetnames]
    if missing:
        return {}, [f"This isn't the HuMeta measures template: it has no sheet called {', '.join(missing)}. "
                    "Download the template from Module 7 and fill it in."]
    rows = lambda name, n: [(([_cell(v) for v in r]) + [""] * n)[:n]  # noqa: E731
                            for r in wb[name].iter_rows(min_row=2, values_only=True) if any(_cell(v) for v in r)]
    constructs, measures, problems = {}, {}, []
    for construct, definition, measure, method_text, reference, score, score_details, score_column in \
            rows(MEASURES_SHEET, 8):
        name = measure or construct
        if not name:
            continue
        if definition and not constructs.get(construct):
            constructs[construct] = definition
        constructs.setdefault(construct, "")
        measures[name] = {"construct": construct, "definition": definition, "method_text": method_text,
                          "method": METHOD_BY_LABEL.get(method_text.lower(), "") if method_text else "",
                          "reference": reference, "options": "", "score": score, "score_details": score_details,
                          "score_column": score_column}
        where = f"Measures: '{name}'"
        if name.startswith(PLACEHOLDER):
            problems.append(f"{where}: give this measure its name (what you used, e.g. Connectedness to Nature Scale or "
                            "Drawing codes). Its items on the Items sheet follow the new name automatically.")
        if not construct:
            problems.append(f"{where}: say which construct it measures.")
        if not reference:
            problems.append(f"{where}: give a reference (a DOI or citation, or {THIS_STUDY}).")
        if not method_text:
            problems.append(f"{where}: choose its kind of measure (survey, interview, observation, ...).")
        if not score:
            problems.append(f"{where}: say how its measure score is determined (sum or mean of items, factor score, "
                            "themes, ... or no overall score).")
        elif score not in SCORE_METHODS:
            problems.append(f"{where}: '{score}' isn't one of the ways a measure score is determined; choose from the "
                            "dropdown.")
        elif score in NEEDS_DETAILS and not score_details:
            problems.append(f"{where}: describe how the {score.lower()} is determined in Score details.")
        elif not measures[name]["method"]:
            problems.append(f"{where}: '{method_text}' isn't on the list of kinds of measure; choose from the dropdown.")
    for construct, definition in constructs.items():
        if construct and not definition:
            problems.append(f"Measures: give the construct '{construct}' a one-sentence definition.")
    columns = []
    # a measure cell that still holds HuMeta's formula (=Measures!$C$5) and no saved value: look the name up
    measure_names = {i: _cell(r[2]) for i, r in enumerate(wb[MEASURES_SHEET].iter_rows(values_only=True), start=1)}
    heads = [_cell(v).lower() for v in next(wb[ITEMS_SHEET].iter_rows(max_row=1, values_only=True))]
    at = {ITEM_FIELDS[h]: i for i, h in enumerate(heads) if h in ITEM_FIELDS}
    if not {"header", "kind", "measure"} <= set(at):
        return {}, ["The Items sheet's header row has been changed. Download a fresh template from Module 7."]
    item_rows = [r for r in formulas[ITEMS_SHEET].iter_rows(min_row=2) if any(_cell(c.value) for c in r)]
    width = len(heads)
    for got, raw in zip(rows(ITEMS_SHEET, width), item_rows):
        f = _cell(raw[at["measure"]].value) if len(raw) > at["measure"] else ""
        m = re.fullmatch(rf"={MEASURES_SHEET}!\$?C\$?(\d+)", f)
        value = lambda field: got[at[field]] if field in at else ""  # noqa: E731
        measure = value("measure") or (measure_names.get(int(m.group(1)), "") if m else "")
        c = {"column": value("column"), "header": value("header"), "kind": value("kind") or "Item", "measure": measure,
             "number": value("number"), "wording": value("wording"), "options": value("options"),
             "calculation": value("calculation"), "timepoint": value("timepoint").lower()}
        column, header, kind, number, wording, options, calculation = (c[k] for k in (
            "column", "header", "kind", "number", "wording", "options", "calculation"))
        columns.append(c)
        where = f"Items: {column} ({header})"
        if c["kind"] not in KINDS:
            problems.append(f"{where}: 'What is this column?' must be one of {', '.join(KINDS)}.")
            continue
        if c["timepoint"] and c["timepoint"] not in naming.TIMEPOINT_SUFFIXES:
            problems.append(f"{where}: time point '{c['timepoint']}' should be one of "
                            f"{', '.join(naming.TIMEPOINT_SUFFIXES)}.")
        what = c["kind"].lower()
        if c["kind"] in MEASURED_KINDS:
            if not measure and c["kind"] != "Open response":  # an open question may stand on its own
                problems.append(f"{where}: pick its measure.")
            elif measure and measure not in measures:
                problems.append(f"{where}: measure '{measure}' isn't on the Measures sheet.")
            if not wording and c["kind"] != "Open response":
                problems.append(f"{where}: give the {what}'s " + {"item": "wording", "code": "definition"}.get(
                    what, "description") + ".")
        if c["kind"] in OPTION_KINDS:
            if not options:
                problems.append(f"{where}: give its response options (code = label; code = label).")
            elif unlabelled_options(options):
                problems.append(f"{where}: add labels to the response options ({options.strip()}).")
            elif not parse_options(options) and re.search(r"(?:^|;)\s*-?\d+\s*[=:]", options):
                problems.append(f"{where}: write response options as code = label; code = label.")
            # anything else (e.g. "Number of hours per week", or letter codes "A = ...; B = ...") is kept as a
            # description of the answers
        if c["kind"] in DERIVED_KINDS:
            if not calculation:
                problems.append(f"{where}: say how the {what} is " + ("calculated." if what == "score" else "built."))
            if measure and measure not in measures:
                problems.append(f"{where}: measure '{measure}' isn't on the Measures sheet.")
    headers = {c["header"] for c in columns}
    for name, m in measures.items():
        if m["score_column"] and m["score_column"] not in headers:
            problems.append(f"Measures: '{name}': score column '{m['score_column']}' isn't a column of your data.")
    return {"constructs": constructs, "measures": measures, "columns": columns}, problems


def is_doi(reference: str) -> str:
    m = re.search(r"10\.\d{4,9}/\S+", reference or "")
    return m.group(0).rstrip(".,;)") if m else ""


# ------------------------------------------------------------------ into Module 7
def _slug(text: str) -> str:
    clean = re.sub(r"\s+", " ", re.sub(r"\(.*?\)", "", text or "")).strip() or (text or "")
    return naming.slugify(clean, naming.MAX_LENGTH)


def match_columns(rows: list[dict], template: dict, lib=None) -> dict[str, dict]:
    """Which template row describes each data column: {data header: template column}. The data may be the original
    file or the copy with HuMeta names (as in the package), so a template row matches its column by header, by the
    header written as a HuMeta name, by the name HuMeta gives it, as the participant ID, or (for write-in "Other"
    columns) by order."""
    cols = list(template.get("columns") or [])
    out: dict[str, dict] = {}
    used: set[int] = set()
    headers = [r["original"] for r in rows]

    def take(h, i):
        out[h] = cols[i]
        used.add(i)

    exact = {c["header"]: i for i, c in enumerate(cols)}
    for h in headers:
        if h in exact and exact[h] not in used:
            take(h, exact[h])
    slugs: dict[str, int] = {}
    for i, c in enumerate(cols):
        slugs.setdefault(_slug(c["header"]), i)
        slugs.setdefault(c["header"].strip().lower(), i)
    for h in headers:
        if h not in out:
            i = slugs.get(h.strip().lower(), slugs.get(_slug(h)))
            if i is not None and i not in used:
                take(h, i)
    if len(out) < len(headers) and lib is not None:  # the names HuMeta would give the template's headers
        try:
            import pandas as pd

            from oem import published as PD
            names = PD.suggest(pd.DataFrame([["1"] * len(cols)] * 3, columns=PD.unique_headers([c["header"] for c in cols])),
                               "", lib)
            by_name = {r["name"]: i for i, r in enumerate(names)}
            for h in headers:
                i = by_name.get(h)
                if h not in out and i is not None and i not in used:
                    take(h, i)
        except Exception:  # noqa: BLE001 - the other ways still apply
            pass
    ids = [i for i, c in enumerate(cols) if c["kind"] == "Participant ID" and i not in used]
    for r in rows:
        if ids and r["original"] not in out and (r.get("standard") == "participant_id" or r["original"] == "participant_id"):
            take(r["original"], ids.pop(0))
    others = [i for i, c in enumerate(cols) if i not in used and _slug(c["header"]).startswith("other")]
    for h in headers:
        if others and h not in out and h.lower().startswith("other"):
            take(h, others.pop(0))
    place = {id(c): i for i, c in enumerate(cols)}
    return dict(sorted(out.items(), key=lambda kv: place[id(kv[1])]))  # in the template's order


def apply_template(rows: list[dict], template: dict, lib=None) -> tuple[list[dict], dict]:
    """(rows, study additions): Module 7's proposals with the template's answers applied.

    Each column takes its measure's construct, the item wording, and the response options (as a scale made for the
    study); derived scores keep their calculation in the notes; columns to leave out are unticked. The study
    additions are construct definitions, published instruments by DOI (or Library instrument, matched by DOI), item
    numbers, and the study's response scales."""
    from oem.catalog import library_dois
    by_header = match_columns(rows, template, lib)
    to_data = {c["header"]: h for h, c in by_header.items()}  # template header -> the data's column
    template = {**template, "columns": [{**c, "header": h} for h, c in by_header.items()],
                "measures": {n: {**m, "score_column": to_data.get(m.get("score_column", ""), m.get("score_column", ""))}
                             for n, m in (template.get("measures") or {}).items()}}
    measures, constructs = template.get("measures") or {}, template.get("constructs") or {}
    doi_to_library = library_dois(lib) if lib is not None else {}
    scales: dict[str, list[tuple[int, str]]] = {}
    study = {"construct_definitions": dict(constructs), "instrument_dois": {}, "shared_instruments": {},
             "item_numbers": {}, "custom_scales": scales, "measure_references": {},
             "data_collection_methods": list(dict.fromkeys(m["method"] for m in measures.values() if m.get("method"))),
             "measure_methods": {m["construct"] or name: m["method"] for name, m in measures.items() if m.get("method")},
             "measure_scores": {name: {"construct": m["construct"] or name, "method": m.get("score", ""),
                                       "details": m.get("score_details", ""), "column": m.get("score_column", "")}
                                for name, m in measures.items() if m.get("score")}}
    score_of = {m["score_column"]: (name, m) for name, m in measures.items() if m.get("score_column")}

    def scale_for(text: str) -> str:
        points = parse_options(text)
        if not points:
            return ""
        sid = "resp_" + naming.slugify("_".join(lab for _, lab in points), 20)
        scales.setdefault(sid, points)
        return sid

    per_construct: dict[str, int] = {}
    for m in measures.values():
        per_construct[m["construct"]] = per_construct.get(m["construct"], 0) + 1
    links: dict[str, dict] = {}  # measure -> its published instrument (each item carries its own)
    for name, m in measures.items():
        construct = m["construct"] or name
        ref = m["reference"]
        study["measure_references"][name] = ref
        doi = is_doi(ref)
        if doi and doi.lower() in doi_to_library:
            links[name] = {"instrument_id": doi_to_library[doi.lower()]}
            if per_construct.get(m["construct"]) == 1:  # one measure: the construct's instrument
                study["shared_instruments"][construct] = doi_to_library[doi.lower()]
        elif doi:
            links[name] = {"instrument_doi": doi, "instrument_name": name}
            study["instrument_dois"][name] = {"doi": doi, "name": name}
    out = []
    for r in rows:
        r = dict(r)
        c = by_header.get(r["original"])
        if r["original"] in score_of:  # the measure's score column
            name, m = score_of[r["original"]]
            own = ((c or {}).get("calculation") or "").strip().rstrip(".")
            if own.lower().startswith("the measure score"):  # the template's prefilled placeholder
                own = ""
            how = "" if m["score"].lower().startswith("other") and m.get("score_details") else m["score"]
            parts = [own] if own else [how, (m.get("score_details") or "").strip().rstrip(".")]
            r.update(include=True, construct=m["construct"] or name, scale="", kind="numeric", measure_kind="Score",
                     notes=f"Measure score of {name}: " + ". ".join(x for x in parts if x) + ".")
            out.append(r)
            continue
        if c:
            kind = c["kind"]
            if kind == "Leave out":
                r["include"] = False
            elif kind in MEASURED_KINDS:
                m = measures.get(c["measure"]) or {}
                r["construct"] = m.get("construct") or c["measure"] or "Open responses"
                r["measure_kind"] = kind
                r["item_text"] = (f"Code: {c['wording']}" if kind == "Code" and c["wording"] else
                                  f"Rubric criterion: {c['wording']}" if kind == "Rubric criterion" and c["wording"]
                                  else c["wording"] or r.get("item_text", ""))
                r["item_text_from_group"] = False
                options = c["options"] or ("0 = Absent; 1 = Present" if kind == "Code" else "")
                sid = scale_for(options) if kind != "Open response" else ""
                if sid:
                    r["scale"] = sid
                elif options and kind != "Open response":  # answers described in words: a number, letters, ...
                    r["scale"] = ""
                    r["notes"] = f"Responses: {options.strip().rstrip('.')}."
                if kind == "Open response":
                    r["kind"], r["scale"], r["sensitivity"] = "text", "", "quasi_identifier"
                    r["notes"] = "Free text. Review before sharing: free text can identify people."
                ref = m.get("reference", "")
                r["source"] = "" if ref.upper() == THIS_STUDY else (c["measure"] if is_doi(ref) else ref)
                r.update(links.get(c["measure"]) or {})
                if str(c["number"]).strip().isdigit():
                    study["item_numbers"][r["original"]] = int(str(c["number"]).strip())
            elif kind in DERIVED_KINDS:
                m = measures.get(c["measure"]) or {}
                r["construct"] = m.get("construct") or c["measure"] or "Derived scores"
                r["scale"] = scale_for(c["options"]) if c["options"] else ""  # e.g. a theme: 0 = Absent; 1 = Present
                r["measure_kind"] = kind
                r["notes"] = f"{kind}: {c['calculation'].rstrip('.')}."
                r["kind"] = "numeric" if kind == "Score" else r.get("kind", "numeric")
            elif kind == "Participant ID":
                r.update(construct="Standard variable", name="participant_id", standard="participant_id", include=True)
            elif kind == "Other" and r.get("construct") not in ("Standard variable",):
                r["construct"] = r.get("construct") or "Other measures"
            tp = (c.get("timepoint") or "").lower()
            if tp in naming.TIMEPOINT_SUFFIXES and kind in MEASURED_KINDS | DERIVED_KINDS:
                r["timepoint"] = tp
                if not r["name"].endswith(f"_{tp}"):
                    try:
                        r["name"] = naming.with_timepoint(r["name"][: naming.MAX_LENGTH - len(tp) - 1], tp)
                    except Exception:  # noqa: BLE001 - keep the name; the review table can fix it
                        pass
            if c.get("recode"):  # the data hold answer labels: their codes, for the renamed copy
                r["recode"] = c["recode"]
        out.append(r)
    # Demographic columns the template lists together belong together: a checklist HuMeta split off ('race_eth_aian,
    # race_eth_asian' apart from the rest) joins the demographic group next to it in the template.
    by_original = {r["original"]: r for r in out}
    order = list(by_header)  # the template's order
    for i, h in enumerate(order):
        r = by_original.get(h)
        if not r or by_header[h]["kind"] != "Demographic" or r.get("standard") or r.get("construct") in DEMOGRAPHIC_GROUPS:
            continue
        named = next((g for g in DEMOGRAPHIC_GROUPS if naming.slugify(g, 40) in naming.slugify(h, 60)), "")
        if named:  # 'other_race_and_ethnicity', named for its group
            r["construct"] = named
            continue
        # a write-in "Other" ends its group: look back; a checklist split off its start: look ahead
        near = order[i - 1::-1] if h.lower().startswith("other") and i else order[i + 1:]
        for other in near:
            if by_header[other]["kind"] != "Demographic":
                break
            o = by_original.get(other) or {}
            group = o.get("construct") if o.get("construct") in DEMOGRAPHIC_GROUPS else \
                "Race and ethnicity" if (o.get("standard") or "").startswith("race_eth") else \
                "Gender" if o.get("standard") == "gender_identity" else ""
            if group:
                r["construct"] = group
                break
    return out, study


# ------------------------------------------------------------------ the researcher's own document
#: Header words that say what a table column in the researcher's document holds
DOC_FIELDS = [
    ("column", r"\b(column|variable( name)?|header|field)\b"),
    ("scoring", r"\b(scoring|scored|score|calculat\w*|computed|themes?)\b"),
    ("definition", r"\b(definition|defined|meaning|description of (the )?construct)\b"),
    ("construct", r"\b(construct|concept|domain|dimension)\b"),
    ("reference", r"\b(reference|citation|source|doi|cite)\b"),
    ("method", r"\b(type|kind|method)\b"),
    ("options", r"\b(response|options|anchors|levels|values|scale points|coding values)\b"),
    ("number", r"(#|\bno\.?(\s|$)|\bnumber\b|^n$)"),
    ("measure", r"\b(measure|instrument|scale|protocol|coding scheme|codebook|rubric|survey|subscale)\b"),
    ("wording", r"\b(item|question|prompt|code|criterion|wording|text|statement)\b"),
]


def _doc_tables(name: str, data: bytes) -> list[list[list[str]]]:
    """Tables in a Word, Excel, or CSV document, as rows of cell text."""
    low = name.lower()
    if low.endswith(".docx"):
        import zipfile
        try:
            xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            return []
        tables = []
        for tbl in re.findall(r"<w:tbl>.*?</w:tbl>", xml, flags=re.S):
            rows = []
            for tr in re.findall(r"<w:tr[ >].*?</w:tr>", tbl, flags=re.S):
                cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", " ", tc))).strip()
                         for tc in re.findall(r"<w:tc>.*?</w:tc>", tr, flags=re.S)]
                rows.append([_unescape(c) for c in cells])
            tables.append(rows)
        return tables
    if low.endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        try:
            wb = load_workbook(io.BytesIO(data), data_only=True)
        except Exception:  # noqa: BLE001
            return []
        return [[[_cell(v) for v in r] for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets]
    if low.endswith((".csv", ".tsv")):
        import csv as _csv
        text = data.decode("utf-8-sig", errors="replace")
        return [list(_csv.reader(io.StringIO(text), delimiter="\t" if low.endswith(".tsv") else ","))]
    return []


def _unescape(text: str) -> str:
    return text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")


def _field_map(header: list[str]) -> dict[int, str]:
    out, used = {}, set()
    for i, h in enumerate(header):
        h = (h or "").strip().lower()
        for field, pattern in DOC_FIELDS:
            if field not in used and re.search(pattern, h):
                out[i] = field
                used.add(field)
                break
    return out


def read_document(name: str, data: bytes, text: str = "") -> dict:
    """What a researcher's own constructs-measures-items document says, as far as HuMeta can read it.

    Tables (Word, Excel, CSV) are read by their header row: columns about the construct, its definition, the measure,
    reference, kind, item number, wording, response options, and data column. Blank cells repeat the row above (for
    merged cells). Plain text and PDFs are read by labelled lines ("Construct: ...", "Measure: ...", "Reference: ...",
    "Response options: ...") and numbered items ("1. ...", "Item 3: ...", "Code: River - ..."). Returns
    {constructs: {name: definition}, measures: {name: {...}}, items: [...]}."""
    doc = {"constructs": {}, "measures": {}, "items": []}

    def add(construct, definition, measure, reference, method, options, number, wording, column, scoring=""):
        construct, measure = construct.strip(), (measure or construct).strip()
        if construct and construct not in doc["constructs"]:
            doc["constructs"][construct] = definition.strip()
        elif construct and definition and not doc["constructs"][construct]:
            doc["constructs"][construct] = definition.strip()
        if measure:
            mm = doc["measures"].setdefault(measure, {"construct": construct, "reference": "", "method": "", "options": "",
                                                      "score": "", "score_details": ""})
            for k, v in (("reference", reference), ("method", method), ("options", options), ("score_details", scoring)):
                if v and not mm[k]:
                    mm[k] = v.strip()
            if scoring and not mm["score"]:
                mm["score"] = score_guess(scoring)
        if wording or column:
            kind = "Code" if re.match(r"(?i)code\b", wording or "") else "Item"
            doc["items"].append({"measure": measure, "number": str(number or "").strip(), "column": (column or "").strip(),
                                 "wording": re.sub(r"(?i)^code\s*[:\-–]\s*", "", (wording or "").strip()),
                                 "options": (options or "").strip(), "kind": kind})

    for table in _doc_tables(name, data):
        header_at = next((i for i, r in enumerate(table[:5]) if len(_field_map(r)) >= 2), None)
        if header_at is None:
            continue
        fields = _field_map(table[header_at])
        last: dict[str, str] = {}
        for r in table[header_at + 1:]:
            if not any(c.strip() for c in r):
                continue
            got = {f: (r[i] if i < len(r) else "").strip() for i, f in fields.items()}
            for f in ("construct", "measure", "reference", "method", "definition"):
                if got.get(f):
                    last[f] = got[f]
                elif f in last:
                    got[f] = last[f]
            add(got.get("construct", ""), got.get("definition", ""), got.get("measure", ""), got.get("reference", ""),
                got.get("method", ""), got.get("options", ""), got.get("number", ""), got.get("wording", ""),
                got.get("column", ""), got.get("scoring", ""))
    if not doc["items"] and text:  # labelled lines
        cur = {"construct": "", "definition": "", "measure": "", "reference": "", "method": "", "options": "",
               "scoring": ""}
        for line in text.splitlines():
            line = line.strip()
            m = re.match(r"(?i)(construct|definition|measure|instrument|scale|reference|citation|type of measure|"
                         r"kind of measure|response options|options|scoring|score)\s*[:\-–]\s*(.+)$", line)
            if m:
                key = m.group(1).lower()
                key = {"instrument": "measure", "scale": "measure", "citation": "reference", "type of measure": "method",
                       "kind of measure": "method", "response options": "options", "score": "scoring"}.get(key, key)
                if key == "construct":
                    cur = {k: "" for k in cur}
                cur[key] = m.group(2).strip()
                add(cur["construct"], cur["definition"], cur["measure"], cur["reference"], cur["method"],
                    cur["options"], "", "", "", cur["scoring"])
                continue
            m = re.match(r"(?i)(?:item\s*)?(\d{1,3})[.):]\s+(.{5,})$", line) or re.match(r"(?i)(code)\s*[:\-–]\s*(.{3,})$", line)
            if m and (cur["measure"] or cur["construct"]):
                number = m.group(1) if m.group(1).isdigit() else ""
                wording = m.group(2) if number else f"Code: {m.group(2)}"
                add(cur["construct"], "", cur["measure"], "", "", "", number, wording, "")
    return doc


def score_guess(text: str) -> str:
    """How a measure score is determined, from a document's words: 'mean of the 14 items' -> Mean of items."""
    low = (text or "").lower()
    for words, method in ((("factor", "cfa", "efa"), "Factor score"), (("irt", "rasch"), "IRT or Rasch score"),
                          (("theme",), "Qualitative theme(s)"), (("rubric",), "Rubric total or level"),
                          (("mean", "average"), "Mean of items"), (("sum", "total"), "Sum of items"),
                          (("count", "number of"), "Count of codes present")):
        if any(w in low for w in words):
            return method
    return ""


def match_document(rows: list[dict], doc: dict) -> dict[str, dict]:
    """Data column (original header) -> the document's item for it: by the column named in the document, else by
    the item's wording sharing the header's words, else by item number and the measure's initials."""
    from oem.published import match_item
    out = {}
    items = doc.get("items") or []
    by_column = {(i["column"] or "").strip().lower(): i for i in items if i.get("column")}
    wordings = [i["wording"] for i in items if i.get("wording")]
    for r in rows:
        h = r["original"]
        hit = by_column.get(h.strip().lower())
        if not hit and wordings:
            w = match_item(h, wordings)
            hit = next((i for i in items if i["wording"] == w), None) if w else None
        if not hit:
            num = _guess_number(h)
            prefix = re.match(r"[A-Za-z]+", h)
            if num != "" and prefix:
                hit = next((i for i in items if i["number"] == str(num) and i["measure"] and
                            "".join(w[0] for w in re.findall(r"[A-Za-z]+", i["measure"])).lower()
                            .startswith(prefix.group(0).lower()[:2])), None)
        if hit:
            out[h] = hit
    return out
