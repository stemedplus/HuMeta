# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Turn a Module 2 variable plan into a survey that survey software can import.

Two formats:

* a REDCap data dictionary (.csv), uploaded in REDCap under Project Setup -> Data Dictionary;
* a Qualtrics Advanced Format text file (.txt), imported in Qualtrics under Tools -> Import/Export -> Import Survey.

Every question carries its HuMeta variable name (the REDCap field name, the Qualtrics question ID), so the data
downloaded later already has the codebook's column names. Item wording is written only when the instrument's terms
allow it (the library's ``item_text_shareable``); otherwise each item is a placeholder that keeps its name and answer
choices and says where to get the wording. Answer keys are never written.

Typical use::

    from oem import plan as P, survey
    s = survey.build(lib, plan, timepoint="pre")
    redcap_csv = survey.to_redcap(s)
    qualtrics_txt = survey.to_qualtrics(s)
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field

from oem import codebook, metacode, naming
from oem import plan as P
from oem.library import Library

#: timepoint suffix -> code in the standard variable "timepoint"
TIMEPOINT_CODES = {"pre": 1, "t1": 1, "post": 2, "t2": 2, "fu": 3, "t3": 3}

#: REDCap's data dictionary columns, in the order REDCap expects
REDCAP_COLUMNS = (
    "Variable / Field Name", "Form Name", "Section Header", "Field Type", "Field Label",
    "Choices, Calculations, OR Slider Labels", "Field Note", "Text Validation Type OR Show Slider Number",
    "Text Validation Min", "Text Validation Max", "Identifier?", "Branching Logic (Show field only if...)",
    "Required Field?", "Custom Alignment", "Question Number (surveys only)", "Matrix Group Name", "Matrix Ranking?",
    "Field Annotation",
)

#: kinds of question
SINGLE, MULTI, TEXT, NUMBER, INTEGER, HIDDEN, INFO = "single", "multi", "text", "number", "integer", "hidden", "info"


@dataclass
class Question:
    name: str  # the HuMeta variable name (for a select-all question, the base name)
    kind: str
    text: str
    block: str
    choices: list[tuple[int | str, str]] = field(default_factory=list)
    placeholder: bool = False  # wording to be pasted in from the researcher's copy
    note: str = ""  # shown under the question in REDCap; kept as a comment in Qualtrics
    metadata_code: str = ""
    identifier: bool = False
    default: str = ""  # for hidden fields: the value every response gets
    horizontal: bool = False  # a rating scale: choices side by side
    matrix: str = ""  # REDCap matrix group (same choices, one after another)
    columns: list[str] = field(default_factory=list)  # HuMeta names of a select-all question's columns


@dataclass
class Survey:
    questions: list[Question]
    timepoint: str | None = None
    notes: list[str] = field(default_factory=list)  # what the researcher still has to do

    @property
    def placeholders(self) -> int:
        return sum(q.placeholder for q in self.questions)

    def blocks(self) -> list[str]:
        return list(dict.fromkeys(q.block for q in self.questions))


# ------------------------------------------------------------------ building
def _flat(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _points(scale) -> list[tuple[int, str]]:
    return [(code, label or str(code)) for code, label in scale.points]


def _likert(lib: Library, fmt: dict) -> list[tuple[int, str]]:
    """Answer choices for a version's response format: a library scale when one fits, else 1..n with the anchors."""
    n = fmt.get("scale_points")
    if not n:
        return []
    anchors = (fmt.get("anchors") or "").lower()
    for scale in lib.scales.values():
        first = (scale.points[0][1] or "").lower() if scale.points else ""
        if len(scale.points) == n and scale.level == "ordinal" and first and first in anchors:
            return _points(scale)
    low = high = ""
    m = re.search(rf"1\s*=\s*([^,;]+?)\s*[,;]\s*{n}\s*=\s*([^,;.]+)", fmt.get("anchors") or "")
    if m:
        low, high = m.group(1), m.group(2)
    else:
        m = re.search(r"^(.+?)\s*\(1\)\s*to\s*(.+?)\s*\(\d+\)", fmt.get("anchors") or "")
        if m:
            low, high = m.group(1), m.group(2)
    labels = {1: low.strip().capitalize(), n: high.strip().capitalize()}
    return [(c, labels.get(c) or str(c)) for c in range(1, n + 1)]


def _placeholder_name(base: str, number: int, timepoint: str | None) -> str:
    tail = f"_{number:02d}" + (f"_{timepoint}" if timepoint else "")
    return naming.check(base[:naming.MAX_LENGTH - len(tail)].rstrip("_") + tail)


def _is_observation(inst: dict, version: dict) -> bool:
    kind = (version.get("response_format") or {}).get("type", "")
    return "observation" in inst.get("instrument_type", "") or kind == "interval_coding"


def _get_wording(inst: dict) -> str:
    access = inst.get("access") or {}
    where = access.get("download_url") or ""
    return f"Paste the wording from your copy of the {inst['name']}" + (f" ({where})" if where else "")


def _standard(lib: Library, v, timepoint: str | None, block: str) -> Question | None:
    spec = lib.standard_variable(v.standard_variable)
    common = dict(block=block, metadata_code=v.metadata_code or "",
                  identifier=v.sensitivity in ("quasi_identifier", "direct_identifier"))
    if spec["name"] == "participant_id":
        return Question(v.name, HIDDEN, spec["label"], note="Set from your participant list or panel link.", **common)
    if spec["name"] == "timepoint":
        code = TIMEPOINT_CODES.get(timepoint or "")
        return Question(v.name, HIDDEN, spec["label"], choices=[(o["code"], o["label"]) for o in spec["options"]],
                        default=str(code) if code else "", **common)
    text = spec.get("question") or ""
    instruction = spec.get("instruction") or ""
    if not text:  # no shared wording in the library yet: the researcher writes it
        return Question(v.name, TEXT, f"[{spec['label']}: write your question]", placeholder=True,
                        note=_flat(spec.get("notes")), **common)
    if spec["data_type"] == "select_all":
        return None  # built from its option variables, below
    if v.values:
        return Question(v.name, SINGLE, text, choices=[(c, lab or str(c)) for c, lab in v.values], note=instruction,
                        **common)
    kind = {"integer": INTEGER, "numeric": NUMBER}.get(spec["data_type"], TEXT)
    return Question(v.name, kind, text, note=instruction, **common)


def build(lib: Library, plan: dict, timepoint: str | None = None) -> Survey:
    """The survey for one timepoint of a plan (the plan's own timepoints, or none)."""
    plan = P.normalize(plan, lib)
    if timepoint and timepoint not in (plan["timepoints"] or []):
        raise ValueError(f"The plan has no timepoint {timepoint!r}.")
    book = P.build_codebook(lib, plan)
    final = iter(book.variables)  # same order as build_codebook: standard, external, then measure x timepoint
    questions: list[Question] = []
    notes: list[str] = []
    timepoints = plan["timepoints"] or [None]
    tp = timepoint if plan["timepoints"] else None
    if plan["timepoints"] and timepoint is None:
        tp = plan["timepoints"][0]

    about = "About you"
    standard = [next(final) for name in plan["standard_variables"]
                for _ in codebook.standard_variable(lib, name)]
    done_select_all: set[str] = set()
    for v in standard:
        if v.standard_variable in done_select_all:
            continue
        spec = lib.standard_variable(v.standard_variable)
        if spec["data_type"] == "select_all":
            done_select_all.add(spec["name"])
            option_vars = [x for x in standard if x.standard_variable == spec["name"]]
            questions.append(Question(
                spec["name"], MULTI, spec.get("question") or spec["label"], about,
                choices=[(o["suffix"], o["label"]) for o in spec["options"]],
                note=spec.get("instruction") or "Select all that apply.", metadata_code=spec["name"],
                columns=[x.name for x in option_vars]))
            continue
        q = _standard(lib, v, tp, about)
        if q:
            questions.append(q)
    for x in plan.get("external_variables") or []:
        v = next(final)
        questions.append(Question(
            v.name, TEXT, x.get("question") or f"[{v.label}: copy the question from ICPSR]", about,
            placeholder=not x.get("question"), metadata_code=v.metadata_code or "",
            note=f"Copy the wording and answer codes from ICPSR: {x['source_url']}"))

    for group in P.measure_groups(lib, plan):
        m, block = group["measure"], group["label"]
        per_tp = {t: [next(final) for _ in group["variables"]] for t in timepoints}
        variables = per_tp[tp]
        if m["kind"] == "code":
            notes.append(f"Left out {block}: codes are applied by researchers to recordings or text, not asked.")
            continue
        if m["kind"] == "published":
            title = (m.get("label") or "").strip()
            source = "; ".join(x for x in [(m.get("citation") or "").strip(),
                                           f"https://doi.org/{m['doi']}" if m.get("doi") else ""] if x)
            questions.append(Question(
                variables[0].name + "_info", INFO, f"Add the items of {title} here" + (f" ({source})." if source else "."),
                block, placeholder=True, note=f"The codebook's score {variables[0].name} is computed from these items."))
            notes.append(f"{title}: not in the HuMeta library, so add its items yourself.")
            continue
        if m["kind"] == "question":
            v = variables[0]
            text = _flat(v.question) or f"[{v.label}: write the question]"
            if v.values:
                scale = lib.scales.get(v.scale_id or "")
                questions.append(Question(v.name, SINGLE, text, block, choices=[(c, lab or str(c)) for c, lab in v.values],
                                          placeholder=not v.question, metadata_code=v.metadata_code or "",
                                          horizontal=bool(scale and scale.level == "ordinal")))
            else:
                questions.append(Question(v.name, NUMBER if v.data_type == "numeric" else TEXT, text, block,
                                          placeholder=not v.question, metadata_code=v.metadata_code or ""))
            continue
        # a library instrument
        inst = lib.instruments[m["instrument_id"]]
        version_id = variables[0].version_id
        version = next((x for x in inst.get("versions", []) if x["version_id"] == version_id), {})
        if _is_observation(inst, version):
            notes.append(f"Left out {block}: an observation protocol is filled in by observers, not participants.")
            continue
        if variables[0].item_id:  # item-level variables from the library
            questions += _library_items(lib, inst, version_id, variables, block, tp)
            continue
        # a scale score only: one placeholder per item, with the version's answer scale
        dim = next((d for d in inst.get("dimensions", []) if d["dimension_id"] == m.get("dimension_id")), None)
        count = (dim or {}).get("item_count") or version.get("item_count")
        choices = _likert(lib, version.get("response_format") or {})
        score = variables[0].name
        base = re.sub(r"_score$", "", group["variables"][0].name)
        wording = _get_wording(inst)
        if not count:
            notes.append(f"{block}: the library doesn't record how many items it has, so one placeholder is "
                         "written. Copy it once for each item, numbering the names.")
        rows = count or 1
        for n in range(1, rows + 1):
            questions.append(Question(
                _placeholder_name(base, n, tp), SINGLE if choices else TEXT,
                f"[{inst.get('acronym') or inst['name']} item {n}: {wording.lower()[0]}{wording[1:]}]", block,
                choices=choices, placeholder=True, horizontal=bool(choices), matrix=base if choices else "",
                metadata_code=variables[0].metadata_code or "",
                note=(f"Item {n} of {count}. " if count else "")
                + f"The codebook's score {score} is computed from these items."
                + (" Check which items are reverse-scored." if "reverse" in _flat(str(version.get("scoring"))) else "")))
        items = f"{count} items" if count else "items"
        if inst.get("access", {}).get("item_text_shareable") is False:
            notes.append(f"{block}: its terms don't allow HuMeta to copy the wording, so its {items} are "
                         "placeholders. Paste each item's wording from your copy.")
        else:
            notes.append(f"{block}: the library doesn't hold its item wording yet, so its {items} are "
                         "placeholders. Paste each item's wording from your copy.")
    return Survey(questions, tp, notes)


def _library_items(lib: Library, inst: dict, version_id: str, variables: list, block: str,
                   timepoint: str | None) -> list[Question]:
    text_ok = lib.item_text_allowed(inst["id"])
    wording = _get_wording(inst)
    out: list[Question] = []
    by_item: dict[str, list] = {}
    for v in variables:
        by_item.setdefault(v.item_id, []).append(v)
    for item_id, vs in by_item.items():
        item = lib.item(inst["id"], version_id, item_id)
        stem = _flat(item.get("stem")) if text_ok else ""
        text = stem or f"[{inst.get('acronym') or inst['name']} item {item['number']}: {wording}]"
        pictures = any(o.get("image") for o in item.get("options", []))

        def option_text(o):
            if not text_ok:
                return o["label"]
            return _flat(o.get("text")) or f"{o['label']} (picture: add it from the instrument)"
        note = "Answer choices are pictures: add them from the instrument." if pictures else ""
        first = vs[0]
        if item.get("response_type") == "multiple_response":
            base = naming.with_timepoint(naming.item_variable(lib.prefix(inst["id"]), item_id), timepoint)
            option_code = "_" + metacode.camel(first.option or "", 2)
            code = first.metadata_code or ""
            if option_code in code:
                cut = code.rfind(option_code)
                code = code[:cut] + code[cut + len(option_code):]
            out.append(Question(
                base, MULTI, text, block, choices=[(naming.slugify(o["label"], 8), option_text(o)) for o in item["options"]],
                placeholder=not stem, note=note or "Select all that apply.",
                metadata_code=code,
                columns=[v.name for v in vs]))
        else:
            choices = ([(c, lab or str(c)) for c, lab in first.values] if first.scale_id else
                       [(code, option_text(o)) for code, o in enumerate(item.get("options", []), start=1)])
            out.append(Question(first.name, SINGLE, text, block, choices=choices, placeholder=not stem, note=note,
                                metadata_code=first.metadata_code or "", horizontal=bool(first.scale_id)))
    return out


# ------------------------------------------------------------------ REDCap
def _redcap_name(text: str, fallback: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", text.lower())).strip("_")[:50] or fallback


def _redcap_choices(choices: list[tuple]) -> str:
    return " | ".join(f"{code}, {str(label).replace('|', '/')}" for code, label in choices)


def to_redcap(survey: Survey) -> str:
    """A REDCap data dictionary. The first field is the record ID (participant_id when the plan has it)."""
    form = "humeta_survey" + (f"_{survey.timepoint}" if survey.timepoint else "")
    rows: list[dict] = []
    questions = list(survey.questions)
    first = next((q for q in questions if q.name.startswith("participant_id")), None)
    if first:
        questions.remove(first)
        rows.append(_redcap_row(first, form, "", record_id=True))
    else:
        rows.append({**{c: "" for c in REDCAP_COLUMNS}, "Variable / Field Name": "record_id", "Form Name": form,
                     "Field Type": "text", "Field Label": "Record ID"})
    section = None
    for i, q in enumerate(questions):
        header = q.block if q.block != section else ""
        section = q.block
        rows.append(_redcap_row(q, form, header, index=i))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=REDCAP_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def _redcap_row(q: Question, form: str, header: str, record_id: bool = False, index: int = 0) -> dict:
    row = {c: "" for c in REDCAP_COLUMNS}
    notes = [q.note] if q.note else []
    annotation = [f"HuMeta metadata code: {q.metadata_code}"] if q.metadata_code else []
    row.update({"Variable / Field Name": q.name, "Form Name": form, "Section Header": header, "Field Label": q.text,
                "Identifier?": "y" if q.identifier else ""})
    if record_id:
        row["Field Type"] = "text"
    elif q.kind == SINGLE:
        row.update({"Field Type": "radio", "Choices, Calculations, OR Slider Labels": _redcap_choices(q.choices)})
        if q.horizontal and not q.matrix:
            row["Custom Alignment"] = "LH"
        if q.matrix:
            row["Matrix Group Name"] = _redcap_name(q.matrix, "matrix")
    elif q.kind == MULTI:
        row.update({"Field Type": "checkbox", "Choices, Calculations, OR Slider Labels": _redcap_choices(q.choices)})
        notes.append("REDCap names this question's columns " + ", ".join(f"{q.name}___{c}" for c, _ in q.choices[:2])
                     + " ...; HuMeta matches them to " + ", ".join(q.columns[:2]) + " ...")
    elif q.kind in (NUMBER, INTEGER):
        row.update({"Field Type": "text", "Text Validation Type OR Show Slider Number": q.kind})
    elif q.kind == HIDDEN:
        row["Field Type"] = "radio" if q.choices else "text"
        if q.choices:
            row["Choices, Calculations, OR Slider Labels"] = _redcap_choices(q.choices)
        annotation.insert(0, "@HIDDEN-SURVEY" + (f" @DEFAULT='{q.default}'" if q.default else ""))
    elif q.kind == INFO:
        row.update({"Variable / Field Name": q.name, "Field Type": "descriptive"})
    else:
        row["Field Type"] = "text"
    row["Field Note"] = " ".join(n for n in notes if n) if q.kind != INFO else ""
    row["Field Annotation"] = " ".join(annotation)
    return row


# ------------------------------------------------------------------ Qualtrics
def _qualtrics_text(text: str) -> str:
    """One line of plain text for the Advanced Format: no blank lines (they end a question's wording) and no
    double brackets (Qualtrics reads them as tags)."""
    text = re.sub(r"\[(?=\[)", "[ ", _flat(text))  # every bracket followed by another, so runs of any length
    return re.sub(r"\](?=\])", "] ", text)


def _recode(code, number: int) -> int:
    """The choice's own code when it is a whole number (5, or "5"), else its position. True/False never count."""
    if isinstance(code, bool):
        return number
    if isinstance(code, int):
        return code
    text = str(code).strip()
    return int(text) if re.fullmatch(r"-?[0-9]+", text) else number  # ASCII digits only: "²" and "--1" are not codes


def to_qualtrics(survey: Survey) -> str:
    """A Qualtrics Advanced Format text file: one block per section, each question's ID set to its HuMeta name."""
    lines = ["[[AdvancedFormat]]", ""]
    for q in survey.questions:
        if q.kind == HIDDEN:  # set in the survey flow, not asked
            default = re.sub(r"[\[\]]", "", _flat(q.default))  # inside a tag: no brackets at all
            lines.append(f"[[ED:{q.name}:{default}]]" if default else f"[[ED:{q.name}]]")
    if lines[-1] != "":
        lines.append("")
    for block in survey.blocks():  # each block starts a new page in Qualtrics, so no page breaks are needed
        lines += [f"[[Block:{_qualtrics_text(block)[:100]}]]", ""]
        for q in (x for x in survey.questions if x.block == block and x.kind != HIDDEN):
            text = _qualtrics_text(q.text) + (f"<br><i>{_qualtrics_text(q.note)}</i>" if q.note else "")
            if q.kind == INFO:
                lines += ["[[Question:DB]]", f"[[ID:{q.name}]]", text, ""]
            elif q.kind in (SINGLE, MULTI):
                kind = "MultipleAnswer" if q.kind == MULTI else "SingleAnswer"
                layout = "Horizontal" if q.horizontal else "Vertical"
                lines += [f"[[Question:MC:{kind}:{layout}]]", f"[[ID:{q.name}]]", text, "", "[[AdvancedChoices]]"]
                for number, (code, label) in enumerate(q.choices, start=1):
                    lines += [f"[[Choice:{_recode(code, number)}]]", _qualtrics_text(str(label))]
                lines.append("")
            else:
                lines += ["[[Question:TE:SingleLine]]", f"[[ID:{q.name}]]", text, ""]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


def summary(survey: Survey) -> str:
    """One line for the app: how many questions, and how many need wording."""
    asked = [q for q in survey.questions if q.kind not in (HIDDEN, INFO)]
    text = f"{len(asked)} question(s) in {len(survey.blocks())} section(s)"
    if survey.placeholders:
        text += f"; {survey.placeholders} need wording from you"
    return text


__all__ = ["Question", "Survey", "build", "to_redcap", "to_qualtrics", "summary"]
