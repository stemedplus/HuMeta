# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Module 7: Describe Existing Data.

For data already collected, published or not, that has little or no metadata: upload the data file and, if there is
one, the paper or report, review HuMeta's proposals for every column, and download the metadata package. New constructs, instruments
and scales can then be suggested to the HuMeta library catalogue. The engine is oem.published; nothing leaves the session
except a Library suggestion, which carries metadata only.
"""

from __future__ import annotations

import hashlib
import io
import json
import re

from pathlib import Path

import pandas as pd
import streamlit as st

from oem import credit, usage
from oem import datacard as DC
from oem import doi_lookup as DL
from oem import glossary as W
from oem import dictionary as DD
from oem import profile as profile_model
from oem import contribute as CI
from oem import guided as G
from oem import naming
from oem import measures_template as MT
from oem import published as PD
from oem import recommend as R
from oem.app.steps import Step, StepFlow, glossary_note, glossary_sidebar, module_intro, module_notes
from oem.app.common import open_review_pull_request, public_submission_warning, render_credit_fields
from oem.app.profile_form import library

K = "m7_"
GUIDED = "Answer HuMeta's questions here"
TEMPLATE = "Upload a filled-in measures template (.xlsx)"
EXAMPLES = Path(__file__).resolve().parents[2] / "examples"  # made-up Love for Ice Cream data, to try HuMeta safely
START = {  # what the researcher has -> (what HuMeta will ask for, rough time, Step 2 route)
    "data": ("Just my data file",
             "HuMeta groups your columns and asks a few questions about each group. Have your survey or protocol to "
             "hand: you can upload it in Step 2 so HuMeta reads the questions for you.", "30–45 minutes", GUIDED),
    "paper": ("My data file and a paper or report",
              "Give the paper's DOI (or PDF) in Step 1a: HuMeta reads the title, authors, and the works it cites, "
              "and, if it can read the text, the question wording.", "20–40 minutes", GUIDED),
    "dictionary": ("My data file and a data dictionary",
                   "Keep the dictionary as a sheet of your data file, or upload it in Step 2. HuMeta checks it "
                   "against the data and uses it to answer most of Step 2.", "15–30 minutes", GUIDED),
    "template": ("A measures template I filled in before",
                 "Upload your data file in Step 1b, then the template in Step 2. HuMeta matches the template to your "
                 "columns, even if you've renamed them.", "10–20 minutes", TEMPLATE),
}
EXAMPLE = pd.DataFrame([
    ["C", "LICS_1", "lics_1", "I look forward to eating ice cream.", "Love for ice cream", "ordinal",
     "1 = Strongly disagree; 2 = Disagree; 3 = Neutral; 4 = Agree; 5 = Strongly agree", "none"],
    ["B", "Age", "age_years", "Age in years", "Standard variable", "numeric", "", "quasi_identifier"],
    ["H", "Flav_1", "flav_vanilla", "Vanilla chosen", "Favorite flavors", "binary", "0 = Not selected; 1 = Selected",
     "none"],
], columns=["column", "original_header", "humeta_variable", "label", "construct", "type", "values", "sensitivity"])


def _profile():
    return profile_model.load()


def render(*, signed_in: bool, publish_disabled: bool, publish_hint: str | None) -> None:
    st.header("7. Describe Existing Data")
    module_intro([":material/schedule: 10–45 minutes", ":material/lock: Your files stay in this session"],
                 "For data already collected, published or not: upload the data file, and the paper or report if there "
                 "is one. HuMeta proposes a name, label, construct, and item wording for every column; you check each "
                 "one and download metadata to deposit with the data.")
    _open_card_link()
    if st.session_state.get(K + "example"):
        _example_banner()
    elif st.session_state.get(K + "card"):
        _card_banner()
    if st.session_state.get(K + "card_error"):
        st.warning("✏️ " + st.session_state[K + "card_error"])
    flow = StepFlow(K, STEPS)  # where you are: filled in at the end, once HuMeta knows how far you can go
    with st.container(key=flow.intro_key):  # shown with Step 1 only
        if not st.session_state.get(K + "example"):
            _start()
    glossary_sidebar()
    _steps(flow, publish_disabled, publish_hint)
    flow.finish()  # not reached after an error: then every step shows, as before
    module_notes("what you upload and get back, privacy, and the words HuMeta uses", _notes)


def _notes() -> None:
    st.markdown("Use this module for any study whose data are already collected: **published or not**, including "
                "finished studies still being written up and theses. Anything new (constructs, instruments, scales) "
                "can go to the HuMeta library catalogue for review in the last step.")
    st.markdown("🔒 **Your files stay in this session.** HuMeta doesn't store them or send them anywhere. A Library "
                "suggestion (the last step, optional) carries metadata only: names, labels, item wording, and counts.")
    _what_you_need()
    glossary_note()


def _steps(flow: StepFlow, publish_disabled: bool, publish_hint: str | None) -> None:
    """The six steps, in order. Each step appears once the one before it is done; all of them stay on the page (so
    nothing typed is forgotten), and _navigation shows one at a time."""
    with flow.step(1):
        st.subheader("1a · The paper or report (optional)")
        paper_only = _paper_step()
        st.subheader("1b · Your data file")
        upload = _uploader("Data file (CSV or Excel)", type=["csv", "tsv", "xlsx", "xlsm"], key=K + "data")
        if not upload:
            st.caption("Upload the data file to continue.")
            return
        data = upload.getvalue()
        try:
            sheets = PD.read_table(upload.name, data)
        except ValueError as error:
            st.error(str(error))
            return
        try:
            grids = DD.read_grids(upload.name, data)
            found = DD.find_dictionary(grids, "")
        except Exception:  # noqa: BLE001 - a dictionary is optional; the data still loads
            grids, found = {}, None
        choices = [s_ for s_ in sheets if not found or s_ != found["sheet"]] or list(sheets)
        sheet = st.selectbox("Sheet to describe", choices, key=K + "sheet") if len(choices) > 1 else choices[0]
        df = sheets[sheet]
        if df.empty or len(df.columns) < 2:
            st.error("That sheet has no table. Check that the column names are in the first row.")
            return
        people, summary = PD.participant_rows(df)
        st.success(f"Read **{len(df.columns)} columns** and **{len(people)} rows** from {upload.name}"
                   + (f" (sheet {sheet})" if len(sheets) > 1 else "") + ".")
        if summary:
            st.warning(f"{len(summary)} row(s) look like summaries (no ID, or percentages), so HuMeta leaves them out of "
                       f"the counts: spreadsheet row(s) {', '.join(str(i + 2) for i in summary[:12])}"
                       + (" ..." if len(summary) > 12 else "") + ". Remove them from the shared file, or explain them in "
                       "the README.")
        others = [s_ for s_ in sheets if s_ != sheet and not (found and s_ == found["sheet"])]
        if others:
            st.caption("Other sheets (" + ", ".join(others) + "): describe them in the README, or come back and choose "
                       "them here.")
        dictionary = DD.find_dictionary(grids, sheet) if grids else None
        if dictionary:
            st.caption(f"📋 Found a data dictionary on the sheet *{dictionary['sheet']}*: Step 2 checks it and uses it.")

    with flow.step(2):
        st.markdown("Now tell HuMeta what your columns are. For each set of questions, it needs:\n\n"
                    "* **what they measure**, such as *love for ice cream* (researchers call this the *construct*);\n"
                    "* **the survey or tool they came from**: a published one, or one your team wrote (the *instrument*);\n"
                    "* **the questions** (the *items*: usually one column each) and **their answer options**;\n"
                    "* **any calculated score**, such as a total or a mean, and how it's calculated.")
        route = st.radio("**First, choose how you'll describe them**", [GUIDED, TEMPLATE], key=K + "route",
                         captions=["HuMeta reads what you give it below (a data dictionary, your survey file, or both), "
                                   "groups your columns, and asks a few questions about each group. Best for most people. "
                                   "You can save your answers as a measures template at the end.",
                                   "Fill in HuMeta's Excel template (a Measures sheet and an Items sheet) on your own "
                                   "computer, then upload it. Also the way to bring back a template you saved earlier."])
        if route == TEMPLATE:
            st.markdown("**1. Download the template.** It already lists every column of your data. If you have a data "
                        "dictionary or your instrument, add them under *Optional* first, so HuMeta fills in what it can.  \n"
                        "**2. Fill it in** in Excel: one row per measure on the *Measures* sheet; on the *Items* sheet, say "
                        "what each column is. The *Start here* sheet explains every column.  \n"
                        "**3. Upload the filled-in template** below.")
        sources = _measure_sources(route, upload.name, data, sheet, grids, dictionary, df)
        questions, text = sources["questions"], "\n".join(t for t in (sources["text"], paper_only) if t).strip()
        facts = PD.paper_facts("\n".join(t for t in (paper_only, sources["pasted"]) if t))
        meta = st.session_state.get(K + "paper_meta")
        if meta:
            facts["doi"] = meta["doi"]

        lib = library()
        aliases = st.session_state.setdefault(K + "aliases", {})
        sig = hashlib.sha1(data + sheet.encode() + text.encode() + str(len(questions)).encode()
                           + repr(sorted(aliases.items())).encode()).hexdigest()
        observed = {c: sorted(set(people[c]) - {""}) for c in people.columns}
        if st.session_state.get(K + "sig") != sig:
            st.session_state[K + "sig"] = sig
            st.session_state[K + "suggested"] = PD.suggest(df, text, lib)
            st.session_state[K + "cards"] = G.build_cards(st.session_state[K + "suggested"], questions,
                                                          df.attrs.get("question_text"), observed, aliases)
        suggested = st.session_state[K + "suggested"]
        if route == TEMPLATE:
            template = _template_upload(suggested, observed)
        else:
            if questions:
                _match_report(suggested, questions, aliases)
            _timepoints(suggested)
            st.markdown("#### Answer HuMeta's questions")
            template = _guided(st.session_state[K + "cards"], suggested, observed)
        if template is None:
            st.info("⏸️ **Describe your measures to continue.** Module 7 continues once every group has its answers.")
            return
        file_tp = st.session_state.get(K + "file_tp", "")
        if file_tp and route == TEMPLATE:  # this whole file is one time point
            template = {**template, "columns": [{**c, "timepoint": c.get("timepoint") or file_tp} for c in template["columns"]]}
        tsig = hashlib.sha1(repr(template).encode() + sig.encode()).hexdigest()
        if st.session_state.get(K + "tsig") != tsig:
            st.session_state[K + "tsig"] = tsig
            rows, extra = MT.apply_template(suggested, template, lib)
            st.session_state[K + "rows"] = rows
            # which columns need a look, decided once, so a column stays in its table while it's fixed
            st.session_state[K + "look"] = {r["original"]: PD.needs_look(r) for r in rows if PD.needs_look(r)}
            _load_template_answers(extra, lib)
        st.success(f"{len(template['constructs'])} construct(s), {len(template['measures'])} measure(s), "
                   f"{len(template['columns'])} column(s) described. Check the details in Step 4.")

    with flow.step(3):
        study = _study_form(facts, len(people), meta)

    with flow.step(4):
        st.subheader("4a · Groups of columns")
        st.markdown("Columns that belong together, such as the tick boxes of one question or the items of one scale, "
                    "form a **group**: one row below. Give each group a clear **name** (what it measures), a "
                    "**one-sentence definition**, and the **question** participants were asked; every column in the group "
                    "gets them. HuMeta filled in what it could: change anything that's wrong. Scores calculated from a "
                    "group's items (a total, a mean, a sum of codes) are listed apart, under *Calculated scores*; their "
                    "formulas are in 4b.")
        moves = st.session_state.setdefault(K + "moves", {})
        moved = PD.move_columns(st.session_state[K + "rows"], moves)
        _repeated_names(moved)
        edits = _group_table(moved)
        _move_control(moved, edits, moves)
        st.session_state[K + "rows_grouped"] = PD.apply_groups(moved, edits)
        st.subheader("4b · Every column")
        st.markdown(
            "One row per column of your file, with what HuMeta proposes. **Change anything that's wrong**, and untick "
            "*Include* for columns you won't share (names, emails, scratch columns).")
        with st.expander("What the table's columns mean", icon=":material/help:"):
            st.markdown("\n".join(f"* **{W.TERMS[k][0]}**: {W.TERMS[k][2]}" for k in (
                "name", "label", "group", "scale", "item_text", "source", "sensitivity"))
                        + "\n* Rename groups in 4a, and move a column to another group with *Move columns* there.")
        # the proposals stay fixed in session state; the table keeps the researcher's edits on top of them
        rows = _review_table(st.session_state[K + "rows_grouped"], lib)
        _groups_and_scales(rows, study, lib)
        _same_items(rows, study, lib)
        rows = PD.standardize(rows, study, lib)  # shared names for instrument items and items matched in the catalog

    with flow.step(5):
        issues = PD.problems(rows, study)
        if issues:
            _fix_these(issues, rows)
            return
        try:
            files = PD.build_package(rows, study, lib, _profile())
        except ValueError as error:
            st.error(str(error))
            return
        dictionary = pd.read_csv(io.BytesIO(files["data-dictionary.csv"]), dtype=str).fillna("")
        st.success(f"Ready: metadata for {len(dictionary)} variables in {len(files)} files.")
        st.caption("This is your data dictionary: one row per column you're sharing. Look it over once more; to change "
                   "something, go back to Step 4.")
        st.dataframe(dictionary, hide_index=True, use_container_width=True)
        _card_preview(files)
        checks = profile_model.validate(json.loads(files["humeta.json"]))
        errors = [i for i in checks if i.severity == "error"]
        if errors:
            with st.expander(f"⚠️ {len(errors)} thing(s) to check before you share", expanded=True):
                st.caption("You can download now; these are worth fixing before the data go public. Most are filled in "
                           "under Step 3 (ethics and sharing).")
                for i in errors:
                    st.markdown(f"* **{_field_name(i.element)}**: "
                                + ("not filled in yet." if i.message.strip() == "Required." else i.message))
        slug = re.sub(r"[^a-z0-9]+", "-", study["title"].lower()).strip("-")[:40] or "dataset"
        st.download_button("⬇️ Download the metadata (.zip)", PD.zip_package(files), file_name=f"HuMeta-metadata-{slug}.zip",
                           mime="application/zip", type="primary")
        with st.container(border=True):  # every file, in plain sight: what goes in the deposit, and what doesn't
            st.markdown("#### What to do with each file in the .zip")
            cols = st.columns(len(PD.FILE_GROUPS))
            for col, (heading, line, names) in zip(cols, PD.FILE_GROUPS):
                col.markdown(f"**{heading}**  \n{line}\n\n" + "\n".join(f"* `{n}`" for n in names))
            st.caption("📌 `humeta.json` makes your data set's card in the HuMeta library catalogue: how the data were collected, who "
                       "took part, and how to use them responsibly. Without it, the card shows only the data dictionary.")
            with st.expander("What each file is"):
                st.markdown("\n".join(f"* `{n}` · **{PD.WHAT_TO_DO.get(n, '')}.** {w}" for n, w in PD.WHAT_YOU_GET))
        with st.container(border=True):
            st.markdown("**Optional: your data with HuMeta column names.** A copy of your data file with only the columns "
                        "you included, renamed to the HuMeta names above, without summary rows. If you share this copy, "
                        "your columns match every other study that uses the same names. Made here in your session; "
                        "HuMeta keeps nothing. Check it against the original before sharing.")
            st.download_button("⬇️ Data with HuMeta column names (.csv)", PD.renamed_data(df, rows),
                               file_name=f"{slug}-humeta-names.csv", mime="text/csv", key=K + "renamed")
        st.subheader("What to do with the files")
        st.caption("The same steps are in START-HERE.md in the .zip.")
        with st.container(border=True):
            st.markdown("\n".join(f"{n}. **{title}.** {body}" for n, (title, body)
                                   in enumerate(PD.next_steps(json.loads(files["humeta.json"])), 1)))

    with flow.step(6):
        if st.session_state.get(K + "example"):  # made-up data never goes to the Library
            st.info("🍦 In the example, nothing can be sent to the Library: look around, and use your own data to send "
                    "something for real.")
            publish_disabled, publish_hint = True, "Not in the example."
        st.subheader("6a · What's new: constructs, instruments, scales")
        _suggest_additions(rows, study, lib, publish_disabled, publish_hint)
        st.subheader("6b · Your survey, protocol, or coding scheme")
        _contribute_instrument(rows, study, lib, publish_disabled, publish_hint)


FIELD_NAMES = {"human_subjects_review": "Ethics review", "consent": "Consent to take part",
               "consent_for_sharing": "Consent for data sharing", "identifiability": "Identifiability of the shared file",
               "access_level": "Access", "research_field": "Field", "participant_role": "Who took part",
               "participant_roles": "Who took part", "study_designs": "Study design", "indigenous_data":
               "Indigenous data (under Ethics and sharing)", "sample_size": "Number of participants",
               "creators": "Authors", "title": "Dataset title"}


def _field_name(element: str) -> str:
    """'study.governance.consent_for_sharing' -> 'Consent for data sharing': the words Step 3 uses."""
    parts = [x for x in re.split(r"[.\[\]]", element or "") if x and not x.isdigit()]
    last = parts[-1] if parts else element
    return FIELD_NAMES.get(last) or last.replace("_", " ").capitalize()


STEPS = [  # Step(title, short name, why it matters, what's needed to go on)
    Step("Your paper and your data file", "Files",
     "HuMeta reads your data file, and the paper if there is one, so it can propose a description for every column.",
     "Upload your data file to go on."),
    Step("Describe your measures", "Measures",
     "Here HuMeta learns what your columns mean: the most important step, and usually the longest.",
     "Answer every group's questions (or upload your filled-in template) to go on."),
    Step("About the dataset", "Dataset",
     "What people see first when they find your data: title, authors, and how the data were collected and may be "
     "shared.", ""),
    Step("Check the groups, then every column", "Columns",
     "HuMeta's proposals, for you to check. Anything wrong here ends up in your files, so it's worth a careful look.",
     ""),
    Step("Check and download", "Download", "Your metadata files, ready to share with your data.",
     "Fix the list above to go on. (Step 6 is optional.)"),
    Step("Add to the HuMeta library catalogue (optional)", "Library",
     "Share what's new (constructs, instruments, answer options) so others can reuse them and studies get linked.",
     ""),
]


def _fix_these(issues: list[str], rows: list[dict]) -> None:
    """Step 5's list of what to fix, with one-click fixes where there is an obvious one."""
    st.warning("**Almost there. Fix these, and the download appears here.**\n\n" + "\n".join(
        f"* {i}" for i in issues[:20]) + (f"\n* … and {len(issues) - 20} more" if len(issues) > 20 else ""))
    unlabeled, ungrouped = PD.unlabeled(rows), PD.ungrouped(rows)
    c1, c2 = st.columns(2)
    if unlabeled and c1.button(f"Use the original headers as labels ({len(unlabeled)})", key=K + "fix_labels"):
        _change_proposals({o: {"label": o} for o in unlabeled})
    if ungrouped and c2.button(f"Leave out the columns with no group ({len(ungrouped)})", key=K + "fix_groups"):
        _change_proposals({o: {"include": False} for o in ungrouped})


