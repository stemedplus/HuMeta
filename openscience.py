# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""HuMeta Portal: Streamlit entry point.

Run with ``streamlit run openscience.py``. Page code lives in ``oem/app/pages/``;
shared helpers in ``oem/app/common.py``; Streamlit-free logic in ``oem/``.
"""

from __future__ import annotations
import streamlit as st
import json
from oem import feedback
from oem import usage
from oem.app import example
from oem.datasets import PROFILE_HELPER_URL
from oem.app.common import (ABOUT, render_stemedplus_profile_prompt, HUMETA_PAGE, PARTS, hide_closed_sidebar, improve_caption_contrast, render_beta_banner, render_help_box, render_module_bar, scroll_to_top_on_new_module, auth_is_configured, render_feedback_box, render_ask_community, current_project, empty_project, navigate_to_module, parse_project_file, render_project_download, render_value_card, researcher_display_name, researcher_sign_in_label, sign_in_providers, STUDY_PATH, researcher_is_signed_in, use_published_library, value_propositions)
from oem.app.pages import (
    analytics,
    data_repository,
    framework_measures,
    metadata_check,
    published_data,
    published_viewer,
    study_profile,
)


# Storage model (no database):
# - Private study profiles and variable plans live only in a project file the
#   researcher downloads and re-opens; the app never stores them.
# - Private datasets are analyzed in memory for the current session only.
# - Public study records and research data live in the STEMEd+ Commons Library,
#   where researchers deposit them; the app keeps none.

# App configuration and session setup
st.set_page_config(page_title="HuMeta Portal", layout="wide")
hide_closed_sidebar()  # keyboard users: no Tab stops in a sidebar that's closed (#161)
improve_caption_contrast()  # keep captions, links, and inline badges at WCAG 2.2 AA (#150)
use_published_library()
if "session_instruments" not in st.session_state:
    st.session_state.session_instruments = []

# Engine selection sidebar routing
st.session_state.setdefault("app_mode", ABOUT)
# Links can open a module directly: humeta.streamlit.app/?module=7 (once per session, so the sidebar still works)
if "module" in st.query_params and not st.session_state.get("_opened_from_link"):
    st.session_state["_opened_from_link"] = True
    usage.count(usage.path("link", f"module-{st.query_params['module']}"), event=True)
    wanted = f"{st.query_params['module']}."
    st.session_state["app_mode"] = next((m for info in PARTS.values() for m in info["modules"] if m.startswith(wanted)),
                                        st.session_state["app_mode"])
with st.sidebar:
    st.button(ABOUT, key="nav_about", use_container_width=True, on_click=navigate_to_module, args=(ABOUT,),
              type="primary" if st.session_state["app_mode"] == ABOUT else "secondary")
    # Right under About this app, where people look first: what HuMeta is, and small ways to help
    st.link_button("📖 About HuMeta and how to take part", HUMETA_PAGE, use_container_width=True)
    st.link_button("👤 Set up your STEMEd+ profile", PROFILE_HELPER_URL, use_container_width=True)
    render_help_box()
    for part, info in PARTS.items():
        st.markdown(f"**{part}**")
        st.caption(info["about"])
        for module in info["modules"]:
            st.button(module, key=f"nav_{module}", use_container_width=True, on_click=navigate_to_module,
                      args=(module,), type="primary" if st.session_state["app_mode"] == module else "secondary")
app_mode = st.session_state["app_mode"]
scroll_to_top_on_new_module(app_mode)
usage.count_module(app_mode)  # anonymous counts, only when GOATCOUNTER_TOKEN is set (oem/usage.py)
usage.count_downloads()

signed_in = researcher_is_signed_in()

with st.sidebar:
    st.divider()
    st.subheader("📁 Project file")
    st.caption(
        "Your study profile (Module 1) and variable plan (Module 2) are kept in a project "
        "file on your own computer. The app does not store them. You can choose to share "
        "recommendations (Module 2), which go to GitHub for review. Studies and data are never "
        "published through the app: deposit them in the STEMEd+ Commons Library (Modules 3 and 4)."
    )
    project_upload = st.file_uploader(
        "Open a project file",
        type=["json"],
        key="project_file_upload",
        help="Open a .humeta-project.json file you downloaded earlier.",
    )
    if project_upload is not None:
        upload_marker = (project_upload.name, project_upload.size)
        if st.session_state.get("loaded_project_marker") != upload_marker:
            try:
                st.session_state["project"] = parse_project_file(project_upload.getvalue())
                st.session_state["loaded_project_marker"] = upload_marker
                st.success("Project opened.")
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as project_error:
                st.error(f"Could not open the project file: {project_error}")
    sidebar_project = current_project()
    if sidebar_project.get("study") or sidebar_project.get("module2_plan"):
        sidebar_study = sidebar_project.get("study") or {}
        st.caption(f"Current study: **{sidebar_study.get('study_title') or 'Untitled draft'}**")
        render_project_download(key="sidebar_project_download")
        if st.button("Start a new project", use_container_width=True):
            st.session_state["project"] = empty_project()
            st.session_state.pop("loaded_project_marker", None)
            st.rerun()
    else:
        st.caption("No study profile yet. Save one in Module 1, or open a project file.")

    st.divider()
    st.subheader("🔐 Researcher sign-in")
    if not auth_is_configured():
        st.caption(
            "Sign-in is not configured for this deployment. Everything works without it "
            "except sending recommendations for review."
        )
    elif signed_in:
        st.caption(f"Signed in with {researcher_sign_in_label()} as {researcher_display_name()}")
        if st.button("Sign out", use_container_width=True):
            st.logout()
    else:
        providers = sign_in_providers()
        st.caption(
            f"Sign in with {', '.join(p.label for p in providers[:-1]) + ', or ' if len(providers) > 1 else ''}"
            f"{providers[-1].label} to send feedback or recommendations for review. "
            "A university Google account works."
        )
        for provider in providers:
            if st.button(f"Sign in with {provider.label}", key=f"sign_in_{provider.key or 'default'}",
                         use_container_width=True, type="primary"):
                st.login(provider.key)
    st.caption("[Privacy policy](https://stemedplus.github.io/HuMeta/privacy/) · "
               "[Terms of service](https://stemedplus.github.io/HuMeta/terms/)")

    st.divider()
    st.caption("💬 Trying the app? Use **Send feedback about this page** at the bottom of any page, or share an "
               "idea about HuMeta as a whole here. No GitHub account needed.")
    render_feedback_box(feedback.OVERALL, title="💡 Suggest an idea for HuMeta", divider=False, kind="idea")

    # AGPL-3.0 section 13: offer users of the hosted app its source code.
    st.divider()
    st.caption(
        "Free software under the [GNU AGPL v3](https://www.gnu.org/licenses/agpl-3.0.html). "
        "[Source code](https://github.com/stemedplus/HuMeta)"
    )

# The full title and beta notice on the About page; on a module, one quiet line, so its first question comes soon.
if app_mode == ABOUT:
    st.title("🔬 HuMeta Portal")
    st.caption("Built on HuMeta: The Social Science, Humanities, and Education Study Metadata Profile")
    st.caption("Study metadata aligned with DataCite, Dublin Core, DDI, schema.org, and ERIC, with an open instrument "
               "library.")
    render_beta_banner()
else:
    render_module_bar()

if app_mode == "About this app":
    st.header("🔬 Describe your study so others can find, understand, and build on it")
    st.markdown(
        "HuMeta Portal is a free, open-source web app that guides researchers in education, the social sciences, and "
        "the arts and humanities through a study's life cycle. Describe your study and link it to theories or conceptual "
        "models, and through them to the constructs and measures they name. Check, register, and deposit your study "
        "design and data, analyze your data in the app, and find related data. HuMeta records each step in the "
        "[HuMeta profile](https://github.com/stemedplus/humeta-profile), an open metadata application profile that builds on "
        "[DataCite](https://schema.datacite.org/), [DDI](https://ddialliance.org/), and [schema.org](https://schema.org/), "
        "so studies can be found, understood, and reused across fields. It started with STEM education research."
    )
    st.info(STUDY_PATH)
    for part, info in PARTS.items():
        st.subheader(part)
        st.caption(info["about"])
        for value_card in value_propositions:
            if value_card[3] in info["modules"]:
                render_value_card(value_card, show_open_button=True)
    st.subheader("Part of STEMEd+ Commons")
    st.caption("HuMeta is built by STEMEd+ Commons, a free community for researchers in STEM education and beyond: "
               "people, lists, funding, jobs, and a library with DOIs where HuMeta deposits your studies and data.")
    render_stemedplus_profile_prompt()
else:
    if app_mode != "7. Describe Existing Data":  # Module 7 has its own example
        example.banner()

# Nothing private is stored by the app, so every module is fully usable without
# signing in. Sign-in is required only to submit items for public review.
publish_disabled = not signed_in or example.active()  # nothing from the made-up example goes public
publish_hint = (
    "Not in the made-up example: stop the example to submit your own work." if example.active()
    else None if signed_in
    else "Sign in (sidebar) to submit this for maintainer review."
)

PAGES = {
    "1. Describe Your Study": study_profile.render,
    "2. Theory and Measures": framework_measures.render,
    "3. Check, Register & Export": metadata_check.render,
    "4. Deposit Data in the STEMEd+ Commons Library": data_repository.render,
    "5. Descriptive & Scale Analytics": analytics.render,
    "6. Find Related Data": published_viewer.render,
    "7. Describe Existing Data": published_data.render,
}

if app_mode in PAGES:
    PAGES[app_mode](signed_in=signed_in, publish_disabled=publish_disabled, publish_hint=publish_hint)
    # What the module does, for anyone who wants it: at the bottom, not between the visitor and the first question
    with st.expander("About this module: what it does and what you'll get", expanded=False):
        render_value_card(next(card for card in value_propositions if card[3] == app_mode))

render_ask_community(app_mode)
render_feedback_box(app_mode)
