# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The words HuMeta uses, in plain language: for the glossary panel and the "What's this?" notes beside boxes.

Each entry: the everyday word HuMeta shows, the technical term it stands for (shown in small print), and a short
explanation. Keep explanations to one or two sentences, with an example where it helps."""

from __future__ import annotations

#: key -> (everyday word, technical term or "", explanation)
TERMS: dict[str, tuple[str, str, str]] = {
    "metadata": ("Information about your data", "metadata",
                 "Everything someone needs to understand and reuse your data without asking you: what each column "
                 "holds, how it was collected, who made it."),
    "data_dictionary": ("Data dictionary", "",
                        "A table with one row per column of your data file: what the column holds, its answer "
                        "options, and what a blank means. The most useful thing you can share with data."),
    "construct": ("What it measures", "construct",
                  "The idea a set of questions is meant to capture, such as *love for ice cream* or *environmental "
                  "connectedness*. Studies that measure the same thing get linked, even with different surveys."),
    "group": ("Group of columns", "",
              "Columns that belong together: the items of one scale, or the tick boxes of one question. HuMeta "
              "describes each group once, so every column in it gets the same name, definition, and question."),
    "instrument": ("The survey or tool it came from", "instrument or measure",
                   "The questionnaire, interview protocol, rubric, or coding scheme that produced the columns: a "
                   "published one (with a DOI) or one your team wrote."),
    "item": ("Item", "",
             "One question or statement people answered, such as *I look forward to eating ice cream.* Each item is "
             "usually one column."),
    "code": ("Code", "",
             "A category someone applied when coding interviews, observations, drawings, or other work, such as "
             "*River drawn: yes/no*."),
    "scale": ("Answer options", "scale",
              "The choices people had, with the number recorded for each, such as 1 = Strongly agree … 4 = Strongly "
              "disagree. `likert4` means a 4-point rating scale; `selected` means 1 = ticked, 0 = not ticked."),
    "score": ("Calculated score", "derived variable",
              "A column calculated from other columns, such as a total, a mean, or a sum of codes. HuMeta records "
              "the formula, and lists scores apart from the items they're calculated from."),
    "standard": ("Common column", "standard variable",
                 "A column most studies have, such as participant ID, age, gender, or race and ethnicity. HuMeta "
                 "gives it the same name in every study (`age_years`), so data sets can be combined."),
    "name": ("HuMeta name", "variable name",
             "A short, computer-friendly name for a column: lowercase letters, numbers and underscores, at most 32 "
             "characters, such as `lics_1` or `age_years`. Your file keeps its own headers."),
    "label": ("Short label", "variable label",
              "A few words saying what the column is, such as *Age in years* or *Vanilla chosen*."),
    "item_text": ("Question wording", "item text",
                  "The question or statement exactly as participants saw it."),
    "source": ("Published source", "",
               "Where an item came from, if it's from a published scale: a citation or DOI. Blank for items your "
               "team wrote."),
    "sensitivity": ("Could it identify someone?", "sensitivity",
                    "*Direct* identifiers name a person (names, emails, student numbers): don't share these. "
                    "*Indirect* identifiers could identify someone when combined (age, major, race, free text): "
                    "share them with care. Most columns are *not sensitive*."),
    "timepoint": ("Time point or wave", "",
                  "When the same questions are asked more than once (before and after, wave 1 and wave 2). HuMeta "
                  "adds the time point to the end of the name, such as `lics_1_pre`."),
    "doi": ("DOI", "digital object identifier",
            "A permanent link to a paper, data set, or instrument, starting with 10., such as "
            "10.1080/13504622.2026.2708244. It keeps working even if the web page moves."),
    "orcid": ("ORCID iD", "",
              "A free, permanent ID for a researcher (0000-0000-0000-0000), so your work is credited to you and not "
              "to someone with the same name. Get one at orcid.org."),
    "template": ("Measures template", "",
                 "HuMeta's Excel file for describing your measures on your own computer: a *Measures* sheet (one row "
                 "per measure) and an *Items* sheet (one row per column). Upload it back to HuMeta when it's filled in."),
    "library": ("HuMeta library catalogue", "",
                "A shared, reviewed list of constructs, instruments, and answer options. Linking to it connects your "
                "study to others that measured the same thing."),
    "readme": ("README", "",
               "A plain-text description of your data and files that people read first. Upload it with your data."),
    "ddi": ("DDI codebook", "DDI-Codebook 2.5",
            "The same column descriptions in a format data archives and catalogs read. Upload it with your data; "
            "you don't need to open it."),
    "datacite": ("DataCite record", "",
                 "The details a DOI needs (title, authors, year, links) in the format repositories use. You usually "
                 "type these into the repository's form instead; this file is a backup."),
}


def term(key: str) -> str:
    """The everyday word, with the technical term after it when there is one: 'What it measures (construct)'."""
    word, technical, _ = TERMS[key]
    return f"{word} ({technical})" if technical and technical.lower() != word.lower() else word


def explain(key: str) -> str:
    """A "What's this?" note for a box's help text."""
    word, technical, text = TERMS[key]
    return text + (f"\n\nAlso called: {technical}." if technical and technical.lower() != word.lower() else "")


def markdown() -> str:
    """The whole glossary, for the side panel."""
    return "\n\n".join(f"**{w}**" + (f" · *{t}*" if t and t.lower() != w.lower() else "") + f"  \n{x}"
                       for w, t, x in TERMS.values())