def _change_proposals(changes: dict[str, dict]) -> None:
    """Change HuMeta's proposals for some columns (by original header): Step 4b shows them, with any edits on top."""
    st.session_state[K + "rows"] = [{**r, **changes.get(r["original"], {})} for r in st.session_state[K + "rows"]]
    st.rerun()


class _ExampleFile:
    """A made-up example file, in the shape of an uploaded one."""

    def __init__(self, name: str, shown: str):
        self.path, self.name = EXAMPLES / name, shown

    def getvalue(self) -> bytes:
        return self.path.read_bytes()


EXAMPLE_FILES = {K + "data": _ExampleFile("ice-cream-data.csv", "ice-cream-data.csv"),
                 K + "instrument": [_ExampleFile("ice-cream-survey.qsf", "ice-cream-survey.qsf")]}


def _uploader(label: str, **kw):
    """st.file_uploader, except in the example, which uses the made-up files."""
    key = kw.get("key", "")
    if st.session_state.get(K + "example") and key in EXAMPLE_FILES:
        files = EXAMPLE_FILES[key]
        st.caption("🍦 Example file: " + ", ".join(f"`{f.name}`" for f in (files if isinstance(files, list) else [files]))
                   + " (made up).")
        if isinstance(files, list):
            st.session_state[key] = files  # later steps look for the instrument file here
        return files
    return st.file_uploader(label, **kw)


def _start() -> None:
    """How do you want to start? What you have (it says what HuMeta will ask for and roughly how long it takes), the
    made-up example, or updating a Library card."""
    ss = st.session_state
    st.markdown("**How do you want to start?**")
    have, example, card = st.columns([2, 1, 1])
    with have.container(border=True):
        st.markdown("📂 **What do you have?**")
        choice = st.radio("What do you have?", list(START), key=K + "start", format_func=lambda k: START[k][0],
                          label_visibility="collapsed", on_change=_on_start)
        what, minutes, _ = START[choice][1:]
        st.caption(f"{what} **Roughly {minutes}.** You can save your answers and come back.")
        st.markdown(":green-badge[:material/arrow_downward: Then Step 1, just below]")
    with example.container(border=True):
        st.markdown("🍦 **Try the example**")
        st.caption("Made-up data: every step, nothing to upload.")
        if st.button("Try it with made-up data", key=K + "example_on", use_container_width=True):
            _reset(rerun=False)
            ss[K + "example"] = True
            ss[K + "route"] = GUIDED
            ss[K + "answers"] = json.loads((EXAMPLES / "ice-cream-answers.json").read_text())
            ss[K + "title"] = "Love for ice cream (made-up example data)"
            ss[K + "authors"] = "Example, Rosa\nSample, Sam"
            usage.count(usage.path(ss.get("app_mode", ""), "try-the-example"), event=True)
            st.rerun()
    with card.container(border=True):
        st.markdown("🗂️ **Updating a Library card?**")
        st.caption("Upload the humeta.json from your deposit, and Step 3 starts from what it says.")
        with st.popover("Upload humeta.json", use_container_width=True):
            _card_upload()


def _open_card_link() -> None:
    """The Library card's "Update this card in HuMeta" link (?module=7&card=<record id>): read that deposit's
    humeta.json once, and fill in Step 3 from it."""
    ss = st.session_state
    rid = st.query_params.get("card")
    if not rid or ss.get(K + "card_link") == rid:
        return
    ss[K + "card_link"] = rid
    try:
        record = DC.fetch_humeta(rid)
    except ValueError as error:
        ss[K + "card_error"] = str(error)
        return
    except Exception:  # noqa: BLE001 - network: the researcher can upload the file instead
        ss[K + "card_error"] = ("HuMeta couldn't read that deposit's humeta.json just now. Download it from your deposit "
                                "and upload it under *Updating a Library card?*.")
        return
    usage.count(usage.path(ss.get("app_mode", ""), "card-link"), event=True)
    _load_card(record, f"STEMEd+ Library record {rid}")


