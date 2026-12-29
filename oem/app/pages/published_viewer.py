# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Module 6: Find Related Data.

Datasets deposited in the STEMEd+ Commons Library that share instruments, constructs,
or theories with your study, from the index the HuMeta library catalogue website
publishes daily; plus the study summaries researchers have shared.
"""

from __future__ import annotations

import os

import pandas as pd
import streamlit as st

from oem import catalog as CAT
from oem import datasets as D
from oem.app.common import load_published_summaries, navigate_to_module
from oem.app import example as EX
from oem.app.profile_form import current_record, library
from oem.app.steps import Choice, glossary_note, glossary_sidebar, module_intro, module_notes, start_choices


@st.cache_data(ttl=3600, show_spinner=False)
def _dataset_index() -> dict | None:
    if os.environ.get("HUMETA_LIBRARY_SNAPSHOT"):  # the tests: no network
        return {"format": "humeta-dataset-index", "datasets": []}
    try:
        return D.fetch_index()
    except Exception:  # noqa: BLE001 - shown as "can't reach the Library" below
        return None


@st.cache_data(ttl=3600, show_spinner=False)
def _catalog() -> dict | None:
    if os.environ.get("HUMETA_LIBRARY_SNAPSHOT"):  # the tests: no network
        return {"format": CAT.FORMAT, "datasets": {}, "variables": []}
    try:
        return D.fetch_catalog()
    except Exception:  # noqa: BLE001 - shown as "can't reach the Library" below
        return None


def render(*, signed_in: bool, publish_disabled: bool, publish_hint: str | None) -> None:
    st.header("🔎 Find Related Data")
    module_intro([":material/tab: 4 tabs", ":material/public: Data stay in the Library"],
                 "Find data sets in the [STEMEd+ Commons Library](" + D.DATA_COLLECTION_URL + ") that used the same "
                 "surveys, ideas, or theories as your study, or that have the variables you need.")
    if not EX.active():
        start_choices([
            Choice("🔎", "Search below", "Start with **Related to my study**, or search for a variable such as age or "
                   "belonging.", here=True),
            EX.choice("m6"),
            None if current_record() is not None else
            Choice("📝", "No study profile yet?", "Describe your study in Module 1 to see data sets related to it.",
                   button="Go to Module 1", key="m6_start_to_m1", on_click=navigate_to_module,
                   args=("1. Describe Your Study",)),
        ])
    glossary_sidebar()
    tab_related, tab_variables, tab_all, tab_summaries = st.tabs(
        ["Related to my study", "Find variables across studies", "All datasets", "Shared study summaries"])
    index = _dataset_index()

    with tab_related:
        record = current_record()
        if index is None:
            st.warning("Can't reach the HuMeta library catalogue's dataset list right now. Try again later, or "
                       f"[browse the datasets]({D.DATASETS_PAGE_URL}) directly.")
        elif record is None:
            st.info("Describe your study in Module 1 and add the constructs and instruments you used (Module 3) to find "
                    "related datasets.")
            st.button("Go to 1. Describe Your Study", key="m6_to_m1", on_click=navigate_to_module,
                      args=("1. Describe Your Study",))
        else:
            links = D.study_links(record)
            if not (links["instruments"] or links["constructs"] or links["frameworks"]):
                st.info("Your profile doesn't name instruments, constructs, or theories yet. Add them in Module 3 to find "
                        "related datasets.")
                st.button("Go to 3. Check, Register & Export", key="m6_to_m3", on_click=navigate_to_module,
                          args=("3. Check, Register & Export",))
            else:
                matches = D.related(index, record)
                if not matches:
                    st.info("No deposited datasets share an instrument, construct, or theory with your study yet. Yours "
                            "could be the first: see Module 4.")
                for m in matches:
                    _dataset_card(m.dataset, "Shares " + ", ".join(m.reasons))

    with tab_variables:
        _find_variables()

    with tab_all:
        if index is None:
            st.warning(f"Can't reach the dataset list right now. [Browse the datasets]({D.DATASETS_PAGE_URL}) directly.")
        else:
            rows = index.get("datasets") or []
            if not rows:
                st.info("No datasets have been deposited in the STEMEd+ Commons Library's Data collection yet.")
            else:
                lib = library()
                st.dataframe(pd.DataFrame([{
                    "Title": d.get("title"), "Creators": ", ".join(d.get("creators") or []),
                    "Published": d.get("date"),
                    "Instruments": ", ".join((lib.instruments.get(i) or {}).get("name", i) for i in d.get("instruments") or []),
                    "Page": D.dataset_page(d),
                } for d in rows]), use_container_width=True, hide_index=True,
                    column_config={"Page": st.column_config.LinkColumn("HuMeta library catalogue page", display_text="Open")})
            if index.get("fetched"):
                st.caption(f"From the STEMEd+ Commons Library, checked {index['fetched']}.")
        st.button("How to deposit your data (Module 4)", key="m6_to_m4", on_click=navigate_to_module,
                  args=("4. Deposit Data in the STEMEd+ Commons Library",))

    with tab_summaries:
        summaries = load_published_summaries()
        if not summaries:
            st.info("No study summaries have been shared yet. Share yours from Module 2.")
        else:
            st.dataframe(pd.DataFrame([{
                "Study": item.get("study_title", ""),
                "Content domain": (item.get("study_metadata") or {}).get("content_domain", ""),
                "Theories": ", ".join((item.get("study_metadata") or {}).get("selected_theories", []) or []),
                "Variables": len((item.get("study_metadata") or {}).get("variables", []) or []),
                "Shared": item.get("published_at", ""),
            } for item in summaries]), use_container_width=True, hide_index=True)
    module_notes("the four tabs, and the words HuMeta uses", _notes)


def _notes() -> None:
    st.markdown("* **Related to my study**: data sets that share a survey (instrument), idea (construct), or theory "
                "with your study profile.\n"
                "* **Find variables across studies**: search for a variable, such as age or belonging, and request it "
                "from several data sets at once.\n"
                "* **All datasets** and **Shared study summaries**: browse everything.\n\n"
                "The data stay in the Library: follow a link to see each deposit and its terms.")
    glossary_note()


def _dataset_card(ds: dict, why: str) -> None:
    with st.container(border=True):
        st.markdown(f"**[{ds.get('title')}]({D.dataset_page(ds)})**")
        meta = " · ".join(x for x in (", ".join(ds.get("creators") or []), (ds.get("date") or "")[:4]) if x)
        st.caption(" · ".join(x for x in (meta, why, "files restricted" if ds.get("files_public") is False else "") if x))
        if ds.get("description"):
            st.write(ds["description"])
        st.link_button("Get the data", ds.get("url") or D.dataset_page(ds))


def _find_variables() -> None:
    """Pick variables from every described dataset, and get a data request list. Metadata only."""
    st.markdown("Every variable described in the STEMEd+ Data collection, in one catalog. **Tick the variables you want** "
                "(say, every sense-of-belonging item, plus age) and get a **data request list**: which datasets to get, "
                "where, which columns to take from each, how to cite them, and where studies aren't directly comparable. "
                f"The catalog holds descriptions only; the data stay in the STEMEd+ Commons Library. Also on the "
                f"[HuMeta library catalogue website]({D.VARIABLES_PAGE_URL}).")
    cat = _catalog()
    if cat is None:
        st.warning(f"Can't reach the variable catalog right now. [Open it on the Library website]({D.VARIABLES_PAGE_URL}).")
        return
    if not cat.get("variables"):
        st.info("No deposited dataset has a HuMeta data dictionary or codebook yet. Describe yours in Module 7 (data you "
                "already have) or Module 2, and deposit the files: your variables appear here within a day.")
        return
    lib = library()
    present_c = sorted({v["construct_id"] for v in cat["variables"] if v["construct_id"]},
                       key=lambda c: lib.constructs.get(c, {}).get("label", c))
    doi_names = {CAT.instrument_key(v): f"{v.get('instrument_name') or v['instrument_doi']} (not in the Library)"
                 for v in cat["variables"] if v.get("instrument_doi")}
    present_i = sorted({CAT.instrument_key(v) for v in cat["variables"] if CAT.instrument_key(v)},
                       key=lambda i: lib.instruments.get(i, {}).get("name") or doi_names.get(i, i))
    c1, c2, c3 = st.columns(3)
    construct = c1.selectbox("Construct", [""] + present_c, key="m6v_construct",
                             format_func=lambda c: "Any" if not c else lib.constructs.get(c, {}).get("label", c))
    instrument = c2.selectbox("Instrument", [""] + present_i, key="m6v_instrument",
                              format_func=lambda i: "Any" if not i else lib.instruments.get(i, {}).get("name")
                              or doi_names.get(i, i))
    text = c3.text_input("Search names, labels, wording", key="m6v_text")
    std = st.checkbox("Also show demographic and standard variables (age, race and ethnicity, ...)", value=True,
                      key="m6v_std")
    found = CAT.search(cat, text=text, construct_id=construct, instrument_id=instrument)
    if std and (construct or instrument):
        found += [v for v in CAT.search(cat, standard=True) if v["dataset"] in {f["dataset"] for f in found}
                  and v not in found]
    elif not std:
        found = [v for v in found if not v["standard"]]
    if not found:
        st.info("No variables match. Try fewer filters.")
        return
    titles = {k: d["title"] for k, d in cat["datasets"].items()}
    table = pd.DataFrame([{
        "Pick": False, "Variable": v["variable"], "Label": v["label"],
        "Construct": v["construct"] or (lib.constructs.get(v["construct_id"], {}).get("label", "") if v["construct_id"] else "")
                     or ("Standard variable" if v["standard"] else ""),
        "Instrument": lib.instruments.get(v["instrument_id"], {}).get("name", "") if v["instrument_id"] else
                      doi_names.get(CAT.instrument_key(v), ""),
        "Values": v["values"], "Wording": v["item_wording"], "Dataset": titles.get(v["dataset"], v["dataset"]),
        "Access": cat["datasets"][v["dataset"]]["access"], "key": CAT.variable_key(v)} for v in found[:2000]])
    st.caption(f"{len(found)} variable(s) in {len({v['dataset'] for v in found})} dataset(s).")
    if st.button("Pick all shown", key="m6v_all"):
        st.session_state["m6v_round"] = st.session_state.get("m6v_round", 0) + 1
        st.session_state["m6v_pick_all"] = True
    elif st.session_state.get("m6v_filters") != (construct, instrument, text, std):
        st.session_state["m6v_pick_all"] = False
    st.session_state["m6v_filters"] = (construct, instrument, text, std)
    table["Pick"] = bool(st.session_state.get("m6v_pick_all"))
    edited = st.data_editor(table, key=f"m6v_table_{construct}_{instrument}_{text}_{std}_{st.session_state.get('m6v_round', 0)}",
                            hide_index=True,
                            use_container_width=True, column_order=[c for c in table.columns if c != "key"],
                            disabled=[c for c in table.columns if c != "Pick"],
                            column_config={"Pick": st.column_config.CheckboxColumn("Pick", width="small")})
    keys = edited.loc[edited["Pick"], "key"].tolist()
    if not keys:
        st.caption("Tick variables to make a data request list.")
        return
    req = CAT.request_list(cat, keys, lib)
    st.subheader(f"Your data request: {req['variables']} variables from {len(req['datasets'])} dataset(s)")
    for note in req["comparability"]:
        st.warning(note)
    for d in req["datasets"]:
        with st.container(border=True):
            st.markdown(f"**[{d['title']}]({d['data_url']})**  \n{d['access_note']}"
                        + (f" · file: {', '.join(d['data_files'])}" if d["data_files"] else ""))
            st.markdown("Columns: " + "; ".join(f"`{c['column']}` → `{c['variable']}`" for c in d["columns"]))
            st.caption(f"Cite: {d['citation']}")
    c1, c2, c3 = st.columns(3)
    c1.download_button("⬇️ Request list (.csv)", CAT.request_csv(req), "humeta-data-request.csv", "text/csv")
    c2.download_button("⬇️ Instructions (.md)", CAT.request_markdown(req), "humeta-data-request.md", "text/markdown")
    c3.download_button("⬇️ R script to combine", CAT.request_r_script(req), "humeta-combine.R", "text/plain")
    st.caption("Use each dataset only as its license and the participants' consent allow.")
