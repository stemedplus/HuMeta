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
5. gathers what is new to the HuMeta library catalogue (:func:`library_additions`): constructs, instruments with their items,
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

from oem import datasets, ddi, metacode, naming, plan as plan_model, profile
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
    ("The paper's DOI, or the paper", "recommended",
     "Published? Give the DOI first: HuMeta reads the title, authors and ORCID iDs, and the works the methods cite, "
     "and, for an open-access paper, its text. Not published, or not open access? Upload the PDF of the article, "
     "preprint, draft, thesis, or report instead."),
    ("Your data file", "required",
     "CSV or Excel (.xlsx), one row per participant (or per unit, such as a drawing or a school), with the column "
     "names in the first row. Excel files can have several sheets; you choose the one to describe."),
    ("A data dictionary", "recommended",
     "What every column holds: its label, the measure or group it belongs to, its type, and what its values mean. A "
     "sheet of the data file or a separate file. No dictionary? HuMeta helps you start one."),
    ("The survey, interview protocol, or other instrument", "strongly recommended",
     "What participants actually saw or were asked: a Qualtrics survey file (.qsf) or REDCap data dictionary, or the "
     "questionnaire, protocol, or coding scheme as a PDF or Word file. HuMeta reads the questions and their answer "
     "options, so it can tell which columns answer the same question and record the wording exactly."),
    ("A few facts about the study", "required",
     "Title, authors, year, DOIs for the paper and dataset (only if they have them), who took part, and how consent "
     "and ethics review were handled. HuMeta fills in what it can from the paper or report."),
]
#: For each file in the package: what to do with it (shown in Step 5, first)
#: The files in Module 7's .zip, grouped by what to do with them: (heading, one line, file names). The page, START-HERE.md
#: and the README all use these groups, so every file is accounted for in the same words.
FILE_GROUPS = [
    ("Upload with your data", "Put these four files in the same deposit as the data file.",
     ["README.md", "data-dictionary.csv", "humeta.json", "ddi-codebook.xml"]),
    ("Upload too, if you like", "Useful to anyone re-analyzing the data; not needed for the Library card.",
     ["codebook.csv / codebook.json", "crosswalk.csv"]),
    ("Keep for yourself", "Don't upload these.",
     ["START-HERE.md", "variable-plan.json", "datacite.json / datacite.xml", "schema.json"]),
]
#: Upload with the data: the files the deposit needs (step 3 of the next steps)
UPLOAD_FILES = FILE_GROUPS[0][2]

WHAT_TO_DO = {
    "README.md": "Upload it with your data",
    "data-dictionary.csv": "Open it, check it, and upload it with your data",
    "humeta.json": "Upload it with your data; it makes your card in the HuMeta library catalogue",
    "ddi-codebook.xml": "Upload it with your data; no need to open it",
    "codebook.csv / codebook.json": "Upload too if you like",
    "crosswalk.csv": "Upload too if you like",
    "START-HERE.md": "Read it; don't upload it",
    "variable-plan.json": "Keep it; open it in Module 2 to plan a follow-up study",
    "datacite.json / datacite.xml": "Keep it; don't upload it (the repository makes its own from the form)",
    "schema.json": "Keep it; put it on the data set's web page so search engines can read it",
}
WHAT_YOU_GET = [
    ("README.md", "A plain description of the data and the files, the scoring, and anything still to confirm."),
    ("data-dictionary.csv", "One row per column: original name, HuMeta name, label, construct, type, values, item "
                            "wording, sensitivity, and notes. Opens in Excel. Start here."),
    ("humeta.json", "The HuMeta description of the data set: design, who took part, constructs, ethics and sharing, and "
                    "links to the paper. The HuMeta library catalogue reads it to make the data set's card (how the data were "
                    "collected, who took part, how to use them responsibly), and Module 7 reads it back when you update "
                    "the card."),
    ("ddi-codebook.xml", "Variable-level metadata (DDI-Codebook 2.5) that data archives and catalogs read."),
    ("codebook.csv / codebook.json", "The HuMeta codebook, with a metadata code linking each variable to its "
                                     "construct and measure across studies."),
    ("crosswalk.csv", "Every original column mapped to its HuMeta variable name."),
    ("START-HERE.md", "What to do with these files, step by step."),
    ("variable-plan.json", "Constructs and measures, ready to open in Module 2."),
    ("datacite.json / datacite.xml", "Dataset metadata in the DataCite format behind DOIs, for repositories that take "
                                     "it. The STEMEd+ Commons Library makes its own from the record's form."),
    ("schema.json", "Dataset metadata as schema.org JSON-LD, for the data set's web page so search engines and "
                    "catalogs can read it."),
]


def files_markdown() -> str:
    """Every file in the .zip under its group, with what it is: for the page and START-HERE.md."""
    what = dict(WHAT_YOU_GET)
    out = []
    for heading, line, names in FILE_GROUPS:
        out.append(f"**{heading}.** {line}\n\n" + "\n".join(f"* `{n}`: {what[n]}" for n in names))
    return "\n\n".join(out)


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
        df = df.copy()
        position = list(range(len(df.columns)))  # each column's place in the file, so letters match the spreadsheet
        keep = df.notna().any(axis=0).tolist()
        df = df.loc[:, keep].dropna(axis=0, how="all")
        position = [p for p, k in zip(position, keep) if k]
        df.columns = unique_headers(df.columns)
        named = [not c.lower().startswith("unnamed:") or df.iloc[:, i].notna().any() for i, c in enumerate(df.columns)]
        df = df.loc[:, named]
        position = [p for p, k in zip(position, named) if k]
        df = df.fillna("").astype(str)
        df = drop_qualtrics_rows(df)
        df.attrs["positions"] = position
        out[str(sheet)] = df
    return out