def _card_upload() -> None:
    """Updating a Library card? Upload the deposit's humeta.json: Step 3 starts from what it says."""
    ss = st.session_state
    upload = st.file_uploader("humeta.json", type=["json"], key=K + "card_file")
    if upload is None:
        return
    seen = hashlib.sha256(upload.getvalue()).hexdigest()
    if ss.get(K + "card_seen") == seen:
        return
    ss[K + "card_seen"] = seen
    try:
        record = DC.read_humeta(upload.getvalue())
    except ValueError as error:
        st.error(str(error))
        return
    _load_card(record, upload.name)
    st.rerun()


def _load_card(record: dict, source: str) -> None:
    ss = st.session_state
    ss.pop(K + "card_error", None)
    ss[K + "card"] = {"title": (record.get("resource") or {}).get("title") or "your data set", "source": source}
    _set_prefill(DC.step3_answers(record), force=True)
    edits = ss.setdefault(K + "group_edits", {})
    for group, definition in DC.construct_definitions(record).items():
        edits.setdefault(group, {"name": group, "question": ""}).setdefault("definition", definition)


def _card_banner() -> None:
    card = st.session_state[K + "card"]
    with st.container(border=True):
        st.markdown(f"✏️ **Updating the Library card for *{card['title']}*.** Step 3 is filled in from its "
                    f"`humeta.json` ({card['source']}): check it there. Upload the data file as before, so HuMeta can "
                    "describe every column again; the preview in Step 5 shows the updated card. Then add the new files "
                    "to your deposit as a new version.")


def _card_preview(files: dict[str, bytes]) -> None:
    """Step 5: how the data set will look in the HuMeta library catalogue, from the files just made."""
    p, lib = _profile(), library()
    record = json.loads(files["humeta.json"])
    label = lambda vocab, term: p.label(vocab, term) if term else ""  # noqa: E731
    html = DC.preview_html(record, files["data-dictionary.csv"].decode("utf-8"), files.get("README.md", b"").decode("utf-8"),
                           label, lambda cid: (lib.constructs.get(cid) or {}).get("label", cid),
                           flag="Made-up example" if st.session_state.get(K + "example") else "")
    with st.expander("👀 Preview: how your data set will look in the HuMeta library catalogue", expanded=True):
        st.caption("Once you deposit these files in the STEMEd+ Data collection, the HuMeta library catalogue shows this card "
                   "(updated each morning). Anything missing is listed at the end, with the step that fills it in.")
        st.html(html)


def _example_banner() -> None:
    with st.container(border=True):
        st.markdown("🍦 **You're trying HuMeta with made-up data**: a short survey about loving ice cream (20 pretend "
                    "students), and the survey file it came from. Step 2's questions are already answered, so you can "
                    "click through every step: open any group to see what HuMeta asks, and change anything. Nothing "
                    "you do here is sent anywhere.")
        if st.button("Stop the example and use my own data", key=K + "example_off"):
            _reset()


def _on_start() -> None:
    st.session_state[K + "route"] = START[st.session_state[K + "start"]][3]


def _reset(rerun: bool = True) -> None:
    """Start Module 7 again: forget every answer, file, and choice (and the Library card a link opened)."""
    if "card" in st.query_params:
        del st.query_params["card"]
    for key in [k for k in st.session_state if isinstance(k, str) and k.startswith(K)]:
        del st.session_state[key]
    if rerun:
        st.rerun()


def _what_you_need() -> None:
    with st.expander("📋 What you upload, and what you get back"):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### What you upload")
            for name, need, what in PD.WHAT_TO_UPLOAD:
                st.markdown(f"**{name}** ({need})  \n{what}")
        with c2:
            st.markdown("#### What you get")
            st.markdown("A .zip of metadata files:\n\n" + "\n".join(f"* `{name}`: {what}" for name, what in PD.WHAT_YOU_GET))
        st.markdown("**👀 An example: three rows of a data dictionary.** One row per column of your file, with its "
                    "original header, so anyone reusing the data knows what each column holds.")
        st.dataframe(EXAMPLE, hide_index=True, use_container_width=True)


def _study_form(facts: dict, n_rows: int, meta: dict | None = None) -> dict:
    p = _profile()
    ss = st.session_state
    _apply_prefill()
    if not ss.get(K + "pdoi") and facts.get("doi"):
        ss[K + "pdoi"] = facts["doi"]
    if not ss.get(K + "sources") and facts.get("dois") and not meta:
        ss[K + "sources"] = "\n".join(d for d in facts["dois"] if d != facts.get("doi"))
    pick = lambda vocab, label, key, default=None: st.selectbox(  # noqa: E731
        label, [None] + [t["id"] for t in p.vocab(vocab)], key=K + key,
        index=([None] + [t["id"] for t in p.vocab(vocab)]).index(default) if default else 0,
        format_func=lambda t: "Choose..." if t is None else p.label(vocab, t))
    if meta:
        st.caption(f"Filled in from the paper's DOI ({meta['doi']}): check and change anything.")
    elif ss.get(K + "lookup_error"):
        st.warning(ss[K + "lookup_error"])
    title = st.text_input("Dataset title *", key=K + "title", placeholder="Data for: the paper's title (doi:10.xxxx/xxxxx)")
    authors = st.text_area("Authors *, one per line: Family, Given; ORCID iD (optional)", key=K + "authors",
                           placeholder="Family, Given; 0000-0000-0000-0000\nFamily, Given", height=90,
                           help=W.explain("orcid"))
    c1, c2, c3 = st.columns(3)
    year = c1.number_input("Year (of the data)", 1950, 2100, step=1, key=K + "year",
                           **({} if K + "year" in ss else {"value": None}))
    publisher = c2.text_input("Where the data are (publisher)", key=K + "publisher",
                              **({} if K + "publisher" in ss else {"value": "STEMEd+ Commons"}))
    sample = c3.number_input("Number of participants", 0, step=1, key=K + "n",
                             **({} if K + "n" in ss else {"value": facts.get("sample_size") or n_rows}))
    c1, c2 = st.columns(2)
    dataset_doi = c1.text_input("Dataset DOI (if it has one)", key=K + "ddoi", placeholder="10.xxxx/xxxxx",
                                help=W.explain("doi") + " No DOI yet? Leave it blank: the repository gives you one "
                                                        "when you deposit the data.")
    paper_doi = c2.text_input("Paper DOI (if published)", key=K + "pdoi", placeholder="10.xxxx/xxxxx",
                              on_change=_on_study_doi,
                              help="Type or paste it, then press Enter: HuMeta fills in the title, authors, and ORCID iDs "
                                   "that are still empty.")
    typed = st.text_area("DOIs of instruments, scales, or other works the data draw on, one per line"
                         + (": HuMeta added the works the paper cites in its methods. Delete any the data don't draw "
                            "on, and add others." if meta or facts.get("dois") else "."),
                         key=K + "sources", height=130,
                         placeholder="10.xxxx/xxxxx (one DOI per line; a note after it is fine)")
    sources, bad, notes = [], [], {}
    for line in (typed or "").splitlines():
        if line.strip():
            found = PD.find_dois(line.replace("https://doi.org/", " ").replace("doi:", " "))
            (sources.extend(found) if found else bad.append(line.strip()))
            if found:
                notes[found[0]] = line.split(found[0], 1)[-1].strip(" ()-–—·\t")
    if bad:
        st.warning("Not a DOI (a DOI starts with 10., e.g. 10.1080/13504622.2026.2708244): " + "; ".join(bad[:5]))
    c1, c2 = st.columns(2)
    prev_text = c1.text_input("Previous version of this data set (its DOI or web address), if any", key=K + "prev",
                              placeholder="10.xxxx/xxxxx or https://...",
                              help="An earlier version, for example in the STEMEd+ Commons Library. The new version is "
                                   "linked to it (Is new version of), and the next steps say how to keep both together.")
    previous = None
    try:
        previous = PD.version_link(prev_text)
    except ValueError as error:
        c1.warning(str(error))
    changes = c2.text_area("What changed from the previous version?", key=K + "prev_changes", height=68,
                           disabled=not previous,
                           placeholder="e.g. Added a data dictionary; removed summary rows; renamed columns.")
    if previous and previous["identifier_type"] == "URL":
        c1.caption("A web address works, but can break: use the record's page, not a download link. If the old data "
                   "are yours to share, depositing them gives them a DOI.")
    description = st.text_area("Short description of the data", key=K + "desc", height=80,
                               placeholder="What the data are, from whom, and how they were collected.")
    keywords = st.text_input("Keywords, separated by commas", key=K + "kw", placeholder="keyword, keyword")
    c1, c2 = st.columns(2)
    fields = c1.multiselect("Field(s)", [t["id"] for t in p.vocab("research_field")],
                            format_func=lambda t: p.label("research_field", t), key=K + "fields",
                            **({} if K + "fields" in ss else {"default": ["education"]}))
    roles = c2.multiselect("Who took part", [t["id"] for t in p.vocab("participant_role")],
                           format_func=lambda t: p.label("participant_role", t), key=K + "roles")
    population = st.text_input("Who took part, in a sentence", key=K + "pop",
                               placeholder="For example: 212 first-year students in two introductory geology courses",
                               help="Shown on your data card in the HuMeta library catalogue, under Who took part.")
    designs = st.multiselect("Study design", [t["id"] for t in p.vocab("study_design")],
                             format_func=lambda t: p.label("study_design", t), key=K + "designs",
                             placeholder="For example: cross-sectional, pre/post, qualitative")
    with st.expander("Ethics and sharing (HuMeta checks these before open sharing)", expanded=False):
        c1, c2 = st.columns(2)
        with c1:
            review = pick("human_subjects_review", "Ethics review", "review", "exempt" if facts.get("exempt") else None)
            consent = pick("consent", "Consent to take part", "consent")
            sharing = pick("consent_for_sharing", "Consent for data sharing", "sharing")
        with c2:
            ident = pick("identifiability", "Identifiability of the shared file", "ident")
            access = pick("access_level", "Access", "access")
            gov = st.text_input("Notes (for example, IRB number)", value=f"IRB {facts['irb']}" if facts.get("irb") else "",
                                key=K + "gov")
        indigenous = pick("indigenous_data", "Do the data come from or concern Indigenous peoples or lands?",
                          "indigenous")
    creators = []
    for line in (authors or "").splitlines():
        if line.strip():
            name, _, orcid = line.partition(";")
            creators.append({"name": name.strip(), **({"orcid": orcid.strip()} if orcid.strip() else {})})
    return {"title": title, "creators": creators, "year": int(year) if year else None, "publisher": publisher,
            "dataset_doi": dataset_doi.strip(), "paper_dois": [paper_doi.strip()] if paper_doi.strip() else [],
            "source_dois": sources, "source_notes": notes, "description": description, "previous_version": previous,
            "version_changes": (changes or "").strip() if previous else "",
            "keywords": [k.strip() for k in (keywords or "").split(",") if k.strip()], "fields": fields,
            "participant_roles": roles, "sample_size": int(sample) if sample else None,
            "population": (population or "").strip(),
            "study_designs": designs, "indigenous_data": indigenous,
            "human_subjects_review": review, "consent": consent, "consent_for_sharing": sharing,
            "identifiability": ident, "access_level": access, "governance_notes": gov or None,
            "construct_definitions": st.session_state.get(K + "defs", {}),
            "shared_constructs": st.session_state.get(K + "shared", {}),
            "scale_anchors": st.session_state.get(K + "anchors", {})}


