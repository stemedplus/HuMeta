# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Module 7: Describe Existing Data.

For data already collected, published or not, that has little or no metadata: upload the data file and, if there is
one, the paper or report, review HuMeta's proposals for every column, and download the metadata package. New constructs, instruments
and scales can then be suggested to the HuMeta Library. The engine is oem.published; nothing leaves the session
except a Library suggestion, which carries metadata only.
"""

from __future__ import annotations

import hashlib
import io
import json
import re

import pandas as pd
import streamlit as st

from oem import credit, notify
from oem import profile as profile_model
from oem import published as PD
from oem import recommend as R
from oem.app.common import (notify_token, open_review_pull_request, public_submission_warning, render_credit_fields,
                            render_notify_field)
from oem.app.profile_form import library

K = "m7_"
EXAMPLE = pd.DataFrame([
    ["B", "CN_1.Oneness", "cn_oneness", "I often feel a sense of oneness with the natural world around me.",
     "Environmental connectedness", "ordinal", "1 = Strongly agree; 2 = Agree; 3 = Disagree; 4 = Strongly disagree",
     "none"],
    ["T", "Age", "age_years", "Age in years", "Standard variable", "numeric", "", "quasi_identifier"],
    ["AM", "River", "river", "River drawn", "Natural environment in drawings", "binary", "0 = Absent; 1 = Present",
     "none"],
], columns=["column", "original_header", "humeta_variable", "label", "construct", "type", "values", "sensitivity"])


def _profile():
    return profile_model.load()


def render(*, signed_in: bool, publish_disabled: bool, publish_hint: str | None) -> None:
    st.title("7. Describe Existing Data")
    st.markdown(
        "Already have data? Use this module for any study whose data are already collected: **published or not**, "
        "including finished studies still being written up and theses. Upload the **data file** and, if there is one, "
        "the **paper or report**. HuMeta proposes a name, label, construct, response scale and item wording for every column; you "
        "check each one; and you download metadata to deposit with the data. Anything new (constructs, instruments, "
        "scales) can then go to the HuMeta Library for review.")
    st.info("🔒 Your files stay in this session. HuMeta doesn't store them or send them anywhere. A Library "
            "suggestion (the last step, optional) carries metadata only: names, labels, item wording, and counts.")
    _what_you_need()
    st.divider()

    st.header("Step 1 · Your data file")
    upload = st.file_uploader("Data file (CSV or Excel)", type=["csv", "tsv", "xlsx", "xlsm"], key=K + "data")
    if not upload:
        st.caption("Upload the data file to continue.")
        return
    data = upload.getvalue()
    try:
        sheets = PD.read_table(upload.name, data)
    except ValueError as error:
        st.error(str(error))
        return
    sheet = st.selectbox("Sheet to describe", list(sheets), key=K + "sheet") if len(sheets) > 1 else next(iter(sheets))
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
    if len(sheets) > 1:
        st.caption("Other sheets (" + ", ".join(s for s in sheets if s != sheet) + "): describe them in the README, or "
                   "come back and choose them here.")

    st.header("Step 2 · The paper or report")
    st.caption("Not published yet? Use a draft, thesis chapter, report, or the survey itself: anything with the item "
               "wording. Or skip this step and type the wording in Step 4.")
    paper = st.file_uploader("Paper or report (PDF, recommended)", type=["pdf"], key=K + "paper")
    text = PD.paper_text(paper.getvalue()) if paper else ""
    pasted = st.text_area("No PDF, or a scanned one? Paste the item wording here instead (optional): for example, the "
                          "table listing your survey items.", key=K + "pasted", height=100)
    text = (text + "\n" + pasted).strip()
    facts = PD.paper_facts(text)
    if paper and not PD.paper_text(paper.getvalue()).strip():
        st.warning("HuMeta couldn't read text from that PDF (it may be scanned). Paste the item wording above.")
    elif text:
        found = len(PD.candidate_items(text))
        st.caption(f"Found {found} sentence(s) that read like survey items and {len(facts['dois'])} DOI(s).")

    lib = library()
    sig = hashlib.sha1(data + sheet.encode() + text.encode()).hexdigest()
    if st.session_state.get(K + "sig") != sig:
        st.session_state[K + "sig"] = sig
        st.session_state[K + "rows"] = PD.suggest(df, text, lib)

    st.header("Step 3 · About the dataset")
    study = _study_form(facts, len(people))

    st.header("Step 4 · Check every column")
    st.markdown(
        "Each row is one column of your file with HuMeta's proposal. **Change anything that's wrong.** Untick "
        "*Include* for columns you won't share (names, emails, scratch columns).\n\n"
        "* **name**: the HuMeta variable name: lowercase, letters, numbers and underscores, at most 32 characters.\n"
        "* **construct**: what the column measures. Columns with the same construct are grouped; rename groups to "
        "what your paper calls them (for example *Environmental connectedness*).\n"
        "* **scale**: the response options. `likert4` is a 4-point rating scale (you name the points below); "
        "`selected` is 0/1 for ticked or not; leave blank for numbers and text.\n"
        "* **item_text**: the item as participants saw it, found in the paper where possible. **source**: the "
        "published scale it came from, if any.\n"
        "* **sensitivity**: `quasi_identifier` for things that could identify someone when combined (age, race, "
        "major, free text); `direct_identifier` for names, emails or student numbers (don't share these).")
    # the proposals stay fixed in session state; the table keeps the researcher's edits on top of them
    rows = _review_table(st.session_state[K + "rows"], lib)
    _groups_and_scales(rows, study, lib)

    st.header("Step 5 · Check and download")
    issues = PD.problems(rows, study)
    if issues:
        st.error("Fix these first:\n\n" + "\n".join(f"* {i}" for i in issues[:20])
                 + (f"\n* ... and {len(issues) - 20} more" if len(issues) > 20 else ""))
        return
    try:
        files = PD.build_package(rows, study, lib, _profile())
    except ValueError as error:
        st.error(str(error))
        return
    dictionary = pd.read_csv(io.BytesIO(files["data-dictionary.csv"]), dtype=str).fillna("")
    st.success(f"Ready: metadata for {len(dictionary)} variables in {len(files)} files.")
    st.dataframe(dictionary, hide_index=True, use_container_width=True)
    checks = profile_model.validate(json.loads(files["humeta.json"]))
    errors = [i for i in checks if i.severity == "error"]
    if errors:
        with st.expander(f"⚠️ {len(errors)} thing(s) HuMeta would flag before sharing", expanded=True):
            for i in errors:
                st.markdown(f"* **{i.element}**: {i.message}")
    slug = re.sub(r"[^a-z0-9]+", "-", study["title"].lower()).strip("-")[:40] or "dataset"
    st.download_button("⬇️ Download the metadata (.zip)", PD.zip_package(files), file_name=f"HuMeta-metadata-{slug}.zip",
                       mime="application/zip", type="primary")
    st.subheader("What to do with the files")
    st.caption("The same steps are in START-HERE.md in the .zip.")
    with st.container(border=True):
        st.markdown("\n".join(f"{n}. **{title}.** {body}" for n, (title, body)
                               in enumerate(PD.next_steps(json.loads(files["humeta.json"])), 1)))

    st.header("Step 6 · Add what's new to the HuMeta Library (optional)")
    _suggest_additions(rows, study, lib, publish_disabled, publish_hint)


def _what_you_need() -> None:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("What you upload")
        for name, need, what in PD.WHAT_TO_UPLOAD:
            st.markdown(f"**{name}** ({need})  \n{what}")
    with c2:
        st.subheader("What you get")
        st.markdown("A .zip of metadata files:")
        for name, what in PD.WHAT_YOU_GET[:3]:
            st.markdown(f"* `{name}`: {what}")
        with st.expander("All files"):
            for name, what in PD.WHAT_YOU_GET[3:]:
                st.markdown(f"* `{name}`: {what}")
    with st.expander("👀 See an example: three rows of a data dictionary"):
        st.dataframe(EXAMPLE, hide_index=True, use_container_width=True)
        st.caption("One row per column of your file, with its original header, so anyone reusing the data knows what "
                   "each column holds.")


def _study_form(facts: dict, n_rows: int) -> dict:
    p = _profile()
    pick = lambda vocab, label, key, default=None: st.selectbox(  # noqa: E731
        label, [None] + [t["id"] for t in p.vocab(vocab)], key=K + key,
        index=([None] + [t["id"] for t in p.vocab(vocab)]).index(default) if default else 0,
        format_func=lambda t: "Choose..." if t is None else p.label(vocab, t))
    title = st.text_input("Dataset title *", key=K + "title", placeholder="Data for: <your study's title>")
    authors = st.text_area("Authors *, one per line: Family, Given; ORCID iD (optional)", key=K + "authors",
                           placeholder="Libarkin, Julie C.; 0000-0003-2741-2737", height=90)
    c1, c2, c3 = st.columns(3)
    year = c1.number_input("Year (of the data)", 1950, 2100, value=None, step=1, key=K + "year")
    publisher = c2.text_input("Where the data are (publisher)", value="Knowledge Commons", key=K + "publisher")
    sample = c3.number_input("Number of participants", 0, value=facts.get("sample_size") or n_rows, step=1, key=K + "n")
    c1, c2 = st.columns(2)
    dataset_doi = c1.text_input("Dataset DOI (if it has one)", key=K + "ddoi", placeholder="10.17613/...")
    paper_doi = c2.text_input("Paper DOI (if published)", value=facts.get("doi", ""), key=K + "pdoi")
    others = [d for d in facts.get("dois", []) if d not in (paper_doi, dataset_doi)]
    sources = st.multiselect("DOIs of scales or works the data draw on (found in the paper)", others, default=[],
                             key=K + "sources")
    description = st.text_area("Short description of the data", key=K + "desc", height=80)
    keywords = st.text_input("Keywords, separated by commas", key=K + "kw")
    c1, c2 = st.columns(2)
    fields = c1.multiselect("Field(s)", [t["id"] for t in p.vocab("research_field")], default=["education"],
                            format_func=lambda t: p.label("research_field", t), key=K + "fields")
    roles = c2.multiselect("Who took part", [t["id"] for t in p.vocab("participant_role")],
                           format_func=lambda t: p.label("participant_role", t), key=K + "roles")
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
    creators = []
    for line in (authors or "").splitlines():
        if line.strip():
            name, _, orcid = line.partition(";")
            creators.append({"name": name.strip(), **({"orcid": orcid.strip()} if orcid.strip() else {})})
    return {"title": title, "creators": creators, "year": int(year) if year else None, "publisher": publisher,
            "dataset_doi": dataset_doi.strip(), "paper_dois": [paper_doi.strip()] if paper_doi.strip() else [],
            "source_dois": sources, "description": description,
            "keywords": [k.strip() for k in (keywords or "").split(",") if k.strip()], "fields": fields,
            "participant_roles": roles, "sample_size": int(sample) if sample else None,
            "human_subjects_review": review, "consent": consent, "consent_for_sharing": sharing,
            "identifiability": ident, "access_level": access, "governance_notes": gov or None,
            "construct_definitions": st.session_state.get(K + "defs", {}),
            "shared_constructs": st.session_state.get(K + "shared", {}),
            "scale_anchors": st.session_state.get(K + "anchors", {})}


def _review_table(rows: list[dict], lib) -> list[dict]:
    scales = sorted(set(lib.scales) | {f"likert{k}" for k in range(3, 8)} | {"present01", ""})
    edited = st.data_editor(
        pd.DataFrame(rows), key=K + "table", hide_index=True, use_container_width=True, num_rows="fixed",
        column_order=["include", "column", "original", "observed", "name", "label", "construct", "scale", "item_text",
                      "source", "sensitivity", "notes"],
        disabled=["column", "original", "observed"],
        column_config={
            "include": st.column_config.CheckboxColumn("Include", width="small"),
            "column": st.column_config.TextColumn("Col", width="small"),
            "original": st.column_config.TextColumn("Original header"),
            "observed": st.column_config.TextColumn("What's in it"),
            "scale": st.column_config.SelectboxColumn("scale", options=scales),
            "sensitivity": st.column_config.SelectboxColumn("sensitivity", options=list(PD.SENSITIVITY)),
            "item_text": st.column_config.TextColumn("item_text", width="large"),
        })
    return edited.fillna("").to_dict("records")


def _groups_and_scales(rows: list[dict], study: dict, lib) -> None:
    groups = []
    for r in PD.included(rows):
        if r["construct"] and r["construct"] != "Standard variable" and r["construct"] not in groups:
            groups.append(r["construct"])
    shared_ids = [None] + sorted(lib.constructs, key=lambda c: lib.constructs[c]["label"])
    with st.expander(f"Define your {len(groups)} construct(s) and link them to the HuMeta Library", expanded=True):
        st.caption("Give each construct a one-sentence definition, ideally from the paper. Then link it: **studies that "
                   "link the same Library construct are connected, even when they used different instruments**, and "
                   "studies that link the same instrument are connected more closely still. HuMeta pre-selects a match "
                   "when the name fits one in the Library; check it.")
        defs = st.session_state.setdefault(K + "defs", {})
        shared = st.session_state.setdefault(K + "shared", {})
        instruments = st.session_state.setdefault(K + "instruments", {})
        for g in groups:
            sources = [r.get("source", "") for r in PD.included(rows) if r["construct"] == g]
            st.markdown(f"**{g}**")
            defs[g] = st.text_input("Definition", key=K + "def_" + g, placeholder="What it means in your study")
            c1, c2 = st.columns(2)
            ckey, ikey = K + "shared_" + g, K + "instrument_" + g
            if ckey not in st.session_state:
                st.session_state[ckey] = PD.match_construct(g, lib)
            shared[g] = c1.selectbox("Same as a Library construct?", shared_ids, key=ckey,
                                     format_func=lambda c: "No (new to the Library)" if c is None else lib.constructs[c]["label"])
            choices = PD.instrument_choices(shared[g], lib)
            measuring = {i["id"] for i in lib.instruments_for_constructs([shared[g]])} if shared[g] else set()
            if ikey not in st.session_state or st.session_state[ikey] not in [None] + choices:
                st.session_state[ikey] = PD.match_instrument(sources, lib)
            instruments[g] = c2.selectbox(
                "Measured with a Library instrument?", [None] + choices, key=ikey,
                format_func=lambda i: "No, or not in the Library" if i is None else (
                    lib.instruments[i].get("name", i) + (f" ({lib.instruments[i]['acronym']})" if lib.instruments[i].get("acronym") else "")
                    + (" ✓ measures this construct" if i in measuring else "")))
            links = ([f"`humeta:construct:{shared[g]}`"] if shared[g] else []) + (
                [f"`humeta:instrument:{instruments[g]}`"] if instruments[g] else [])
            if links:
                st.caption("Connects through " + " and ".join(links) + ". These keywords go on your deposit (see the "
                           "steps after the download).")
            else:
                st.caption("Not linked yet. If it's new to the Library, suggest it in Step 6; once it is added, add its "
                           "keyword to your deposit.")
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
    study["shared_constructs"] = {g: c for g, c in st.session_state.get(K + "shared", {}).items() if c}
    study["shared_instruments"] = {g: i for g, i in st.session_state.get(K + "instruments", {}).items() if i}
    study["scale_anchors"] = st.session_state.get(K + "anchors", {})


def _suggest_additions(rows, study, lib, publish_disabled, publish_hint) -> None:
    rec = PD.library_additions(rows, study, lib)
    empty = PD.additions_problems(rec)
    if empty:
        st.caption(empty[0])
        return
    st.markdown(f"This dataset could add **{len(rec['constructs'])} construct(s)**, "
                f"**{len(rec['instruments'])} instrument(s)** with their items, and **{len(rec['scales'])} rating "
                "scale(s)** to the HuMeta Library, so the next researcher can reuse them. Library maintainers review "
                "every suggestion before anything is added. Name a **source** for items in Step 4 to include them "
                "as an instrument.")
    with st.expander("What would be sent"):
        st.json({k: v for k, v in rec.items() if k != "variable_names"} | {"variable_names": f"{len(rec['variable_names'])} names"})
    public_submission_warning()
    with st.form(K + "additions"):
        given = render_credit_fields(K + "additions")
        email = render_notify_field(K + "additions")
        ok = st.checkbox("I confirm this contains no data and no confidential information, and may be published.")
        sent = st.form_submit_button("Send to the HuMeta Library for review", disabled=publish_disabled, help=publish_hint)
    if sent:
        rec["credit"] = given
        issues = credit.credit_problems(given) + notify.email_problems(email) + ([] if ok else ["Tick the confirmation box."])
        for issue in issues:
            st.error(issue)
        if not issues:
            path, content = R.file_for(rec)
            with st.spinner("Opening a pull request for review..."):
                message = open_review_pull_request(suggestion_type="Library additions", title_summary=R.title_for(rec),
                                                   files={path: content},
                                                   description=R.pr_description(rec) + notify.marker(notify_token(email)))
            (st.error if "❌" in message else st.success)(message)