def drop_qualtrics_rows(df: pd.DataFrame) -> pd.DataFrame:
    """A Qualtrics export has two rows under the column names: each question's text, then {"ImportId": ...}. Drop both,
    keeping the question text as ``df.attrs["question_text"]`` (column name -> wording)."""
    if len(df) >= 2 and any(str(v).startswith('{"ImportId"') for v in df.iloc[1].tolist()):
        text = {c: str(v).strip() for c, v in zip(df.columns, df.iloc[0].tolist()) if str(v).strip()}
        df = df.iloc[2:].reset_index(drop=True)
        df.attrs["question_text"] = text
    return df


def unique_headers(columns) -> list[str]:
    """Column names, trimmed, with repeats told apart: 'Other', 'Other (2)', 'Other (3)'.

    Survey exports often repeat a header (an "Other" under several questions), and pandas renames repeats 'Other.1',
    'Other.2'; both are turned into the same readable form, so every column can be described on its own."""
    out, seen = [], {}
    for c in columns:
        name = re.sub(r"\.\d+$", "", str(c).strip()) if re.search(r"\.\d+$", str(c).strip()) and \
            re.sub(r"\.\d+$", "", str(c).strip()) in seen else str(c).strip()
        name = name or "Unnamed"
        seen[name] = seen.get(name, 0) + 1
        out.append(name if seen[name] == 1 else f"{name} ({seen[name]})")
    return out


DOCUMENT_TYPES = ["pdf", "docx", "txt", "md"]