def _review_table(rows: list[dict], lib) -> list[dict]:
    """Step 4b: the columns that need a look first, then (folded away) the ones HuMeta is confident about. Which table
    a column is in comes from HuMeta's proposal, so a column stays put while you fix it. Returns every row, edited, in
    the file's order."""
    scales = sorted(set(lib.scales) | {f"likert{k}" for k in range(3, 8)} | {"present01", ""}
                    | set(st.session_state.get(K + "custom_scales") or {}))
    config = {
        "include": st.column_config.CheckboxColumn("Include", width="small",
                                                   help="Untick to leave the column out of the shared data."),
        "why": st.column_config.TextColumn("Why look", help="What HuMeta wasn't sure about."),
        "column": st.column_config.TextColumn("Col", width="small"),
        "original": st.column_config.TextColumn("Original header"),
        "observed": st.column_config.TextColumn("What's in it"),
        "construct": st.column_config.TextColumn("Group (what it measures)", help=W.explain("construct")),
        "name": st.column_config.TextColumn("HuMeta name", help=W.explain("name")),
        "label": st.column_config.TextColumn("Short label", help=W.explain("label")),
        "scale": st.column_config.SelectboxColumn("Answer options", options=scales, help=W.explain("scale")),
        "sensitivity": st.column_config.SelectboxColumn("Could it identify someone?", options=list(PD.SENSITIVITY),
                                                        help=W.explain("sensitivity")),
        "item_text": st.column_config.TextColumn("Question wording", width="large", help=W.explain("item_text")),
        "source": st.column_config.TextColumn("Published source", help=W.explain("source")),
        "notes": st.column_config.TextColumn("Notes"),
    }
    order = ["include", "column", "original", "construct", "name", "label", "observed", "scale", "item_text", "source",
             "sensitivity", "notes"]

    def table(part: list[dict], name: str, first: list[str]) -> list[dict]:
        shape = hashlib.sha1("|".join(r["original"] for r in part).encode()).hexdigest()[:8]
        edited = st.data_editor(pd.DataFrame(part), key=f"{K}table_{name}_{shape}", hide_index=True,
                                use_container_width=True, num_rows="fixed",
                                column_order=first + [c for c in order if c not in first],
                                disabled=["column", "original", "observed", "construct", "why"], column_config=config)
        return edited.fillna("").to_dict("records")

    flags = st.session_state.get(K + "look")
    if flags is None:
        flags = {r["original"]: PD.needs_look(r) for r in rows if PD.needs_look(r)}
    look = [{**r, "why": flags[r["original"]]} for r in rows if r["original"] in flags]
    rest = [r for r in rows if r["original"] not in flags]
    edited = []
    if look:
        st.markdown(f"**{len(look)} column(s) need a look.** *Why look* says what HuMeta wasn't sure about. Fix what's "
                    "wrong; rows stay here after you fix them.")
        edited += table(look, "look", ["include", "why"])
    else:
        st.success("HuMeta is confident about every column. Look them over below all the same.")
    if rest:
        with st.expander(f"The other {len(rest)} column(s): HuMeta is confident about these", expanded=not look):
            edited += table(rest, "rest", [])
    by_original = {r["original"]: {k: v for k, v in r.items() if k != "why"} for r in edited}
    return [by_original.get(r["original"], r) for r in rows]


def _groups_and_scales(rows: list[dict], study: dict, lib) -> None:
    groups = []
    for r in PD.included(rows):
        if r["construct"] and r["construct"] != "Standard variable" and r["construct"] not in groups:
            groups.append(r["construct"])
    shared_ids = [None] + sorted(lib.constructs, key=lambda c: lib.constructs[c]["label"])
    with st.expander(f"Link your {len(groups)} construct(s) to the HuMeta library catalogue", expanded=True):
        st.caption("Link each construct: **studies that "
                   "link the same Library construct are connected, even when they used different instruments**, and "
                   "studies that link the same instrument are connected more closely still. HuMeta pre-selects a match "
                   "when the name fits one in the Library; check it.")
        # definitions are in the group table (4a), kept by the group's proposed name
        defs = {}
        for proposed, e in (st.session_state.get(K + "group_edits") or {}).items():
            if e.get("definition"):
                defs[e.get("name") or proposed] = e["definition"]
        st.session_state[K + "defs"] = defs
        shared = st.session_state.setdefault(K + "shared", {})
        instruments = st.session_state.setdefault(K + "instruments", {})
        wording = CI.match_library_items(rows, lib)  # items whose wording is a Library instrument's item
        st.session_state[K + "wording_matches"] = wording
        for g in groups:
            sources = [r.get("source", "") for r in PD.included(rows) if r["construct"] == g]
            st.markdown(f"**{g}**" + (f"  \n*{defs[g]}*" if defs.get(g) else "  \n*(no definition yet: add one in 4a)*"))
            c1, c2 = st.columns(2)
            ckey, ikey = K + "shared_" + g, K + "instrument_" + g
            if ckey not in st.session_state:
                st.session_state[ckey] = PD.match_construct(g, lib)
            shared[g] = c1.selectbox("Same as a Library construct?", shared_ids, key=ckey,
                                     format_func=lambda c: "No (new to the Library)" if c is None else lib.constructs[c]["label"])
            choices = PD.instrument_choices(shared[g], lib)
            measuring = {i["id"] for i in lib.instruments_for_constructs([shared[g]])} if shared[g] else set()
            if ikey not in st.session_state or st.session_state[ikey] not in [None] + choices:
                st.session_state[ikey] = PD.match_instrument(sources, lib) or CI.instrument_for_group(
                    [r for r in PD.included(rows) if r["construct"] == g], wording)
            if st.session_state[ikey] and CI.instrument_for_group(
                    [r for r in PD.included(rows) if r["construct"] == g], wording) == st.session_state[ikey]:
                c2.caption("🔗 Found by matching your items' wording to this instrument's items.")
            instruments[g] = c2.selectbox(
                "Measured with a Library instrument?", [None] + choices, key=ikey,
                format_func=lambda i: "No, or not in the Library" if i is None else (
                    lib.instruments[i].get("name", i) + (f" ({lib.instruments[i]['acronym']})" if lib.instruments[i].get("acronym") else "")
                    + (" ✓ measures this construct" if i in measuring else "")))
            idois = st.session_state.setdefault(K + "idois", {})
            if not instruments[g]:  # a published instrument not in the Library: linked by its DOI
                d1, d2 = st.columns(2)
                doi = d1.text_input("Not in the Library? Its DOI, if it's published", key=f"{K}idoi_{g}",
                                    placeholder="10.xxxx/xxxxx",
                                    help="Studies that give the same DOI are linked, even before the instrument is "
                                         "added to the Library.")
                iname = d2.text_input("Its name", key=f"{K}iname_{g}", value=next((s for s in sources if s), ""))
                found = PD.find_dois(doi.replace("https://doi.org/", " ").replace("doi:", " ")) if doi.strip() else []
                if doi.strip() and not found:
                    d1.warning("That isn't a DOI (it starts with 10.).")
                idois[g] = {"doi": found[0], "name": iname} if found else {}
            else:
                idois.pop(g, None)
            links = ([f"`humeta:construct:{shared[g]}`"] if shared[g] else []) + (
                [f"`humeta:instrument:{instruments[g]}`"] if instruments[g] else []) + (
                [f"`humeta:instrument-doi:{idois[g]['doi'].lower()}`"] if (idois.get(g) or {}).get("doi") else [])
            if links:
                st.caption("Connects through " + " and ".join(links) + ". These keywords go on your deposit (see the "
                           "steps after the download).")
            else:
                st.caption("Not linked yet. If it's new to the Library, suggest it in Step 6; once it is added, add its "
                           "keyword to your deposit.")
            if instruments[g]:
                _item_numbers(g, instruments[g], [r for r in PD.included(rows) if r["construct"] == g], lib)
    rating = sorted({r["scale"] for r in PD.included(rows) if re.fullmatch(r"likert\d", r.get("scale") or "")})
    if rating:
        with st.expander("Name the points of your rating scale(s)", expanded=True):
            st.caption("As participants saw them, for example 1 = Strongly agree. Check the paper's methods section.")
            anchors = st.session_state.setdefault(K + "anchors", {})
            for s in rating:
                k = int(s[-1])
                cols = st.columns(k)
                anchors[s] = [cols[i].text_input(f"{s}: {i + 1} =", key=f"{K}anchor_{s}_{i}") for i in range(k)]
    study["construct_definitions"] = st.session_state.get(K + "defs", {})
    study["custom_scales"] = st.session_state.get(K + "custom_scales", {})
    study["data_collection_methods"] = st.session_state.get(K + "methods", [])
    study["measure_scores"] = st.session_state.get(K + "measure_scores", {})
    study["shared_constructs"] = {g: c for g, c in st.session_state.get(K + "shared", {}).items() if c}
    study["shared_instruments"] = {g: i for g, i in st.session_state.get(K + "instruments", {}).items() if i}
    study["instrument_dois"] = {**st.session_state.get(K + "template_dois", {}),
                                **{g: d for g, d in st.session_state.get(K + "idois", {}).items() if d.get("doi")}}
    study["item_numbers"] = {o: n for o, n in st.session_state.get(K + "items", {}).items() if n}
    study["scale_anchors"] = st.session_state.get(K + "anchors", {})


def _suggest_additions(rows, study, lib, publish_disabled, publish_hint) -> None:
    rec = PD.library_additions(rows, study, lib)
    empty = PD.additions_problems(rec)
    if empty:
        st.caption(empty[0])
        return
    st.markdown(f"This dataset could add **{len(rec['constructs'])} construct(s)**, "
                f"**{len(rec['instruments'])} instrument(s)** with their items, and **{len(rec['scales'])} rating "
                "scale(s)** to the HuMeta library catalogue, so the next researcher can reuse them. Library maintainers review "
                "every suggestion before anything is added. Name a **source** for items in Step 4 to include them "
                "as an instrument.")
    with st.expander("What would be sent"):
        st.json({k: v for k, v in rec.items() if k != "variable_names"} | {"variable_names": f"{len(rec['variable_names'])} names"})
    public_submission_warning()
    with st.form(K + "additions"):
        given = render_credit_fields(K + "additions")
        ok = st.checkbox("I confirm this contains no data and no confidential information, and may be published.")
        sent = st.form_submit_button("Send to the HuMeta library catalogue for review", disabled=publish_disabled, help=publish_hint)
    if sent:
        rec["credit"] = given
        issues = credit.credit_problems(given) + ([] if ok else ["Tick the confirmation box."])
        for issue in issues:
            st.error(issue)
        if not issues:
            path, content = R.file_for(rec)
            with st.spinner("Opening a pull request for review..."):
                message = open_review_pull_request(suggestion_type="Library additions", title_summary=R.title_for(rec),
                                                   files={path: content},
                                                   description=R.pr_description(rec))
            (st.error if "❌" in message else st.success)(message)


def _item_numbers(group: str, iid: str, members: list[dict], lib) -> None:
    """Which item of the instrument each column is: gives each the instrument's standard name and code."""
    numbers = st.session_state.setdefault(K + "items", {})
    table = pd.DataFrame([{"Original header": r["original"], "Wording": r.get("item_text", ""),
                           "Item number": numbers.get(r["original"], _matched_number(r["original"], iid)
                                                      or PD.guess_item_number(r["original"])),
                           } for r in members])
    st.caption(f"**Which item of {lib.instruments[iid].get('name', iid)} is each column?** HuMeta guessed from the "
               "headers; correct any that are wrong, and clear the number for a column that isn't one of its items. "
               "Every study that uses this instrument then gives the same item the same name and code.")
    edited = st.data_editor(table, key=f"{K}items_{group}", hide_index=True, use_container_width=True,
                            disabled=["Original header", "Wording"],
                            column_config={"Item number": st.column_config.NumberColumn(min_value=1, max_value=500,
                                                                                       step=1)})
    for _, row in edited.iterrows():
        n = row["Item number"]
        numbers[row["Original header"]] = int(n) if pd.notna(n) else None
    names = [PD.standard_item(iid, int(n), lib)["name"] for n in edited["Item number"] if pd.notna(n)]
    if names:
        st.caption("Names: " + ", ".join(f"`{n}`" for n in names[:12]) + (" ..." if len(names) > 12 else ""))
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        st.warning("Two columns have the same item number: " + ", ".join(dupes) + ".")


def _same_items(rows: list[dict], study: dict, lib) -> None:
    """Items with the same wording as a variable already in the catalog: offer to use the same name and code."""
    from oem.app.pages.published_viewer import _catalog
    matches = PD.catalog_matches(rows, _catalog(), study)
    chosen = st.session_state.setdefault(K + "same", {})
    if matches:
        with st.expander(f"🔗 {len(matches)} item(s) match items in other studies", expanded=True):
            st.caption("These items have the same wording as variables other researchers have already described. Using "
                       "the same name and metadata code tells everyone they are the same item. Untick any that aren't.")
            for original, options in matches.items():
                first = options[0]
                label = (f"`{original}` → `{first['variable']}`, as in *{first['dataset']}*"
                         + (f" (construct: {first['construct']})" if first.get("construct") else ""))
                if st.checkbox(label, value=True, key=f"{K}same_{original}"):
                    chosen[original] = first
                else:
                    chosen.pop(original, None)
    for original in [o for o in chosen if o not in matches]:
        chosen.pop(original)
    study["same_as"] = dict(chosen)


def _matched_number(original: str, iid: str) -> int | None:
    hit = (st.session_state.get(K + "wording_matches") or {}).get(original)
    return hit[1] if hit and hit[0] == iid else None


def _contribute_instrument(rows, study, lib, publish_disabled, publish_hint) -> None:
    """Add the instrument the study used to the Library: the team's own sections with their wording (CC BY 4.0),
    and links to the published instruments it includes."""
    p = _profile()
    st.markdown("Share the instrument you used, so others can find it, reuse it, and cite it, and so studies that use "
                "it get the same metadata. **Sections your team wrote** are added with their wording, under "
                f"[{CI.LICENSE}]({CI.LICENSE_URL}). **Sections from published instruments** are recorded as links to "
                "those instruments, never copied, which is how studies that used the same published instrument are "
                "linked. Maintainers review every contribution.")
    if not st.toggle("Add my instrument to the HuMeta library catalogue", key=K + "contribute"):
        return
    c1, c2 = st.columns([3, 1])
    name = c1.text_input("Instrument name *", key=K + "ci_name", placeholder="The instrument's name")
    acronym = c2.text_input("Acronym", key=K + "ci_acronym")
    methods = [t["id"] for t in p.vocab("data_collection_method")]
    chosen = (st.session_state.get(K + "methods") or ["survey"])[0]
    if K + "ci_method" not in st.session_state and chosen in methods:
        st.session_state[K + "ci_method"] = chosen
    method = st.selectbox("What kind of instrument? (the same list as Module 1)", methods, key=K + "ci_method",
                          format_func=lambda t: p.label("data_collection_method", t))
    description = st.text_area("What it asks about, in a sentence or two *", key=K + "ci_desc", height=70,
                               placeholder="What the instrument asks about, and of whom.")
    rows = _instrument_file(rows)
    secs = CI.sections(rows, study)
    if not secs:
        st.caption("No groups to contribute: name the groups in Step 4 first.")
        return
    st.markdown("**Who wrote each section?** HuMeta marked sections linked to published instruments.")
    ownership = {}
    names = {i: lib.instruments[i].get("name", i) for i in lib.instruments}
    known = _known_dois(study)
    published_secs = [x for x in secs if CI.default_ownership(x) == "published"]
    for sec in secs:
        with st.container(border=True):
            st.markdown(f"**{sec['group']}** · {len(sec['columns'])} column(s)"
                        + (f"  \n*{sec['question']}*" if sec["question"] else ""))
            keys = list(CI.OWNERSHIP)
            owner = st.radio("Who wrote it?", keys, index=keys.index(CI.default_ownership(sec)), horizontal=True,
                             key=f"{K}ci_owner_{sec['group']}", format_func=CI.OWNERSHIP.get, label_visibility="collapsed")
            entry = {"owner": owner}
            if owner in ("published", "adapted"):
                c1, c2, c3 = st.columns([2, 2, 1])
                linked = sec.get("linked_instrument")
                options = [None] + sorted(names, key=lambda i: names[i].lower())
                entry["instrument_id"] = c1.selectbox(
                    "Which instrument (in the Library)?", options, index=options.index(linked) if linked in options else 0,
                    key=f"{K}ci_inst_{sec['group']}", format_func=lambda i: "Not in the Library" if i is None else names[i])
                if not entry["instrument_id"]:
                    entry["instrument_name"] = c2.text_input(
                        "Its name (or names)", key=f"{K}ci_iname_{sec['group']}", value=sec["linked_doi"].get("name")
                        or next((c["source"] for c in sec["columns"] if c["source"]), ""))
                linked = [d for d in [sec["linked_doi"].get("doi", "")] if d]
                # one published section and no DOI of its own: it likely draws on the DOIs given in Step 3
                default = linked or (list(known) if len(published_secs) == 1 and sec in published_secs else [])
                entry["dois"] = st.multiselect(
                    "DOI(s) of the published instrument(s): one or several. These are the DOIs from Step 3.",
                    list(dict.fromkeys(list(known) + linked)), default=default, key=f"{K}ci_dois_{sec['group']}",
                    format_func=lambda d: f"{d}  ({known[d]})" if known.get(d) else d)
                more = st.text_input("Other DOIs, separated by spaces", key=f"{K}ci_more_{sec['group']}",
                                     placeholder="10.xxxx/xxxxx 10.xxxx/xxxxx")
                entry["dois"] += [d for d in PD.find_dois(more.replace("https://doi.org/", " ")) if d not in entry["dois"]]
            ownership[sec["group"]] = entry
    rec = CI.contribution(rows, study, {"name": name, "acronym": acronym, "method": method,
                                        "description": description}, ownership, lib)
    own = len((rec["draft_items"] or {}).get("items") or [])
    st.caption(f"Would add {own} team-written item(s) under {CI.LICENSE}, and link {len(rec['published_instruments'])} "
               "section(s) from published instruments.")
    with st.expander("What would be sent"):
        st.json({k: rec[k] for k in ("name", "data_collection_method", "license", "published_instruments")}
                | {"items": [i.get("stem") for i in (rec["draft_items"] or {}).get("items", [])]})
    for issue in CI.contribution_problems(rec):
        st.warning(issue)
    public_submission_warning()
    with st.form(K + "ci_form"):
        given = render_credit_fields(K + "ci")
        ok = st.checkbox(f"My team wrote the sections marked as ours, and I license their wording {CI.LICENSE}. The "
                         "rest is linked, not copied. Nothing here identifies a participant.")
        sent = st.form_submit_button("Send the instrument to the HuMeta library catalogue for review", disabled=publish_disabled,
                                     help=publish_hint)
    if sent:
        rec["credit"] = given
        issues = (CI.contribution_problems(rec) + ([] if description.strip() else ["Describe the instrument."])
                  + credit.credit_problems(given) + ([] if ok else ["Tick the confirmation box."]))
        for issue in issues:
            st.error(issue)
        if not issues:
            path, content = R.file_for(rec)
            with st.spinner("Opening a pull request for review..."):
                message = open_review_pull_request(suggestion_type="Instrument contribution",
                                                   title_summary=R.title_for(rec), files={path: content},
                                                   description=R.pr_description(rec))
            (st.error if "❌" in message else st.success)(message)
            if "❌" not in message:
                st.info(f"Next: deposit the instrument file itself in the [HuMeta Instrument Library collection]"
                        f"({CI.INSTRUMENT_COLLECTION_URL}) of the STEMEd+ Commons Library, with the license {CI.LICENSE}. That "
                        "gives it a DOI to cite; maintainers add the link to its Library page.")


def _group_table(rows: list[dict]) -> dict[str, dict]:
    """One row per group: its columns, a name and the question asked. Returns proposed name -> {name, question}.

    Edits are kept by the group's proposed name, so they survive columns being moved between groups."""
    groups = PD.group_summary(rows)
    edits = st.session_state.setdefault(K + "group_edits", {})
    if not groups:
        return {}
    table = pd.DataFrame([{"Columns": g["columns"], "How many": g["count"],
                           "Examples": ", ".join(g["labels"][:3]) + (" ..." if g["count"] > 3 else ""),
                           "Calculated scores": ", ".join(g.get("scores", [])),
                           "Group name": (edits.get(g["group"]) or {}).get("name") or g["group"],
                           "Definition (one sentence)": (edits.get(g["group"]) or {}).get("definition", ""),
                           "Question asked": (edits.get(g["group"]) or {}).get("question", g["question"])}
                          for g in groups])
    shape = hashlib.sha1("|".join(f"{g['group']}:{g['columns']}" for g in groups).encode()).hexdigest()[:10]
    edited = st.data_editor(table, key=f"{K}groups_{shape}", hide_index=True, use_container_width=True,
                            num_rows="fixed", disabled=["Columns", "How many", "Examples", "Calculated scores"],
                            column_config={"Group name": st.column_config.TextColumn(width="medium"),
                                           "Definition (one sentence)": st.column_config.TextColumn(width="large"),
                                           "Question asked": st.column_config.TextColumn(width="large")})
    for g, n, d, q in zip(groups, edited["Group name"], edited["Definition (one sentence)"], edited["Question asked"]):
        edits[g["group"]] = {"name": str(n or "").strip(), "question": str(q or "").strip(),
                             "definition": str(d or "").strip()}
    if any(str(n).startswith("Checklist or codes") for n in edited["Group name"]):
        st.caption("✏️ Groups still called *Checklist or codes* need a name: say what they are, for example "
                   "*Outdoor motivations* or *Campus features drawn*.")
    return {g: e for g, e in edits.items() if g in {x["group"] for x in groups}}


def _move_control(rows: list[dict], edits: dict[str, dict], moves: dict[str, str]) -> None:
    """Move one or more columns to another group, or to a new one."""
    groups = [g["group"] for g in PD.group_summary(rows)]
    shown = lambda g: (edits.get(g) or {}).get("name") or g  # noqa: E731
    with st.expander("↔️ Move columns to another group", expanded=bool(moves)):
        st.caption("A column in the wrong group? Pick it (or several), choose where it belongs, and move it.")
        included = [r for r in PD.included(rows) if r.get("construct") and r["construct"] != "Standard variable"]
        picked = st.multiselect("Columns to move", [r["original"] for r in included],
                                key=f"{K}move_cols_{len(moves)}",
                                format_func=lambda o: next(f"{r['column']} · {r['original']} (now in {shown(r['construct'])})"
                                                           for r in included if r["original"] == o))
        c1, c2 = st.columns(2)
        target = c1.selectbox("Move to", groups + ["__new__"], key=K + "move_to",
                              format_func=lambda g: "➕ A new group…" if g == "__new__" else shown(g))
        new_name = c2.text_input("New group's name", key=K + "move_new") if target == "__new__" else ""
        b1, b2 = st.columns(2)
        if b1.button("Move", type="primary", disabled=not picked or (target == "__new__" and not new_name.strip()),
                     key=K + "move_go"):
            for original in picked:
                moves[original] = new_name.strip() if target == "__new__" else target
            st.rerun()
        if moves:
            st.markdown("Moved: " + "; ".join(f"{o} → *{shown(t)}*" for o, t in moves.items()))
            if b2.button("Undo all moves", key=K + "move_undo"):
                moves.clear()
                st.rerun()