def document_text(filename: str, data: bytes) -> str:
    """The text of a PDF, Word (.docx), or plain-text file ('' if none can be read)."""
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        return paper_text(data)
    if name.endswith(".docx"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                xml = z.read("word/document.xml").decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - not a readable Word file
            return ""
        xml = re.sub(r"</w:p>|<w:br/>|<w:tab/>", "\n", xml)
        text = re.sub(r"<[^>]+>", "", xml)
        return re.sub(r"&amp;", "&", re.sub(r"&lt;", "<", re.sub(r"&gt;", ">", re.sub(r"&quot;", '"', text))))
    return data.decode("utf-8-sig", errors="replace")


def group_question(text: str, labels: list[str]) -> str:
    """The question a group of answer options belongs to, from the survey: the last question (a sentence ending in
    '?', or an instruction ending in ':') just before the options appear together. '' if not found."""
    flat = re.sub(r"[ \t]+", " ", text or "")
    low = flat.lower()
    spots = []
    for label in labels:
        word = re.sub(r"\s*\(\d+\)$", "", label).strip().lower()
        if len(word) < 3 or word.startswith("other"):
            continue
        at = low.find(word)
        if at >= 0:
            spots.append(at)
    if len(spots) < 2:
        return ""
    spots.sort()
    first = spots[len(spots) // 2] if spots[-1] - spots[0] > 3000 else spots[0]  # ignore stray mentions elsewhere
    before = flat[max(0, first - 600):first]
    found = list(re.finditer(r"([A-Z0-9][^?:\n]{8,250}[?:])", before))
    return re.sub(r"\s+", " ", found[-1].group(1)).strip() if found else ""


def group_summary(rows: list[dict]) -> list[dict]:
    """The groups of columns (by construct), in file order, with the columns they cover: for the page's group table.

    Calculated scores (BuiltSum = River + Plants + ...) are listed apart, in ``scores``: they are calculated from the
    group's items, not items themselves, so ``columns`` and ``count`` cover the items only."""
    out: dict[str, dict] = {}
    for r in included(rows):
        g = r.get("construct") or ""
        if not g or g == "Standard variable":
            continue
        entry = out.setdefault(g, {"group": g, "letters": [], "labels": [], "scores": [],
                                   "question": r.get("group_question", "")})
        if r.get("measure_kind") == "Score":
            entry["scores"].append(f"{r['column']} {r['original']}")
        else:
            entry["letters"].append(r["column"])
            entry["labels"].append(r["label"])
    for entry in out.values():
        entry["columns"] = _ranges(entry["letters"]) if entry["letters"] else ""
        entry["count"] = len(entry["letters"])
    return list(out.values())


def _ranges(letters: list[str]) -> str:
    def num(c):
        n = 0
        for ch in c:
            n = n * 26 + ord(ch) - 64
        return n
    nums = sorted(num(c) for c in letters)
    parts, start = [], nums[0] if nums else None
    for a, b in zip(nums, nums[1:] + [None]):
        if b != a + 1:
            parts.append(column_letter(start - 1) + ("" if a == start else f"–{column_letter(a - 1)}"))
            start = b
    return ", ".join(parts)


def move_columns(rows: list[dict], moves: dict[str, str]) -> list[dict]:
    """Move columns to other groups (a copy). ``moves``: original header -> group name (an existing group's name as
    HuMeta proposed it, so later renames carry the moved column along, or a new group's name).

    A moved column takes its new group's question, and an "Other" column takes its new group's name."""
    out = [dict(r) for r in rows]
    for r in out:
        target = (moves.get(r["original"]) or "").strip()
        if not target or target == r.get("construct"):
            continue
        r["construct"] = target
        question = next((x.get("group_question") for x in rows if x.get("construct") == target and x.get("group_question")), "")
        r["group_question"] = question
        if r.get("item_text_from_group") or not (r.get("item_text") or "").strip():
            r["item_text"] = (f"{question} [{r['label']}]" if r.get("kind") == "binary" else question) if question else ""
            r["item_text_from_group"] = bool(question)
        if r.get("auto_other") and r["name"] == r["auto_other"]:
            r["name"] = r["auto_other"] = naming.slugify(f"other_{target}", naming.MAX_LENGTH)
            r["label"] = f"Other: {target[0].lower() + target[1:]}"
    return out


def apply_groups(rows: list[dict], edits: dict[str, dict]) -> list[dict]:
    """Rename groups and set their question, for every column in them (a copy). ``edits``: old name -> {name, question}.

    A checklist option with no wording of its own gets the question and its option: "Why do you ...? [To relax]"."""
    out = []
    for r in rows:
        r = dict(r)
        e = edits.get(r.get("construct") or "")
        if e:
            if (e.get("name") or "").strip():
                r["construct"] = e["name"].strip()
                if r.get("auto_other") and r["name"] == r["auto_other"]:  # show the new name in the table right away
                    r["name"] = r["auto_other"] = naming.slugify(f"other_{r['construct']}", naming.MAX_LENGTH)
                    r["label"] = f"Other: {r['construct'][0].lower() + r['construct'][1:]}"
            q = (e.get("question") or "").strip()
            if q:
                r["group_question"] = q
                if not (r.get("item_text") or "").strip() or r.get("item_text_from_group"):
                    r["item_text"] = f"{q} [{r['label']}]" if r.get("kind") == "binary" else q
                    r["item_text_from_group"] = True
        out.append(r)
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
    m = re.search(r"IRB\s*(?:#\s*)?([A-Za-z0-9-]{3,20})", text or "")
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
    positions = df.attrs.get("positions") or list(range(len(df.columns)))
    out = []
    for pos, header in enumerate(df.columns):
        values = [str(v).strip() for v in rows.iloc[:, pos].tolist()]
        given = [v for v in values if v.lower() not in MISSING_WORDS]
        nums = [x for x in (_number(v) for v in given) if x is not None]
        distinct = sorted(set(given))
        letter = column_letter(positions[pos] if pos < len(positions) else pos)
        col = Column(pos, letter, header, "empty", len(given), len(distinct), distinct[:8])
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
        named = h.strip().lower()  # a column already named by HuMeta (the copy with HuMeta names, uploaded again)
        if named == "participant_id" or col.kind == "identifier":
            name, standard, construct = "participant_id", "participant_id", "Standard variable"
            notes = "Study code. Never share student numbers, emails, or names."
        elif named == "age_years" or AGE_HEADER.match(h):
            name, standard, construct, sensitivity = "age_years", "age_years", "Standard variable", "quasi_identifier"
        elif re.fullmatch(r"race_eth_(aian|asian|black|hisp|mena|nhpi|white)", named):
            name, standard, construct, sensitivity = named, named, "Standard variable", "quasi_identifier"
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
    split_checklists(rows)
    if text:  # a checklist's question, from the survey or paper, names its group
        by_group: dict[str, list[dict]] = {}
        for r in rows:
            if r.get("kind") == "binary" and r["construct"] and r["construct"] != "Standard variable":
                by_group.setdefault(r["construct"], []).append(r)
        for g, members in by_group.items():
            q = group_question(text, [m["original"] for m in members])
            if q:
                for m in members:
                    m["group_question"] = q
                    if g.startswith("Checklist or codes"):
                        m["construct"] = q.rstrip("?:").strip()[:70]
                    if not m.get("item_text"):
                        m["item_text"], m["item_text_from_group"] = f"{q} [{m['label']}]", True
    name_other_columns(rows)
    return rows


#: What a run of answer columns is about, from words in its column names (checked nearest column first)
GROUPS = [
    ("gender", "Gender", re.compile(r"\b(male|female|man|woman|men|women|transgender|non-?binary|gender|genderqueer|"
                                    r"agender|two-?spirit)\b", re.I)),
    ("race_ethnicity", "Race and ethnicity", re.compile(
        r"\b(race|ethnic\w*|white|caucasian|black|african|asian|latin[oax(]*\w*|hispanic|hipanic|hawaiian|pacific|"
        r"american indian|alaska\w*|native|middle eastern)\b", re.I)),
    ("college", "College or major", re.compile(
        r"\b(college|school of|major|department|undecided|undeclared|business|buisness|engineering|education|"
        r"agriculture|natural resources|arts|letters|humanities|social science|natural science|nursing|"
        r"communication|music|medicine)\b", re.I)),
    ("language", "Language", re.compile(r"\b(english|spanish|language|mandarin|arabic|french)\b", re.I)),
    ("year", "Year in school", re.compile(r"\b(freshman|sophomore|junior|senior|first-?year|graduate student)\b", re.I)),
]
#: An "Other" answer column: "Other", "Other (2)", "Other:", "Other (please specify)", "Not listed"; not "Other Inside"
OTHER = re.compile(r"^\s*(other\s*(\(\d+\))?\s*[:(\-–]?\s*((please\s+)?specify\)?|write[- ]in\)?)?|"
                   r"prefer to self-?describe|self-?describe|not listed)\s*(\(\d+\))?\s*$", re.I)


def other_group(rows: list[dict], i: int) -> tuple[str, str] | None:
    """(name part, label) of what an "Other" column at ``rows[i]`` belongs to, from the columns just before it.

    Checks the two nearest columns before it (skipping other "Other" columns) for a name or standard variable that
    says what the group is; falls back to the nearest column's own name."""
    previous = [r for r in reversed(rows[max(0, i - 6):i]) if not OTHER.match(r["original"])]
    for r in previous[:2]:  # the nearest two columns decide
        if r.get("standard", "").startswith("race_eth"):
            return "race_ethnicity", "Race and ethnicity"
        for key, label, pattern in GROUPS:
            if pattern.search(r["original"]):
                return key, label
    if previous:
        near = previous[0]["label"] or previous[0]["original"]
        return "", f"after {near}"
    return None


def column_group(r: dict) -> tuple[str, str] | None:
    """(key, label) of the group a column's own name says it belongs to: 'Male' -> gender."""
    if r.get("standard", "").startswith("race_eth"):
        return "race_ethnicity", "Race and ethnicity"
    for key, label, pattern in GROUPS:
        if pattern.search(r["original"]):
            return key, label
    return None


def split_checklists(rows: list[dict]) -> None:
    """Split each run of side-by-side 0/1 columns into its groups, and name them.

    Gender, race and ethnicity, and college checkboxes often sit next to each other in one export; each becomes its
    own construct ("Gender", "Race and ethnicity", "College or major"). "Other" columns join the group they follow;
    a column the rules don't recognize joins a group only when it sits between two columns of that group. Columns
    left over keep a checklist named by its first and last column. Standard variables keep their construct."""
    runs: dict[str, list[int]] = {}
    for i, r in enumerate(rows):
        if r["construct"].startswith("Checklist or codes starting at") or (
                r.get("kind") == "binary" and r.get("standard", "").startswith("race_eth")):
            runs.setdefault(r["construct"] if not r.get("standard") else f"_std{i}", []).append(i)
    # race standard columns sit inside a run: join them to the run around them
    ordered = sorted((idx for members in runs.values() for idx in members))
    segments, current = [], []
    for idx in ordered:
        if current and idx != current[-1] + 1:
            segments.append(current)
            current = []
        current.append(idx)
    if current:
        segments.append(current)
    for seg in segments:
        groups = []
        for idx in seg:
            r = rows[idx]
            g = other_group(rows, idx) if OTHER.match(r["original"]) else column_group(r)
            groups.append(g if g and not g[1].startswith("after") else None)
        # an unrecognized column joins a group only between two columns of that group
        for k, g in enumerate(groups):
            if g is None:
                before = next((x for x in reversed(groups[:k]) if x), None)
                after = next((x for x in groups[k + 1:] if x), None)
                if before and before == after:
                    groups[k] = before
        start = 0
        for k in range(1, len(seg) + 1):
            if k == len(seg) or groups[k] != groups[start]:
                part = [rows[idx] for idx in seg[start:k]]
                if groups[start]:
                    label = groups[start][1]
                else:
                    first, last = part[0]["label"][:28], part[-1]["label"][:28]
                    label = f"Checklist or codes: {first}" + (f" ... {last}" if len(part) > 1 else "")
                for r in part:
                    if r["construct"] != "Standard variable":
                        r["construct"] = label
                start = k


def name_other_columns(rows: list[dict]) -> None:
    """Name each "Other" column by the group it follows: 'Other' after 'Male' -> other_gender, "Other: gender"."""
    used = {r["name"] for r in rows}
    for i, r in enumerate(rows):
        if r.get("standard") or not OTHER.match(r["original"]):
            continue
        group = other_group(rows, i)
        if not group:
            continue
        key, label = group
        used.discard(r["name"])
        # "other_" + the group's construct code (as metacode makes it from the label): other_gender
        name = naming.slugify(f"other_{label}" if key else "other", naming.MAX_LENGTH)
        if name in used:
            name = naming.deduplicate(list(used) + [name])[-1]
        used.add(name)
        r["name"] = name
        r["auto_other"] = name  # renamed to the group's construct code if the researcher renames or links the group
        r["label"] = f"Other: {label[0].lower() + label[1:] if not label.startswith('after') else label}"
        before = rows[i - 1] if i else None
        if before and before.get("construct") and before["construct"] != "Standard variable" and \
                before.get("kind") == r.get("kind"):
            r["construct"] = before["construct"]  # stays with its checklist
        elif r.get("construct") in ("", "Other measures", "Free-text answers") or before is None:
            r["construct"] = label if not label.startswith("after") else r["construct"]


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


# ------------------------------------------------------------------ the same item gets the same metadata
def guess_item_number(header: str) -> int | None:
    """The item number a column header suggests: 'SB_1' -> 1, 'CN_10.Embedded' -> 10, 'Q3.Disconnected' -> 3."""
    m = re.search(r"(\d{1,3})(?!.*\d)", re.sub(r"\(.*?\)", "", header or ""))
    return int(m.group(1)) if m else None


def _version(iid: str, lib: Library) -> str | None:
    return ((lib.instruments.get(iid) or {}).get("versions") or [{}])[0].get("version_id")


def standard_item(iid: str, number: int, lib: Library) -> dict:
    """The HuMeta metadata every study gives item ``number`` of Library instrument ``iid``.

    The name is the instrument's prefix and item (as Module 2 names it, e.g. 'gci_q05', or 'sbm_q01' when the Library
    has no item list), and the metadata code's measure and item parts are the instrument's code and the item number,
    so two studies that used the same item get the same name and code."""
    version = _version(iid, lib)
    item = next((i for i in (lib.items(iid, version) if version else []) if str(i.get("number")) == str(number)), None)
    name = naming.item_variable(lib.prefix(iid), item["item_id"] if item else f"q{int(number):02d}")
    text = (item or {}).get("stem") if lib.item_text_allowed(iid) else None
    return {"name": name, "item_id": (item or {}).get("item_id"), "version_id": version,
            "measure_code": metacode.instrument_code(lib, iid), "item_code": metacode.item_code(number, text)}


def standardize(rows: list[dict], study: dict, lib: Library) -> list[dict]:
    """The reviewed rows with shared names applied (a copy; the original headers stay):

    * a column linked to a Library instrument and given its item number gets the instrument's standard item name;
    * a column the researcher matched to a variable already in the catalog ("same item as in another study") gets
      that variable's name and metadata code."""
    used = {r["name"] for r in rows if r.get("include")}
    linked = study.get("shared_constructs") or {}
    for r in rows:  # an "Other" is named other_<its construct's metadata code>, unless the researcher renamed it
        construct = (r.get("construct") or "").strip()
        if r.get("include") and r.get("auto_other") and r["name"] == r["auto_other"] and construct and \
                not construct.startswith("Checklist or codes"):
            code = linked.get(construct) or metacode.construct_code(lib, {"label": construct})
            name = naming.slugify(f"other_{code}", naming.MAX_LENGTH)
            if name not in used:
                used.discard(r["name"])
                used.add(name)
                r["name"], r["label"] = name, f"Other: {construct[0].lower() + construct[1:]}"
    instruments = study.get("shared_instruments") or {}
    numbers = study.get("item_numbers") or {}
    same = study.get("same_as") or {}
    out = []
    for r in rows:
        r = dict(r)
        iid, n = instruments.get(r.get("construct")), numbers.get(r.get("original"))
        if r.get("include") and iid in lib.instruments and n:
            std = standard_item(iid, int(n), lib)
            if r.get("timepoint"):  # the same item at several time points: sbm_q01_pre, sbm_q01_post
                std["name"] = naming.with_timepoint(std["name"], r["timepoint"])
            r.update(name=std["name"], instrument_item=int(n), instrument_id=iid,
                     source=r.get("source") or lib.instruments[iid].get("name", iid))
        elif r.get("include") and same.get(r.get("original")):
            match = same[r["original"]]
            r.update(name=match["variable"], same_as=match)
        out.append(r)
    return out


def _norm_words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def catalog_matches(rows: list[dict], catalog: dict | None, study: dict | None = None) -> dict[str, list[dict]]:
    """For each included column with item wording, the catalog variables with the same wording (other studies' items).

    Columns already given a Library instrument item are skipped: they get the instrument's names."""
    if not catalog:
        return {}
    by_text: dict[str, list[dict]] = {}
    for v in catalog.get("variables") or []:
        key = _norm_words(v.get("item_wording"))
        if len(key.split()) >= 4:
            by_text.setdefault(key, []).append(v)
    instruments = (study or {}).get("shared_instruments") or {}
    out = {}
    for r in included(rows):
        if r.get("construct") in instruments or r.get("standard"):
            continue
        hits = by_text.get(_norm_words(r.get("item_text")))
        if hits:
            seen, unique = set(), []
            for v in hits:  # one entry per distinct name and code
                k = (v["variable"], v.get("metadata_code", ""))
                if k not in seen:
                    seen.add(k)
                    unique.append({"variable": v["variable"], "metadata_code": v.get("metadata_code", ""),
                                   "construct": v.get("construct", ""), "construct_id": v.get("construct_id", ""),
                                   "dataset": catalog["datasets"].get(v["dataset"], {}).get("title", v["dataset"])})
            out[r["original"]] = unique
    return out


def renamed_data(df: pd.DataFrame, rows: list[dict]) -> bytes:
    """The participant rows, only the included columns, renamed to their HuMeta names (CSV). Made in the session."""
    people, _ = participant_rows(df)
    keep = [r for r in included(rows) if r["original"] in people.columns]
    out = people[[r["original"] for r in keep]].copy()
    for r in keep:  # answers exported as text (e.g. "Agree"): their codes
        if r.get("recode"):
            out[r["original"]] = out[r["original"]].map(lambda v, m=r["recode"]: str(m.get(str(v), v)))
    return out.rename(columns={r["original"]: r["name"] for r in keep}).to_csv(index=False).encode()


# ------------------------------------------------------------------ checking the reviewed table
def problems(rows: list[dict], study: dict) -> list[str]:
    """What must be fixed before the download, in plain words: what's wrong, why it matters, and where to fix it.
    Columns with the same problem are listed together."""
    issues = []
    if not (study.get("title") or "").strip():
        issues.append("**No dataset title** (Step 3). People find and cite your data by its title.")
    if not study.get("creators"):
        issues.append("**No authors** (Step 3). The authors get the credit when the data are cited.")
    seen, no_label, no_group = {}, [], []
    for r in included(rows):
        where = f"Column {r['column']} ({r['original']})"
        for p in naming.problems(r["name"]):
            issues.append(f"**{where}**: the HuMeta name `{r['name']}` {p}. Change it in Step 4b, under *HuMeta name*.")
        if r["name"] in seen:
            issues.append(f"**{where}**: the HuMeta name `{r['name']}` is also used for column {seen[r['name']]}. Two "
                          "columns can't share a name: change one in Step 4b, under *HuMeta name*.")
        seen[r["name"]] = r["column"]
        if not (r.get("label") or "").strip():
            no_label.append(r["column"])
        if not (r.get("construct") or "").strip():
            no_group.append(r["column"])
    if no_label:
        issues.append(f"**{_count(no_label, 'column has', 'columns have')} no short label** ({_letters(no_label)}). "
                      "A few words say what each holds. Type them in Step 4b, under *Short label*, or use the button "
                      "below.")
    if no_group:
        issues.append(f"**HuMeta doesn't know what {_count(no_group, 'column', 'columns')} measure** "
                      f"({_letters(no_group)}). Move them into a group in Step 4a, or leave them out of the shared "
                      "data (untick *Include* in Step 4b, or use the button below).")
    return issues


def _count(items: list, one: str, many: str) -> str:
    return f"1 {one}" if len(items) == 1 else f"{len(items)} {many}"


def _letters(columns: list[str], most: int = 12) -> str:
    return ", ".join(columns[:most]) + (" …" if len(columns) > most else "")


IDENTIFYING_HEADER = re.compile(r"\b(ip ?address|e-?mail|phone|first ?name|last ?name|full ?name|street|zip|postcode|"
                                r"latitude|longitude|location ?lat|location ?long|student ?(number|no)|recipient)", re.I)


def needs_look(r: dict) -> str:
    """Why a column is worth a person's look before sharing, in a few plain words ('' if HuMeta is confident).
    Columns left out don't need one."""
    if not r.get("include"):
        return ""
    header = re.sub(r"[_.]+", " ", r.get("original") or "")
    if r.get("sensitivity") == "direct_identifier" or IDENTIFYING_HEADER.search(header):
        return "Could identify someone: leave it out?"
    construct = (r.get("construct") or "").strip()
    if r.get("standard") or construct == "Standard variable":  # participant ID, age, gender, ...: named already
        return ""
    if not construct or construct == "Other measures" or construct.startswith("Checklist or codes"):
        return "Which group does it belong to?"
    if r.get("measure_kind") == "Open response" or r.get("kind") == "text":
        return "Free text: check it can't identify anyone"
    if not (r.get("label") or "").strip():
        return "No short label"
    if r.get("measure_kind") in ("Item", "Rubric criterion") and not (r.get("item_text") or "").strip():
        return "No question wording"
    if r.get("kind") == "likert" and not r.get("scale"):
        return "Answer options missing"
    return ""


def unlabeled(rows: list[dict]) -> list[str]:
    """Included columns with no label (original headers), for a one-click fix."""
    return [r["original"] for r in included(rows) if not (r.get("label") or "").strip()]


def ungrouped(rows: list[dict]) -> list[str]:
    """Included columns with no construct (original headers), for a one-click fix."""
    return [r["original"] for r in included(rows) if not (r.get("construct") or "").strip()]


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


def version_link(text: str) -> dict | None:
    """A previous version's identifier from what the researcher typed: {identifier, identifier_type} for a DOI
    (bare, doi:, or https://doi.org/...) or a web address. None if empty; raises ValueError if it is neither."""
    text = (text or "").strip()
    if not text:
        return None
    found = find_dois(text.replace("https://doi.org/", " ").replace("http://doi.org/", " ").replace("doi:", " "))
    if found:
        return {"identifier": found[0], "identifier_type": "DOI"}
    if re.fullmatch(r"https?://\S+\.\S+", text):
        return {"identifier": text, "identifier_type": "URL"}
    raise ValueError("Give the previous version's DOI (it starts with 10.) or its web address (starting with https://).")


def _link(r: dict) -> str:
    return f"https://doi.org/{r['identifier']}" if r["identifier_type"] == "DOI" else r["identifier"]


def study_record(study: dict, rows: list[dict], p: profile.Profile) -> dict:
    """The HuMeta study record for the dataset, from the study facts the researcher gave."""
    rec = profile.empty_record(p, modules=[m for m in study.get("modules", []) if m in profile.MODULES])
    res, st = rec["resource"], rec["study"]
    res.update({"title": study["title"].strip(), "creators": study.get("creators", []),
                "publisher": study.get("publisher") or "STEMEd+ Commons", "publication_year": study.get("year"),
                "resource_type": "Dataset", "keywords": study.get("keywords", []),
                "description": study.get("description", "")})
    if study.get("dataset_doi"):
        res["identifier"] = {"type": "DOI", "value": study["dataset_doi"]}
    related = [{"identifier": d, "identifier_type": "DOI", "relation": "IsSupplementTo"} for d in study.get("paper_dois", [])]
    related += [{"identifier": d, "identifier_type": "DOI", "relation": "References"} for d in study.get("source_dois", [])]
    if study.get("previous_version"):  # an earlier version of this dataset (DataCite IsNewVersionOf)
        related.append({**study["previous_version"], "relation": "IsNewVersionOf"})
    res["related"] = related
    st["fields"] = study.get("fields") or ["education"]
    st["population"].update({"participant_roles": study.get("participant_roles", []),
                             "human_participants": "direct" if study.get("human_participants", True) else "none",
                             "sample_size": study.get("sample_size"),
                             "description": study.get("population", "")})
    st["design"]["topic"] = study.get("topic") or None
    if study.get("study_designs"):
        st["evidence"]["study_designs"] = list(study["study_designs"])
    if study.get("indigenous_data"):
        st.setdefault("care", {})["indigenous_data"] = study["indigenous_data"]
    if study.get("data_collection_methods"):  # from the measures template's kinds of measure (the Module 1 list)
        st["evidence"]["data_collection_methods"] = list(study["data_collection_methods"])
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
    rows = standardize(rows, study, lib or Library.load())
    issues = problems(rows, study)
    if issues:
        raise ValueError(" ".join(issues))
    p = p or profile.load()
    lib = copy.deepcopy(lib or Library.load())
    _scales_for(rows, study.get("scale_anchors", {}), lib)
    for sid, points in (study.get("custom_scales") or {}).items():  # response options from the measures template
        if sid not in lib.scales:
            lib.scales[sid] = Scale(sid, "; ".join(f"{c} = {lab}" for c, lab in points)[:120], "ordinal" if len(points) > 2
                                    else "nominal", tuple((int(c), lab) for c, lab in points), ())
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
    related = rec["resource"]["related"]
    for label, pub in (study.get("instrument_dois") or {}).items():  # published instruments not in the Library
        doi = plan_model.normalize_doi(pub.get("doi") or "")
        if doi and not (study.get("shared_instruments") or {}).get(label) and \
                not any(r["identifier"].lower() == doi.lower() and r["relation"] == plan_model.INSTRUMENT_RELATION
                        for r in related):
            related.append({"identifier": doi, "identifier_type": "DOI", "relation": plan_model.INSTRUMENT_RELATION})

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
        if r.get("instrument_item"):  # the instrument's item: the same name and code in every study
            std = standard_item(r["instrument_id"], r["instrument_item"], lib)
            shared = (study.get("shared_constructs") or {}).get(r["construct"])
            c_code = shared or metacode.construct_code(lib, {"label": r["construct"]})
            v.instrument_id, v.version_id, v.item_id = r["instrument_id"], std["version_id"], std["item_id"]
            v.metadata_code = metacode.join(c_code, std["measure_code"], std["item_code"])
            v.code_level = metacode.level(measure=True, item=True)
        elif r.get("same_as", {}).get("metadata_code"):
            v.metadata_code = r["same_as"]["metadata_code"]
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
        "schema.json": json.dumps(profile.to_schema_org(rec, lib, p, resource_type="Dataset"), indent=2,
                                  ensure_ascii=False).encode(),
    }
    if rec["resource"].get("identifier"):
        files["datacite.xml"] = profile.to_datacite_xml(rec, lib, p, resource_type="Dataset").encode()
    files["crosswalk.csv"] = _csv([["column", "original_header", "humeta_variable"]]
                                  + [[r["column"], r["original"], r["name"]] for r in included(rows)])
    by = {v.name: v for v in book.variables}
    dictionary = [["column", "original_header", "humeta_variable", "metadata_code", "label", "construct", "type", "values",
                   "item_wording", "sensitivity", "instrument", "instrument_doi", "notes"]]
    linked_ids = study.get("shared_instruments") or {}
    linked_dois = study.get("instrument_dois") or {}
    for r in included(rows):
        v = by.get(r["name"])
        if v is None:
            continue
        # an item's own published instrument (from the measures template) wins over its group's
        iid = r.get("instrument_id") or linked_ids.get(r["construct"])
        pub = ({"doi": r["instrument_doi"], "name": r.get("instrument_name", "")} if r.get("instrument_doi")
               else linked_dois.get(r["construct"]) or {})
        inst_name = lib.instruments[iid].get("name", iid) if iid in lib.instruments else (pub.get("name") or "")
        inst_doi = ((lib.instruments[iid].get("original_citation") or {}).get("doi", "") if iid in lib.instruments
                    else plan_model.normalize_doi(pub.get("doi") or ""))
        dictionary.append([r["column"], r["original"], v.name, v.metadata_code or "", v.label, r["construct"], v.data_type,
                           "; ".join(f"{c} = {lab}" for c, lab in v.values), v.question or "", v.sensitivity,
                           inst_name, inst_doi, v.notes or ""])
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
    previous = study.get("previous_version")
    if previous:
        checked = "" if previous["identifier_type"] == "DOI" else f" (web address checked {time.strftime('%Y-%m-%d')})"
        lines.append(f"New version of: [{previous['identifier']}]({_link(previous)}){checked}")
    lines += ["", "## About the data", "", (res.get("description") or "").strip() or "(Add a description.)", ""]
    if previous:
        lines += ["## Changes from the previous version", "",
                  (study.get("version_changes") or "").strip() or f"({TO_CONFIRM}: say what changed.)", ""]
    lines += [
              "## The metadata files", "", "Made with the [HuMeta Portal](https://humeta.streamlit.app/), following the "
              "[HuMeta profile](https://github.com/stemedplus/humeta-profile).", "", "| File | What it is |", "|---|---|"]
    shared = UPLOAD_FILES + FILE_GROUPS[1][2]  # files that may sit in the deposit beside this README
    lines += [f"| `{name}` | {what} |" for name, what in WHAT_YOU_GET if name in shared]
    if study.get("measure_scores"):
        lines += ["", "## How measure scores are determined", ""]
        for name, sc in study["measure_scores"].items():
            lines.append(f"* **{name}** ({sc['construct']}): {sc['method']}" + (f". {sc['details'].rstrip('.')}." if
                         sc.get("details") else ".") + (f" Score column: `{sc['column']}`." if sc.get("column") else ""))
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
    previous = next((r for r in res.get("related", []) if r.get("relation") == "IsNewVersionOf"), None)
    in_commons = previous and previous["identifier_type"] == "DOI" and previous["identifier"].startswith("10.17613/")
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
        ("Upload four files next to your data",
         (f"This is a new version of [{previous['identifier']}]({_link(previous)}). "
          + ("Open that record in the STEMEd+ Commons Library and choose **New version**: the new data get their own "
             "DOI, both versions stay together under one DOI that always points to the latest, and the old record "
             "shows a newer version exists. Upload the new data file with these four files. " if in_commons else
             "If you can edit that record, add the new data there as a new version; otherwise start a new deposit "
             "(below) and link it to the old one in the record's form. ") if previous else "")
         + "The four: `README.md` and `data-dictionary.csv` (what people read), `humeta.json` (what the HuMeta library catalogue "
         "reads to make your data set's card: without it, the card can't say how the data were collected, who took "
         "part, or how to use them responsibly), and `ddi-codebook.xml` (what data archives read). "
         f"Already deposited? On {record}, add the four files. On Knowledge "
         "Commons: open the record, choose **New version** (or **Edit** if it isn't published yet), upload the files, "
         "keep the data file, and publish. Not deposited yet (published or not)? "
         f"[Start a deposit in the STEMEd+ Data collection]({datasets.DATA_DEPOSIT_URL}) and upload the data with these "
         "four files; the deposit gives the data a DOI to cite in your paper."),
        (datasets.RESTRICTED_DATA_TITLE,
         "If the data file must be restricted (by consent, ethics approval, or because it could identify people), "
         + datasets.restricted_data_markdown().replace("\n\n", " ").replace("\n", " ")),
        ("Fill in the record's form",
         "Paste the README's *About the data* text as the description. "
         + (f"Under **Related works**, add the paper's DOI ({', '.join(papers)}) as *Is supplement to*. " if papers
            else "Once the paper is out, add its DOI under **Related works** as *Is supplement to*. ")
         + (f"Also under **Related works**, add the previous version ({previous['identifier']}) as *Is new version of*"
            + (", with the identifier type set to URL" if previous["identifier_type"] == "URL" else "")
            + " (the New version button adds this link for you). " if previous else "")
         + ("Under **Keywords**, add these exactly; they link your data to other studies of the same constructs and "
            "instruments in HuMeta: " + ", ".join(f"`{k}`" for k in keywords) + "." if keywords
            else "Tip: linking a construct to a HuMeta library catalogue construct (Step 4) gives you HuMeta keywords that connect "
                 "your data to other studies of it.")),
        ("Put it in the STEMEd+ Commons Library",
         f"If the record isn't in the [STEMEd+ Data collection]({datasets.DATA_COLLECTION_URL}) yet, submit it to the "
         "collection from the record's page. By the next morning, your data set has a card in the "
         f"[HuMeta library catalogue]({datasets.DATASETS_PAGE_URL}), Module 6 lists it beside related datasets, and each of your "
         "variables appears in the HuMeta variable catalog, where researchers looking for them can find your data. "
         "To change the card later, use its **Update this card in HuMeta** link."),
        ("The other files",
         "`codebook.csv`/`.json` and `crosswalk.csv` help anyone re-analyzing the data: upload them too if you like. "
         "Keep the rest for yourself: `variable-plan.json` opens in Module 2 (to plan a follow-up study), and "
         "`datacite.json`/`.xml` are for repositories that take DataCite metadata (the STEMEd+ Commons Library makes its "
         "own from the form), and `schema.json` is schema.org JSON-LD for the data set's web page. Other archives (ICPSR, "
         "Dataverse, OSF) accept `ddi-codebook.xml` as documentation."),
    ]


def start_here(rec: dict) -> str:
    """START-HERE.md: the steps, for the researcher (not for upload)."""
    lines = ["# Start here: what to do with these files", "",
             "For you, not for upload. Made by the HuMeta Portal, Module 7.", ""]
    lines += [f"{n}. **{t}.** {b}\n" for n, (t, b) in enumerate(next_steps(rec), 1)]
    lines += ["## Every file in the .zip", "", files_markdown(), ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ new to the Library
def library_additions(rows: list[dict], study: dict, lib: Library | None = None) -> dict:
    """What this dataset could add to the HuMeta library catalogue, as one suggestion file for maintainers to review.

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