def _repeated_names(rows: list[dict]) -> None:
    """Columns whose header appears more than once in the file (several "Other"s): the HuMeta name each gets."""
    bases: dict[str, list[dict]] = {}
    for r in rows:
        bases.setdefault(re.sub(r" \(\d+\)$", "", r["original"]), []).append(r)
    repeated = [r for group in bases.values() if len(group) > 1 for r in group]
    if repeated:
        st.info("**Repeated column names.** Your file has more than one column called "
                + ", ".join(f"\"{b}\"" for b, g in bases.items() if len(g) > 1)
                + ". HuMeta names each by the group it belongs to:\n\n"
                + "\n".join(f"* Column {r['column']} ({re.sub(r' [(][0-9]+[)]$', '', r['original'])}) → `{r['name']}`"
                             + (f", in *{r['construct']}*" if r.get("construct") and r["construct"] != "Standard variable"
                                else "") for r in repeated[:12])
                + "\n\nNaming a group below (4a) also renames its Other column, e.g. *Outdoor motivations* → "
                "`other_outdoor_motivations`. Your file isn't changed.")


def _load_template_answers(extra: dict, lib) -> None:
    """Put the template's answers where Steps 3 and 4 look for them (they stay editable there)."""
    ss = st.session_state
    edits = ss.setdefault(K + "group_edits", {})
    for g, definition in extra["construct_definitions"].items():
        edits.setdefault(g, {"name": g, "question": ""})["definition"] = definition
    for g, iid in extra["shared_instruments"].items():
        ss[K + "instrument_" + g] = iid
    ss[K + "template_dois"] = extra["instrument_dois"]  # by measure; each item also carries its own
    ss.setdefault(K + "items", {}).update(extra["item_numbers"])
    ss[K + "custom_scales"] = extra["custom_scales"]
    ss[K + "references"] = extra["measure_references"]
    ss[K + "methods"] = extra["data_collection_methods"]
    ss[K + "measure_methods"] = extra["measure_methods"]
    ss[K + "measure_scores"] = extra["measure_scores"]


def _template_upload(suggested: list[dict], observed: dict) -> dict | None:
    """The other route: download the measures template (pre-filled), fill it in, upload it."""
    own = st.session_state.get(K + "own_doc_file")
    own_doc = None
    if own:
        own_text = PD.document_text(own.name, own.getvalue()) if not own.name.lower().endswith((".xlsx", ".csv")) else ""
        own_doc = MT.read_document(own.name, own.getvalue(), own_text)
        found = MT.match_document(suggested, own_doc)
        if own_doc["items"] or own_doc["measures"]:
            st.success(f"Read your document: {len(own_doc['constructs'])} construct(s), {len(own_doc['measures'])} "
                       f"measure(s), {len(own_doc['items'])} item(s) or code(s); matched {len(found)} to your columns.")
        else:
            st.warning("HuMeta couldn't find constructs, measures, or items in that document. A table with a header "
                       "row (Construct, Measure, Reference, Item, Response options) works best.")
    cards, leftovers = st.session_state.get(K + "cards") or ([], [])
    if cards and not own_doc and any(not re.fullmatch(r"g\d+", c["id"]) for c in cards):
        # groups from a data dictionary or survey file: the template starts with their constructs, measures, and items
        answers = {c["id"]: {"keep": [x["header"] for x in c["columns"]], "kind": c["kind"], "options": c["options"],
                             "source": "own", "construct": c["title"], "measure": c["title"]} for c in cards}
        blank = G.template_workbook(G.to_template(cards, answers, leftovers, {}, "survey"), suggested, observed)
        st.caption(f"The template starts with the {len(cards)} group(s) HuMeta found in your data dictionary or "
                   "survey file: check each measure's name, definition, reference, and score.")
    else:
        blank = MT.make_template(suggested, doc=own_doc, observed=observed)
    st.download_button("⬇️ Download the measures template (.xlsx)", blank,
                       file_name="HuMeta-measures-template.xlsx", key=K + "template_dl", type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    filled = st.file_uploader("Upload your filled-in measures template (.xlsx)", type=["xlsx"], key=K + "template")
    if not filled:
        return None
    template, problems = MT.read_template(filled.getvalue())
    if not problems:
        matched = MT.match_columns(suggested, template, library())
        missing = [r["original"] for r in suggested if r["original"] not in matched]
        if missing:
            st.warning(f"The template describes {len(matched)} of your {len(suggested)} columns. Not in the template: "
                       + ", ".join(f"`{h}`" for h in missing[:12]) + (" …" if len(missing) > 12 else "")
                       + ". Add rows for them on its Items sheet (or check that the headers match), then upload it "
                       "again; until then HuMeta proposes their groups itself.")
        else:
            st.success(f"The template describes all {len(matched)} columns of your data.")
    if problems:
        st.error("Please fix these in the template and upload it again:\n\n" + "\n".join(f"* {x}" for x in problems[:25])
                 + (f"\n* ... and {len(problems) - 25} more" if len(problems) > 25 else ""))
        return None
    return template


def _guided(cards_left: tuple, suggested: list[dict], observed: dict) -> dict | None:
    """One card per group of questions, then the other columns, then a summary. Returns the template when complete."""
    cards, leftovers = cards_left
    _restore_answers([r["original"] for r in suggested])
    p = _profile()
    methods = [t["id"] for t in p.vocab("data_collection_method")]
    method = st.selectbox("What kind of instrument is it? (the same list as Module 1)", methods, key=K + "g_method",
                          format_func=lambda t: p.label("data_collection_method", t))
    answers = st.session_state.setdefault(K + "answers", {})
    candidates = G.score_candidates(leftovers)
    lib = library()
    done = 0
    st.markdown(f"**HuMeta found {len(cards)} group(s) of questions in your data.** Answer each below.")
    for n, card in enumerate(cards, 1):
        a = answers.setdefault(card["id"], {"keep": [c["header"] for c in card["columns"]], "kind": card["kind"],
                                            "options": card["options"], "source": "own"})
        problems = G.card_problems(card, a)
        first_open = bool(problems) and done == n - 1  # the first group still to answer
        icon = "✅" if not problems else "✏️"
        with st.expander(f"{icon} {n}. {card['title']}", expanded=first_open):
            _library_hint(card, a, lib)
            _card(card, a, candidates)
            _value_check(card, a, observed)
            left = G.card_problems(card, a)  # with this run's answers, so the count isn't one change behind
            for issue in left:
                st.caption(f"• {issue}")
            if len(cards) > 1 and a.get("keep"):
                _copy_to_others(card, cards, answers)
        done += not left
    st.markdown(f"**{done} of {len(cards)} group(s) answered.**")
    st.subheader("The other columns")
    st.caption("Columns that aren't answers to these questions: the participant ID, demographics, survey metadata, "
               "scores. Check what each is; columns marked *Leave out* aren't shared.")
    moved = [c for card in cards for c in card["columns"] if c["header"] not in (answers.get(card["id"], {}).get("keep") or [])]
    rest = leftovers + [{"header": c["header"], "letter": c["letter"], "kind": "Other", "why": "moved out of its group"}
                        for c in moved]
    chosen_scores = {a.get("score_column") for a in answers.values() if a.get("score_column")}
    table = pd.DataFrame([{"Column": x["letter"], "Header": x["header"],
                           "What is it?": "Score" if x["header"] in chosen_scores else x["kind"], "Why": x["why"]}
                          for x in rest])
    edited = st.data_editor(table, key=K + "g_rest", hide_index=True, use_container_width=True, num_rows="fixed",
                            disabled=["Column", "Header", "Why"],
                            column_config={"What is it?": st.column_config.SelectboxColumn(options=G.LEFTOVER_KINDS)})
    rest_answers = dict(zip(edited["Header"], edited["What is it?"])) if len(table) else {}
    st.download_button("💾 Save my answers so far (.json)",
                       G.answers_json(answers, rest_answers, method, st.session_state.get(K + "aliases", {}),
                                      st.session_state.get(K + "file_tp", ""), [r["original"] for r in suggested]),
                       file_name="HuMeta-answers.json", mime="application/json", key=K + "g_json",
                       help="Upload it under *Continue from saved answers* to pick up where you left off, or to "
                            "describe another file with the same columns (another wave, site, or time point).")
    if done < len(cards):
        return None
    template = G.to_template(cards, answers, leftovers, rest_answers, method, st.session_state.get(K + "file_tp", ""))
    st.subheader("Summary")
    with st.container(border=True):
        st.markdown(G.summary_markdown(template))
    st.download_button("⬇️ Save these answers as a measures template (.xlsx)",
                       G.template_workbook(template, suggested, observed), file_name="HuMeta-measures-template.xlsx",
                       key=K + "g_save", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       help="Keep a copy, share it, edit it offline, or upload it later to pick up where you left off.")
    return template


def _card(card: dict, a: dict, candidates: list[str]) -> None:
    """The questions for one group."""
    key = f"{K}g_{card['id']}_"
    if card.get("stem"):
        st.markdown(f"*{card['stem']}*")
    st.markdown("\n".join(f"- `{c['letter']}` **{c['header']}**" + (f": {c['text']}" if c["text"] and c["text"] != card["stem"]
                                                                     else "") for c in card["columns"][:15])
                + (f"\n- … and {len(card['columns']) - 15} more" if len(card["columns"]) > 15 else ""))
    headers = [c["header"] for c in card["columns"]]
    a["keep"] = st.multiselect("Do these belong together? Remove any that don't (they move to *The other columns*).",
                               headers, default=[h for h in a.get("keep", headers) if h in headers], key=key + "keep")
    if not a["keep"]:
        return
    c1, c2 = st.columns(2)
    a["construct"] = c1.text_input("What do these measure? (the construct)", value=a.get("construct", ""),
                                   key=key + "construct", placeholder="e.g. Love for ice cream",
                                   help=W.explain("construct"))
    a["measure"] = c2.text_input("Name of the measure (optional)", value=a.get("measure", ""), key=key + "measure",
                                 placeholder="e.g. Love for Ice Cream Scale")
    a["definition"] = st.text_input("What does the construct mean? (one sentence)", value=a.get("definition", ""),
                                    key=key + "definition")
    sources = list(G.SOURCES)
    a["source"] = st.radio("Where did these questions come from?", sources, index=sources.index(a.get("source", "own")),
                           format_func=G.SOURCES.get, horizontal=True, key=key + "source")
    if a["source"] != "own":
        a["reference"] = st.text_input("Its DOI or citation", value=a.get("reference", ""), key=key + "reference",
                                       placeholder="10.xxxx/xxxxx, or a citation")
    kinds = G.GROUP_KINDS
    a["kind"] = st.radio("What are they?", kinds, index=kinds.index(a.get("kind", "Item")) if a.get("kind") in kinds else 0,
                         horizontal=True, key=key + "kind",
                         help="Item: questions people answered. Code: categories applied when coding interviews, "
                              "observations, drawings, or other work. Rubric criterion: scored at levels. Open response: "
                              "free text.")
    if a["kind"] in MT.OPTION_KINDS:
        a["options"] = st.text_input("Answer choices (code = label; code = label)", value=a.get("options", ""),
                                     key=key + "options", placeholder="1 = Strongly disagree; 2 = Disagree; ...",
                                     help="The number in your data, then what it meant to participants. "
                                          + W.explain("scale"))
    scores = MT.SCORE_METHODS
    a["score"] = st.selectbox("Is there an overall score? How is it determined?", [""] + scores,
                              index=([""] + scores).index(a.get("score", "")) if a.get("score", "") in scores else 0,
                              key=key + "score", format_func=lambda x: "Choose..." if not x else x,
                              help=W.explain("score"))
    if a["score"] and not a["score"].startswith("No overall"):
        c1, c2 = st.columns([3, 2])
        a["score_details"] = c1.text_input("How exactly? (reverse-scored items, factor model, how codes form themes)",
                                           value=a.get("score_details", ""), key=key + "details")
        options = [""] + candidates
        a["score_column"] = c2.selectbox("Which column holds the score?", options,
                                         index=options.index(a.get("score_column", "")) if a.get("score_column", "") in options else 0,
                                         key=key + "score_column", format_func=lambda x: "None in my data" if not x else x)
    else:
        a["score_details"], a["score_column"] = "", ""


def _match_report(suggested: list[dict], questions: list[dict], aliases: dict[str, str]) -> None:
    """What matched between the instrument and the data, with a way to link renamed columns by hand."""
    report = G.match_report(suggested, questions, aliases)
    if not report["expected"]:
        return
    if not report["missing"]:
        st.success(f"✅ All {report['expected']} question column(s) in your instrument were found in your data.")
    else:
        names = ", ".join(f"`{c}`" for c, _ in report["missing"][:8]) + (" …" if len(report["missing"]) > 8 else "")
        st.info(f"Matched {report['matched']} of {report['expected']} question column(s) from your instrument. "
                f"Not found in your data: {names}. If you renamed them, link them below.")
    if report["missing"] or aliases:
        with st.expander("Link columns that were renamed", expanded=False):
            headers = [""] + [r["original"] for r in suggested]
            missing = report["missing"] + [(c, "") for c in aliases if c not in {m for m, _ in report["missing"]}]
            before = dict(aliases)
            for col, text in missing[:40]:
                current = aliases.get(col, "")
                pick = st.selectbox(f"`{col}`" + (f": {text[:80]}" if text else ""), headers,
                                    index=headers.index(current) if current in headers else 0, key=f"{K}alias_{col}",
                                    format_func=lambda h: "Not in my data" if not h else h)
                if not pick:
                    aliases.pop(col, None)
                elif pick != current and pick in aliases.values():
                    st.caption(f"`{pick}` is already linked to another question.")
                else:
                    aliases[col] = pick
            if aliases != before:
                st.rerun()  # regroup with the linked columns


def _timepoints(suggested: list[dict]) -> None:
    """Repeated measures: time points HuMeta saw in the column names, and a time point for the whole file."""
    found = G.timepoints_found(suggested)
    if found:
        st.caption("Time points in your column names: " + "; ".join(
            f"**{tp}** ({len(cols)} column(s))" for tp, cols in found.items())
            + ". The same question at each time point is one group, and its HuMeta names end in the time point.")
    with st.expander("Optional, for repeated measures: is this whole file one time point or wave?", expanded=False):
        st.caption("For one file per time point: pick its time point here, and reuse your saved answers (.json) for "
                   "the next file.")
        options = [""] + list(naming.TIMEPOINT_SUFFIXES)
        st.selectbox("This file's time point", options, key=K + "file_tp", help=W.explain("timepoint"),
                     format_func=lambda t: "Not repeated (or time points are in the column names)" if not t else t)


def _restore_answers(headers: list[str]) -> None:
    """Upload saved answers (.json) to continue, also onto another file with the same columns."""
    saved = st.file_uploader("Continue from saved answers (.json)", type=["json"], key=K + "g_restore",
                             help="The file from *Save my answers so far*.")
    if not saved:
        return
    marker = hashlib.sha1(saved.getvalue()).hexdigest()
    if st.session_state.get(K + "restored") == marker:
        return
    try:
        back, notes = G.load_answers_json(saved.getvalue(), headers)
    except ValueError as error:
        st.error(str(error))
        return
    ss = st.session_state
    for key in [k for k in ss if isinstance(k, str) and k.startswith(K + "g_") and k not in (K + "g_restore",)]:
        del ss[key]  # the widgets show the saved answers
    ss[K + "answers"] = back.get("answers") or {}
    ss[K + "aliases"] = back.get("aliases") or {}
    if back.get("file_timepoint") in naming.TIMEPOINT_SUFFIXES and K + "file_tp" not in ss:
        ss[K + "file_tp"] = back["file_timepoint"]
    if back.get("method"):
        ss[K + "g_method"] = back["method"]
    ss[K + "restored"] = marker
    st.success("Loaded your saved answers." + (" " + " ".join(notes) if notes else ""))
    st.rerun()


def _library_hint(card: dict, a: dict, lib) -> None:
    """Offer details from the Library when the wording or title matches."""
    if a.get("hint_used"):
        return
    hint = G.library_suggestion(card, lib)
    if not hint:
        return
    what = (f"the Library's **{hint['measure']}**" + (f" ({hint['matched_items']} matching item(s))"
                                                       if hint.get("matched_items") else "")
            if hint["measure"] else f"the Library construct **{hint['construct']}**")
    st.info(f"📚 These look like {what}.")
    if st.button("Use these details", key=f"{K}g_{card['id']}_hint"):
        for k in ("construct", "definition", "measure"):
            if hint.get(k):
                a[k] = hint[k]
        if hint.get("reference"):
            a["source"], a["reference"] = "published", hint["reference"]
        a["hint_used"] = True
        for k in [k for k in st.session_state if isinstance(k, str) and k.startswith(f"{K}g_{card['id']}_")]:
            del st.session_state[k]
        st.rerun()


def _value_check(card: dict, a: dict, observed: dict) -> None:
    """Warn when the data's values don't fit the answer choices; offer codes for answer text."""
    warnings, recode = G.value_check(card, a, observed)
    for w in warnings:
        st.warning(w)
    a["recode"] = recode
    if recode:
        a["use_recode"] = st.checkbox("Use the codes in my copy of the data with HuMeta names", value=a.get("use_recode", True),
                                      key=f"{K}g_{card['id']}_recode")


def _copy_to_others(card: dict, cards: list[dict], answers: dict) -> None:
    """Give other groups the same answers (same source, answer choices, score)."""
    with st.popover("Copy these answers to other groups"):
        others = {c["id"]: c["title"] for c in cards if c["id"] != card["id"]}
        targets = st.multiselect("To", list(others), format_func=others.get, key=f"{K}g_{card['id']}_copy_to")
        fields = st.multiselect("What to copy", list(G.COPYABLE), default=["source", "options", "score"],
                                format_func=G.COPYABLE.get, key=f"{K}g_{card['id']}_copy_what")
        if st.button("Copy", key=f"{K}g_{card['id']}_copy_go", disabled=not (targets and fields)):
            G.copy_answers(answers, card["id"], targets, fields)
            for t in targets:
                for k in [k for k in st.session_state if isinstance(k, str) and k.startswith(f"{K}g_{t}_")]:
                    del st.session_state[k]
            st.rerun()


def _dictionary_check(filename: str, data: bytes, sheet: str, dictionary: dict | None) -> None:
    """Check a data dictionary kept in the file, or offer to start one."""
    if dictionary:
        try:
            findings = DD.check(filename, data, sheet, dictionary)
        except Exception as error:  # noqa: BLE001 - the check is advice; never block the upload
            st.caption(f"HuMeta couldn't check your data dictionary ({type(error).__name__}).")
            return
        fixes = [f for f in findings if f["level"] == "fix"]
        title = (f"📋 Your data dictionary (sheet {dictionary['sheet']}): "
                 + (f"{len(fixes)} thing(s) to fix" if fixes else "looks good") +
                 (f", {len(findings) - len(fixes)} to check" if len(findings) > len(fixes) else ""))
        with st.expander(title, expanded=bool(fixes)):
            if not findings:
                st.success("Every column has an entry, labels match the headers, values are described, and scores "
                           "match their formulas.")
            for f in findings:
                where = f" · {f['column']}" if f["column"] else ""
                st.markdown(("🔧 **Fix**" if f["level"] == "fix" else "🔎 **Check**") + where + "  \n" + f["message"])
            if findings:
                st.caption("Fix these in your file and upload it again, or carry on: HuMeta uses the dictionary as it "
                           "is, and you can correct answers in Step 2.")
            st.markdown(DD.GUIDE)
        return
    with st.expander("📋 No data dictionary found: start one (recommended)", expanded=False):
        st.markdown("A **data dictionary** tells others what every column holds. HuMeta reads one from a sheet of "
                    "your file, checks it against the data, and uses it to answer most of Step 2 for you.")
        st.markdown(DD.GUIDE)
        try:
            starter = DD.starter(filename, data, sheet)
        except Exception:  # noqa: BLE001
            starter = None
        if starter:
            base = re.sub(r"\.[^.]+$", "", filename)
            st.download_button("⬇️ Start a data dictionary (your file with a Data Dictionary sheet added)", starter,
                               file_name=f"{base}-with-dictionary.xlsx", key=K + "dd_starter",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            st.caption("The new sheet has a column under each data column. Labels come from your headers; Type and "
                       "Values are HuMeta's guesses from the data. Fill in the yellow cells (✏️), then upload the file "
                       "again.")


def _email() -> str:
    try:
        return str(st.secrets.get("CONTACT_EMAIL", "") or st.secrets.get("UNPAYWALL_EMAIL", "")).strip()
    except Exception:  # noqa: BLE001 - no secrets file
        return ""


def _paper_step() -> str:
    """1a: the paper's DOI (HuMeta reads its record and, if open access, its text) or the PDF. Returns its text."""
    ss = st.session_state
    st.markdown("Published? Give the paper's **DOI**: HuMeta reads its title, authors and ORCID iDs, and the works its "
                "methods cite, and fills them in for you (Step 3). If the paper is open access, HuMeta also reads its "
                "text for item wording and study details, so there's nothing to upload.")
    c1, c2 = st.columns([3, 1])
    typed = c1.text_input("The paper's DOI", key=K + "paper_doi_in", placeholder="10.xxxx/xxxxx",
                          on_change=_on_paper_doi)
    c2.markdown("<div style='height: 1.8rem'></div>", unsafe_allow_html=True)
    if c2.button("Read the paper", key=K + "paper_go", disabled=not (typed or "").strip(), use_container_width=True):
        with st.spinner("Reading the paper's record..."):
            ss[K + "lookup_error"] = _lookup(typed)
        st.rerun()
    if ss.get(K + "lookup_error"):
        st.error(ss[K + "lookup_error"])
    meta = ss.get(K + "paper_meta")
    text = ss.get(K + "paper_doi_text", "") if meta else ""
    if meta:
        orcids = sum(1 for a in meta["authors"] if a["orcid"])
        st.success(f"📄 **{meta['title']}**  \n{DL.citation(meta)}" + (f", *{meta['journal']}*" if meta["journal"] else "")
                   + f". {len(meta['authors'])} author(s)" + (f", {orcids} with ORCID iDs" if orcids else "")
                   + f"; {len([r for r in meta['references'] if r['doi']])} references with DOIs.")
        if text:
            st.caption(f"Read the open-access text ({ss.get(K + 'paper_text_from', '')}).")
        else:
            st.info(f"HuMeta couldn't read the paper's text ({ss.get(K + 'paper_text_from', 'not open access')}). "
                    "Upload the PDF below if you have it, so HuMeta can find item wording and study details.")
    if not text:
        upload = st.file_uploader("The paper or report (PDF)" + ("" if meta else ": no DOI, or not published yet? "
                                                                 "Upload it instead (optional)"),
                                  type=["pdf"], key=K + "paper")
        if upload:
            text = PD.paper_text(upload.getvalue())
            if not text.strip():
                st.warning("HuMeta couldn't read text from that PDF (it may be scanned).")
            found = PD.paper_facts(text).get("doi")
            if found and not meta and ss.get(K + "looked_up") != found:  # the PDF names its DOI: read the record too
                with st.spinner("Reading the paper's record..."):
                    ss[K + "lookup_error"] = _lookup(found, text, force=False)
                st.rerun()
            if not found and not meta:  # unpublished: the PDF's own title and authors, if it has them
                info = _pdf_metadata(upload.getvalue())
                _set_prefill({k: v for k, v in {"title": f"Data for: {info['title']}" if info.get("title") else "",
                                                "authors": info.get("author", "")}.items() if v}, False)
    return text


def _prefill_from_paper(meta: dict, text: str, force: bool = True) -> None:
    """What the paper's record says, for Step 3's boxes (editable there). Kept apart from the boxes themselves, because
    Streamlit forgets a box's value while its step isn't shown; Step 3 puts these in when it appears. ``force`` replaces
    what's there (the researcher asked to read the paper); otherwise only empty boxes are filled."""
    refs = DL.source_references(meta, text)
    fill = {"title": f"Data for: {meta['title']} (doi:{meta['doi']})",
            "authors": "\n".join(a["name"] + (f"; {a['orcid']}" if a["orcid"] else "") for a in meta["authors"]),
            "pdoi": meta["doi"],
            "sources": "\n".join(f"{r['doi']}   ({DL.ref_label(r)[:110]})" for r in refs),
            "desc": (f"Data from the study reported in “{meta['title']}” ({DL.citation(meta)}"
                     + (f", {meta['journal']}" if meta["journal"] else "") + ")."),
            "kw": ", ".join(meta["subjects"][:6]) if meta["subjects"] else "",
            "year": int(meta["year"]) if meta.get("year") else None}
    _set_prefill({k: v for k, v in fill.items() if v}, force)


def _set_prefill(fill: dict, force: bool) -> None:
    ss = st.session_state
    ss[K + "prefill"] = {**(ss.get(K + "prefill") or {}), **fill}
    ss[K + "prefill_force"] = ss.get(K + "prefill_force", False) or force


def _apply_prefill() -> None:
    """Fill Step 3's boxes from the paper: every box after Read the paper, otherwise only the empty ones."""
    ss = st.session_state
    fill, force = ss.get(K + "prefill") or {}, ss.pop(K + "prefill_force", False)
    for key, value in fill.items():
        if force or ss.get(K + key) in (None, ""):
            ss[K + key] = value


def _lookup(doi: str, text: str = "", force: bool = True) -> str:
    """Read a DOI's record (and, with no text yet, its open-access copy) and fill in Step 3. '' or an error."""
    ss = st.session_state
    ss[K + "looked_up"] = DL.clean_doi(doi)  # once per DOI, even if it fails
    try:
        meta = DL.crossref(doi, _email())
    except ValueError as error:
        return str(error)
    pdf, where = (b"", "") if text else DL.open_access_pdf(meta, _email())
    found = PD.paper_text(pdf) if pdf else ""
    ss[K + "paper_meta"], ss[K + "paper_doi_text"] = meta, found
    ss[K + "paper_text_from"] = where if (found or not pdf) else "the PDF had no text"
    ss[K + "looked_up"] = meta["doi"]
    _prefill_from_paper(meta, text or found, force)
    return ""


def _on_paper_doi() -> None:  # 1a: pressing Enter in the DOI box reads the paper, like the button
    ss = st.session_state
    typed = DL.clean_doi(ss.get(K + "paper_doi_in", ""))
    if typed and typed != ss.get(K + "looked_up"):
        ss[K + "lookup_error"] = _lookup(typed)


def _on_study_doi() -> None:  # Step 3: a paper DOI typed there fills in the boxes that are still empty
    ss = st.session_state
    typed = DL.clean_doi(ss.get(K + "pdoi", ""))
    if typed and typed != ss.get(K + "looked_up"):
        ss[K + "lookup_error"] = _lookup(typed, force=False)


def _pdf_metadata(data: bytes) -> dict:
    """A PDF's own title and authors, when it has them (not 'Microsoft Word - draft3.docx')."""
    try:
        from pypdf import PdfReader
        info = PdfReader(io.BytesIO(data)).metadata or {}
    except Exception:  # noqa: BLE001
        return {}
    title, author = str(info.get("/Title") or "").strip(), str(info.get("/Author") or "").strip()
    if re.search(r"(microsoft|\.docx?|\.pdf|untitled)", title, re.I) or len(title) < 12:
        title = ""
    return {"title": title, "author": author}


def _measure_sources(route: str, filename: str, data: bytes, sheet: str, grids: dict, dictionary: dict | None,
                     df: pd.DataFrame) -> dict:
    """What HuMeta reads to describe the measures: a data dictionary, the instrument, pasted questions, and (for the
    template) the team's own constructs-measures-items document. Returns {questions, text, pasted}."""
    questions, texts, structured = [], [], set()
    guided = route == GUIDED
    box = st.container(border=True) if guided else st.expander(
        "Optional: help HuMeta pre-fill the template (a data dictionary, your instrument)", expanded=False)
    with box:
        st.markdown("**What HuMeta can read.** Give it any of these: the more it has, the less you type." if guided
                    else "HuMeta fills in what it can from these before you download the template.")
        st.markdown("**📋 Your data dictionary**: what every column holds (its label, group, type, and values).")
        separate = None
        if dictionary:
            st.caption(f"Using the data dictionary on the sheet *{dictionary['sheet']}* of your data file.")
        else:
            separate = st.file_uploader("Your data dictionary, if it's a separate file (Excel or CSV)",
                                        type=["xlsx", "xlsm", "csv"], key=K + "dd_file")
        dd = dictionary
        if separate:
            raw = separate.getvalue()
            if separate.name.lower().endswith(".csv") and G.is_redcap(raw):
                questions += G.read_redcap(raw)
                st.caption("Read a REDCap data dictionary.")
            else:
                found = DD.find_dictionary(DD.read_grids(separate.name, raw), "")
                if found:
                    dd = found
                else:
                    st.warning("HuMeta couldn't find a data dictionary in that file. It needs a row (or column) "
                               "called **Label** with your column headers, and others such as **Variable**, "
                               "**Type**, and **Values**: see *What a good data dictionary says* below.")
        _dictionary_check(filename, data, sheet, dd)
        if dd:
            try:
                questions += DD.to_questions(dd, grids[sheet][0], DD.formulas(filename, data, sheet)["by_column"],
                                             set(df.columns))
            except Exception:  # noqa: BLE001 - fall back to HuMeta's own groups
                pass
        st.markdown("**📝 Your instrument**: the survey, interview protocol, or coding scheme.")
        instruments = _uploader(
            "Your instrument: a Qualtrics survey file (.qsf) or REDCap data dictionary (.csv) is most accurate; a PDF, "
            "Word, or text file works too. Several files are fine.", type=["qsf", "csv"] + PD.DOCUMENT_TYPES,
            accept_multiple_files=True, key=K + "instrument")
        st.caption("Qualtrics: **Tools → Import/Export → Export Survey**. REDCap: **Project Setup → Data Dictionary → "
                   "Download the current Data Dictionary**. A Qualtrics data export's question row is used too.")
        problem = ""
        for f in instruments or []:
            try:
                if f.name.lower().endswith(".qsf"):
                    questions += G.read_qsf(f.getvalue())
                    structured.add(f.name)
                elif f.name.lower().endswith(".csv"):
                    questions += G.read_redcap(f.getvalue())
                    structured.add(f.name)
            except ValueError as error:
                problem = str(error)
        if problem:
            st.error(problem)
        instrument_text = "\n".join(PD.document_text(f.name, f.getvalue()) for f in instruments or []
                                    if f.name not in structured and not f.name.lower().endswith(".csv"))
        if instruments and not (instrument_text.strip() or questions):
            st.warning("HuMeta couldn't read text from that file (it may be scanned). Paste the questions instead.")
        pasted = st.text_area("Or paste the questions and their answer options", key=K + "pasted", height=70,
                              placeholder="1. Question wording (Strongly agree / Agree / Disagree / Strongly disagree)")
        texts += [instrument_text, pasted]
        meta = st.session_state.get(K + "paper_meta")
        st.markdown("**📄 The paper**: " + (f"read from its DOI ({meta['doi']}) in Step 1a." if meta else
                                           "add its DOI or PDF in Step 1a, if there is one."))
        if not guided:
            st.session_state[K + "own_doc_file"] = st.file_uploader(
                "Your own constructs, measures, and items document (Word, Excel, CSV, PDF, or text)",
                type=["docx", "xlsx", "csv", "pdf", "txt", "md"], key=K + "own_doc")
        st.session_state[K + "dd_used"] = dd
    return {"questions": questions, "text": "\n".join(t for t in texts if t).strip(), "pasted": pasted or ""}


def _known_dois(study: dict) -> dict[str, str]:
    """DOIs the researcher already gave (works the data draw on; measure references) -> a short note."""
    out = {d: (study.get("source_notes") or {}).get(d, "") for d in study.get("source_dois") or []}
    for name, d in (study.get("instrument_dois") or {}).items():
        if d.get("doi"):
            out.setdefault(d["doi"], d.get("name") or name)
    return out


def _instrument_file(rows: list[dict]) -> list[dict]:
    """The survey, protocol, or coding scheme: the one given in Step 2, or one uploaded here. It fills in wording for
    items that have none; the file itself is never sent."""
    given = st.session_state.get(K + "instrument") or []
    if given:
        st.markdown("**Your instrument file:** " + ", ".join(f"`{f.name}`" for f in given) + " (from Step 2). "
                    "HuMeta used it for the item wording below. **The file itself isn't sent**: what is sent is listed "
                    "under *What would be sent*. Deposit the file in the HuMeta Instrument Library collection after "
                    "you send this (the link appears then).")
        return rows
    upload = st.file_uploader("Your survey, interview protocol, or coding scheme (optional: PDF, Word, or text). "
                              "HuMeta reads it to fill in wording for items that have none. The file isn't sent.",
                              type=PD.DOCUMENT_TYPES, key=K + "ci_file")
    if not upload:
        return rows
    items = PD.candidate_items(PD.document_text(upload.name, upload.getvalue()))
    out, filled = [], 0
    for r in rows:
        if r.get("include") and not r.get("item_text") and items:
            text = PD.match_item(r["original"], items)
            if text:
                r, filled = {**r, "item_text": text}, filled + 1
        out.append(r)
    st.caption(f"Filled in wording for {filled} item(s) from {upload.name}." if filled else
               f"HuMeta didn't find wording in {upload.name} that matches your columns.")
    return out
