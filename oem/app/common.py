# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Streamlit helpers shared by every page: sign-in, project files, published
records, the measure catalog, review pull requests, and module cards."""

from __future__ import annotations
import streamlit as st

from oem import usage
from oem import credit
import json
import os
import re
import hashlib
import time
import uuid
from github import Github
from oem import auth, community, feedback
from oem import library as library_source
from oem.vocab import (APP_DIR, DEFAULT_GITHUB_REPO, DEFAULT_LIBRARY_REPO, DEFAULT_PROFILE_REPO, LEGACY_PROJECT_FILE_FORMATS, PROJECT_FILE_FORMAT)


# Storage model (no database):
# - Private study records and Module 2 plans live only in a project file the
#   researcher downloads and re-opens; the app never stores them.
# - Private datasets are analyzed in memory for the current session only.
# - Public study records and research data live in the STEMEd+ Commons Library,
#   where researchers deposit them; the app keeps none.

def sign_in_providers() -> list[auth.Provider]:
    """The sign-in providers (Google, ORCID) set up in this deployment's secrets."""
    try:
        return auth.configured_providers(st.secrets.get("auth"))
    except Exception:
        return []


def auth_is_configured() -> bool:
    """True when at least one sign-in provider is set up in the secrets' [auth] section."""
    return bool(sign_in_providers())


def researcher_is_signed_in() -> bool:
    return auth_is_configured() and bool(getattr(st.user, "is_logged_in", False))


def researcher_display_name() -> str:
    name = auth.display_name(st.user) if researcher_is_signed_in() else ""
    return name or "Signed-in researcher"


def researcher_sign_in_label() -> str:
    """Which provider the researcher signed in with, e.g. 'ORCID' ('' when not signed in)."""
    return auth.provider_label(st.user.get("provider")) if researcher_is_signed_in() else ""


def researcher_orcid() -> str:
    """The researcher's ORCID iD when they signed in with ORCID (ORCID's sign-in subject is the iD), else ''."""
    if not researcher_is_signed_in() or researcher_sign_in_label() != "ORCID":
        return ""
    return credit.normalize_orcid(str(st.user.get("sub", "")))


def researcher_reference() -> str:
    """Stable, non-identifying reference for a signed-in researcher.

    The OIDC subject is hashed so pull requests can be traced to an account
    without publishing an email address or raw identifier.
    """
    if not researcher_is_signed_in():
        return ""
    subject = str(st.user.get("sub") or st.user.get("email") or "")
    return hashlib.sha256(subject.encode("utf-8")).hexdigest()[:12] if subject else ""


# ---------- Researcher-kept project files ----------

def empty_project() -> dict:
    return {
        "format": PROJECT_FILE_FORMAT,
        "schema_version": 1,
        "study": None,
        "module2_plan": {},
        "profile_record": None,
    }


def current_project() -> dict:
    if "project" not in st.session_state:
        st.session_state["project"] = empty_project()
    return st.session_state["project"]


def parse_project_file(raw_bytes: bytes) -> dict:
    project = json.loads(raw_bytes.decode("utf-8"))
    if not isinstance(project, dict) or project.get("format") not in (PROJECT_FILE_FORMAT, *LEGACY_PROJECT_FILE_FORMATS):
        raise ValueError("This is not a HuMeta Portal project file.")
    study = project.get("study")
    if study is not None and (not isinstance(study, dict) or not study.get("id")):
        raise ValueError("The project file's study profile is missing or malformed.")
    plan = project.get("module2_plan") or {}
    if not isinstance(plan, dict):
        raise ValueError("The project file's variable plan (Module 2) is malformed.")
    profile_record = project.get("profile_record")
    if profile_record is not None and not isinstance(profile_record, dict):
        raise ValueError("The project file's study profile is malformed.")
    loaded = empty_project()
    loaded.update({"study": study, "module2_plan": plan, "profile_record": profile_record})
    return loaded


def project_file_bytes() -> bytes:
    project = dict(current_project())
    project["saved_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return json.dumps(project, ensure_ascii=False, indent=2).encode("utf-8")


def project_file_name() -> str:
    study = current_project().get("study") or {}
    slug = re.sub(r"[^a-z0-9]+", "_", str(study.get("study_title") or "study").lower()).strip("_")
    return f"{(slug or 'study')[:60]}.humeta-project.json"


def render_project_download(key: str, label: str = "Download project file") -> None:
    st.download_button(
        label,
        data=project_file_bytes(),
        file_name=project_file_name(),
        mime="application/json",
        key=key,
        use_container_width=True,
        help="Keep this file somewhere safe (e.g., your institution's storage). "
        "The app does not keep a copy; open it again from the sidebar to continue.",
    )


# ---------- The published library catalogue ----------

@st.cache_resource(ttl=3600, show_spinner=False)
def _switch_to_published_library() -> str:
    return str(library_source.use_published())


def use_published_library() -> None:
    """Read the instrument library the HuMeta library catalogue website publishes (checked at most hourly).

    If it can't be reached, the app keeps the last good copy, or the snapshot in library/.
    """
    _switch_to_published_library()


def safe_slug(value: str, fallback: str = "item", max_length: int = 60) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return (slug or fallback)[:max_length].strip("-") or fallback


def context_search_terms(value: str) -> list[str]:
    stop_words = {
        "about", "after", "among", "and", "are", "for", "from", "into",
        "its", "our", "that", "the", "their", "this", "through", "with",
    }
    return list(dict.fromkeys(
        token
        for token in "".join(
            character.lower() if character.isalnum() else " "
            for character in str(value)
        ).split()
        if len(token) > 2 and token not in stop_words
    ))



MEASURE_CATALOG_PATH = APP_DIR / "catalogs" / "measure_catalog.json"
MEASURE_CATALOG_REQUIRED_FIELDS = {
    "measure_id",
    "discipline",
    "study_area",
    "variable",
    "theory_framework",
    "measure_name",
    "population_context",
    "response_format",
    "scoring",
    "validity_evidence",
    "reliability_evidence",
    "citation",
    "doi_url",
    "source_url",
    "license",
    "notes",
}


def load_measure_catalog() -> list[dict]:
    with MEASURE_CATALOG_PATH.open(encoding="utf-8") as catalog_file:
        catalog = json.load(catalog_file)
    if not isinstance(catalog, dict) or not isinstance(catalog.get("measures"), list):
        raise ValueError("Catalog must be a JSON object containing a 'measures' list.")
    if catalog.get("catalog_version") != 1:
        raise ValueError("Unsupported measure catalog version.")
    for index, measure in enumerate(catalog["measures"]):
        if not isinstance(measure, dict):
            raise ValueError(f"Catalog entry {index + 1} must be a JSON object.")
        missing_fields = MEASURE_CATALOG_REQUIRED_FIELDS - measure.keys()
        if missing_fields:
            raise ValueError(
                f"Catalog entry {index + 1} is missing fields: "
                f"{', '.join(sorted(missing_fields))}."
            )
    return catalog["measures"]


#: How Modules 1 to 3 fit together, shown in the sidebar and on the About page
STUDY_PATH = (
    "HuMeta has three parts. **Part 1, Design your study** (Modules 1–3): describe the study and the theory and "
    "measures behind it, then check that description and register the study for a DOI. **Part 2, Share and connect "
    "your results** (Modules 4–6): deposit the data, analyze them, and find related data from other studies. **Part 3, Already have data?** "
    "(Module 7): for data already collected, published or not, upload the data file (and the paper or report, if "
    "there is one) and get metadata for every variable."
)

# The three parts of HuMeta and their modules, in order (sidebar navigation and the About page).
PARTS = {
    "Part 1 · Design your study": {
        "about": "Describe the study, plan its theory and measures, and register it for a DOI.",
        "modules": ["1. Describe Your Study", "2. Theory and Measures", "3. Check, Register & Export"],
    },
    "Part 2 · Share and connect your results": {
        "about": "Deposit the data, analyze them, and connect them to related data.",
        "modules": ["4. Deposit Data in the STEMEd+ Commons Library", "5. Descriptive & Scale Analytics", "6. Find Related Data"],
    },
    "Part 3 · Already have data?": {
        "about": "Data already collected, published or not: get metadata for every variable.",
        "modules": ["7. Describe Existing Data"],
    },
}
ABOUT = "About this app"

value_propositions = [
    (
        "1. Describe Your Study",
        "📐 One Shared Metadata Standard",
        "Describes every study with HuMeta: The Social Science, Humanities, and Education Study Metadata Profile, so studies across "
        "institutions use the same fields and vocabularies and stay searchable and comparable.",
        "1. Describe Your Study",
        [
            "Start by choosing your fields: Education, Social science, or Arts and humanities.",
            "Describe the study, team, design, population, sources, and field-specific details.",
            "Record ethics review, consent for participation and for data sharing, and access plans.",
            "Address Indigenous data governance (CARE) where it applies.",
            "Save it to a project file you keep — the app stores nothing private.",
        ],
    ),
    (
        "2. Theory and Measures",
        "🗺️ From Theory to Measures",
        "Starts from the framework that guides the study, whether a theory, a lens, your own framework, or an exploratory "
        "approach, and links each of its constructs to how it is measured or coded.",
        "2. Theory and Measures",
        [
            "Choose a theory, lens, or your own framework; it supplies the constructs.",
            "Give each construct a measure: a library instrument you judge fits, your own questions, or codes.",
            "The framework's relationships draw the diagram; download the codebook and variable matrix.",
            "Recommend theories, frameworks, and instruments so they are available to everyone.",
        ],
    ),
    (
        "3. Check, Register & Export",
        "🏷️ Standards-Ready Metadata",
        "Completes your study profile with the constructs you measure, checks it against the profile's "
        "responsible-sharing rules, registers the study for a DOI, and exports metadata for archives and indexes.",
        "3. Check, Register & Export",
        [
            "Add constructs measured, suggested from your variable plan (Module 2).",
            "See what to fix before sharing: consent, de-identification, review, CARE.",
            "Register the study in the STEMEd+ Commons Library's Studies collection to give it a DOI (PDF and humeta.json).",
            "Export HuMeta JSON, DataCite 4.7 (JSON/XML), ERIC descriptors, and DDI-Codebook for social science archives.",
        ],
    ),
    (
        "4. Deposit Data in the STEMEd+ Commons Library",
        "📦 Share Data in the STEMEd+ Commons Library",
        "Gets your dataset ready to deposit in the STEMEd+ Commons Library, which gives it a DOI, and "
        "links it to the instruments, constructs, and theories you used so others can find it.",
        "4. Deposit Data in the STEMEd+ Commons Library",
        [
            "Download your HuMeta profile (humeta.json) to attach to the deposit.",
            "Get the HuMeta keywords that link your deposit, even if its files are restricted.",
            "Deposit directly in the STEMEd+ Commons Library: the portal never receives your data.",
        ],
    ),
    (
        "5. Descriptive & Scale Analytics",
        "📊 Analysis by Construct",
        "Matches your data's columns to the constructs in your variable plan and reports descriptives, scale "
        "scores, reliability, correlations, group and before/after comparisons, and regression, computed with an "
        "established open-source package.",
        "5. Descriptive & Scale Analytics",
        [
            "Upload a private dataset (kept in memory only) or try example data.",
            "Columns match your plan automatically; see each construct's scores and Cronbach's alpha with a 95% CI.",
            "Correlate scores, compare groups or timepoints, test associations, and run linear or logistic regression.",
            "Download results, a PDF report, and an R script that reproduces them.",
        ],
    ),
    (
        "6. Find Related Data",
        "🔎 Discover Related Data",
        "Finds datasets in the STEMEd+ Commons Library that used the same instruments, constructs, or theories as your study.",
        "6. Find Related Data",
        [
            "See related datasets, ranked by what they share with your study.",
            "Browse every dataset in the STEMEd+ Commons Library's Data collection.",
        ],
    ),
    (
        "7. Describe Existing Data",
        "🗂️ Metadata for Data You Already Have",
        "For data already collected, published or not. Upload the data file, and the paper or report if there is one, "
        "and get metadata for every variable: names, labels, "
        "constructs, item wording, and response scales, ready to deposit with the data.",
        "7. Describe Existing Data",
        [
            "Upload the data (CSV or Excel) and, if you have one, the paper or report (PDF). Nothing is stored or sent anywhere.",
            "HuMeta proposes metadata for every column, using the item wording it finds; you check each one.",
            "Download a data dictionary, README, DDI codebook, DataCite metadata, and HuMeta record.",
            "Send new constructs, instruments, and scales to the HuMeta library catalogue for review, with credit.",
        ],
    ),
]

ALLOWED_PR_FOLDERS = ("suggestions/frameworks/", "suggestions/instruments/", "suggestions/corrections/",
                      "suggestions/analyses/", "suggestions/additions/",
                      "suggestions/contributed-instruments/")
#: Folders that live in the HuMeta library catalogue's repository rather than this one
LIBRARY_PR_FOLDERS = ("suggestions/frameworks/", "suggestions/instruments/", "suggestions/corrections/",
                      "suggestions/additions/", "suggestions/contributed-instruments/")


LICENSE_GUIDE_URL = "https://creativecommons.org/share-your-work/cclicenses/"
LICENSE_CHOOSER_URL = "https://creativecommons.org/chooser/"
LICENSE_HELP = (
    "Not sure which license to choose? Read [about the Creative Commons licenses]("
    + LICENSE_GUIDE_URL + ") or try the [license chooser](" + LICENSE_CHOOSER_URL + "). "
    "For research data, CC0 and CC BY are the most widely reused. Licenses are hard to take back "
    "once data are shared, so check your institution's and funder's requirements first."
)


LICENSE_TABLE_NOTE = (
    "The License column says how each item may be reused. Learn [about the Creative Commons licenses]("
    + LICENSE_GUIDE_URL + ")."
)


def license_help_link() -> None:
    """Show links to license guidance under any license field."""
    st.caption(LICENSE_HELP)


PUBLIC_SUBMISSION_NOTICE = (
    "**Visible as soon as you submit.** Submitting opens a pull request on the project's GitHub "
    "repository. Anyone who can view the repository can see what you submit right away, before a "
    "maintainer reviews it, and it stays in the repository's history even if it is not accepted. "
    "Do not include participant data, identifying or confidential information, or unpublished results."
)


def public_submission_warning() -> None:
    """Show the standard warning before any form that submits to the GitHub repository."""
    st.warning(PUBLIC_SUBMISSION_NOTICE)


def open_review_pull_request(
    suggestion_type: str,
    title_summary: str,
    files: dict[str, str | bytes] | None = None,
    delete_paths: list[str] | None = None,
    description: str = "",
) -> str:
    """Open a pull request that maintainers must review before anything is public.

    ``files`` maps repository paths to content. Paths are restricted to the
    folders in ALLOWED_PR_FOLDERS and their file names are sanitized, so
    researcher-entered text cannot write elsewhere in the repository.
    Library recommendations (``LIBRARY_PR_FOLDERS``) go to the library's
    repository (secret ``LIBRARY_GITHUB_REPO``, default stemedplus/humeta-library),
    so the ``GITHUB_PAT`` needs access to it as well as to this repository.
    """
    try:
        if not researcher_is_signed_in():
            return "❌ Sign in (sidebar) before submitting items for review."
        if "GITHUB_PAT" not in st.secrets:
            return "❌ Missing 'GITHUB_PAT' in the app's secrets."

        def checked_path(path: str) -> str:
            folder, _, name = str(path).rpartition("/")
            folder = f"{folder}/"
            safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.basename(name)).strip("._")
            if folder not in ALLOWED_PR_FOLDERS or not safe_name:
                raise ValueError(f"Refusing to write outside the allowed folders: {path}")
            return folder + safe_name

        files = {checked_path(path): content for path, content in (files or {}).items()}
        delete_paths = [checked_path(path) for path in (delete_paths or [])]
        if not files and not delete_paths:
            return "❌ Nothing to submit."

        # Library recommendations go to the HuMeta library catalogue's repository; analysis
        # recommendations go to the portal's own repository.
        paths = [*files, *delete_paths]
        to_library = all(path.startswith(LIBRARY_PR_FOLDERS) for path in paths)
        if not to_library and any(path.startswith(LIBRARY_PR_FOLDERS) for path in paths):
            raise ValueError("A library recommendation can't be submitted with other files.")
        repo_name = (st.secrets.get("LIBRARY_GITHUB_REPO", DEFAULT_LIBRARY_REPO) if to_library
                     else st.secrets.get("GITHUB_REPO", DEFAULT_GITHUB_REPO))
        repo = Github(str(st.secrets["GITHUB_PAT"]).strip()).get_repo(str(repo_name).strip())
        base_branch = repo.default_branch
        unique_timestamp = int(time.time())
        new_branch_name = (
            f"proposal-{safe_slug(suggestion_type, 'item', 20)}-"
            f"{unique_timestamp}-{uuid.uuid4().hex[:8]}"
        )
        repo.create_git_ref(
            ref=f"refs/heads/{new_branch_name}",
            sha=repo.get_branch(base_branch).commit.sha,
        )
        commit_message = f"{suggestion_type}: {title_summary}"[:200]
        for path, content in files.items():
            repo.create_file(path=path, message=commit_message, content=content, branch=new_branch_name)
        for path in delete_paths:
            existing = repo.get_contents(path, ref=new_branch_name)
            repo.delete_file(path, f"Remove {path}", existing.sha, branch=new_branch_name)

        changed = "\n".join(f"- Add/update `{path}`" for path in files)
        removed = "\n".join(f"- Remove `{path}`" for path in delete_paths)
        pr_body = (
            "### Community submission for maintainer review\n\n"
            f"* **Type:** {suggestion_type}\n"
            f"* **Submitted by:** {researcher_display_name()} "
            f"(account ref `{researcher_reference()}`)\n\n"
            f"{description}\n\n"
            f"**Files**\n{changed}\n{removed}\n\n"
            "Before merging, check that nothing identifies participants and that the "
            "submitter's confirmations are plausible. Merged content is public and stays "
            "in git history even if later removed."
        )
        pull_request = repo.create_pull(
            title=f"[{suggestion_type}] {title_summary}"[:250],
            body=pr_body,
            head=new_branch_name,
            base=base_branch,
        )
        usage.count(usage.path("submitted", suggestion_type), event=True)
        return (
            "🎉 Submitted. A maintainer will review it before it is added to the app. "
            f"Track it here: {pull_request.html_url}"
        )
    except Exception as git_error:
        if "not accessible by personal access token" in str(git_error) or getattr(git_error, "status", None) == 403:
            try:
                where = (st.secrets.get("LIBRARY_GITHUB_REPO", DEFAULT_LIBRARY_REPO) if to_library
                         else st.secrets.get("GITHUB_REPO", DEFAULT_GITHUB_REPO))
            except Exception:  # noqa: BLE001
                where = "the repository"
            return ("❌ Could not open the pull request: the app's GitHub token can't write to "
                    f"**{where}**. Nothing was submitted. An app maintainer needs to give the token (the GITHUB_PAT "
                    f"secret) access to {where} with **Contents: Read and write** and **Pull requests: Read and "
                    "write**. Then submit again.")
        return f"❌ Could not open the pull request: {git_error}"


def _secret_flag(name: str) -> bool:
    try:
        return str(st.secrets.get(name, "")).strip().lower() in ("1", "true", "yes")
    except Exception:
        return False


def open_profile_proposal(title: str, body: str) -> str:
    """File a proposed change to the HuMeta profile as a `proposal` issue in its repository.

    Goes to the secret PROFILE_GITHUB_REPO (default stemedplus/humeta-profile), where proposals stay open
    for at least 14 days of comment. Needs sign-in, and a GITHUB_PAT with Issues: Read and write there.
    """
    try:
        if not researcher_is_signed_in():
            return "❌ Sign in (sidebar) before submitting a proposal."
        if "GITHUB_PAT" not in st.secrets:
            return "❌ Missing 'GITHUB_PAT' in the app's secrets."
        repo = Github(str(st.secrets["GITHUB_PAT"]).strip()).get_repo(
            str(st.secrets.get("PROFILE_GITHUB_REPO", DEFAULT_PROFILE_REPO)).strip()
        )
        labels = []
        try:
            labels = [repo.get_label("proposal")]
        except Exception:
            try:
                labels = [repo.create_label("proposal", "0e8a16")]
            except Exception:
                pass  # a missing label must not lose the proposal
        body = f"{body}\n\nSubmitted by {researcher_display_name()}."
        created = repo.create_issue(title=title[:250], body=body, labels=labels)
        return f"🎉 Thank you! Your proposal is open for comment: {created.html_url}"
    except Exception as git_error:
        return f"❌ Could not submit the proposal: {git_error}"


def open_feedback_issue(issue: "feedback.Issue") -> str:
    """File tester feedback as a GitHub issue. Testers need no GitHub account.

    Sign-in is optional unless the secret FEEDBACK_REQUIRES_SIGN_IN is true (for example once the app is
    public). The token needs the Issues: Read and write permission.
    """
    try:
        if _secret_flag("FEEDBACK_REQUIRES_SIGN_IN") and not researcher_is_signed_in():
            return "❌ Sign in (sidebar) to send feedback."
        if "GITHUB_PAT" not in st.secrets:
            return "❌ Feedback is not set up for this copy of the app (no GitHub token in its secrets)."
        sent = st.session_state.get("feedback_sent", 0)
        if sent >= feedback.MAX_PER_SESSION:
            return "❌ That's the limit for one session. Thank you! Reload the page to send more."
        repo = Github(str(st.secrets["GITHUB_PAT"]).strip()).get_repo(
            str(st.secrets.get("GITHUB_REPO", DEFAULT_GITHUB_REPO)).strip()
        )
        labels = []
        for name in issue.labels:
            try:
                labels.append(repo.get_label(name))
            except Exception:
                try:
                    color = feedback.label_color(name)
                    labels.append(repo.create_label(name, color))
                except Exception:
                    pass  # a missing label must not lose the feedback
        created = repo.create_issue(title=issue.title[:250], body=issue.body, labels=labels)
        st.session_state["feedback_sent"] = sent + 1
        return f"🎉 Thank you! Your feedback was sent (#{created.number})."
    except Exception as git_error:
        return f"❌ Could not send feedback: {git_error}"


#: The HuMeta page on stemedplus.org: what HuMeta is for, and how people take part
HUMETA_PAGE = "https://stemedplus.org/humeta/"

BETA_NOTICE = (
    "🧪 **Beta: an early release.** HuMeta is being built with researchers, so some parts are rough and will change. "
    f"New here? [Read what HuMeta is for and how you can help shape it]({HUMETA_PAGE}). "
    "Your work stays with you: the portal keeps no database, and a dataset you upload is held only for your browser "
    "session. Something confusing, broken, or missing for your field? Use **Send feedback about this page** at the "
    "bottom of any page, or **Suggest an idea for HuMeta** in the sidebar. No GitHub account needed."
)


# Streamlit slides a closed sidebar off the screen but leaves its buttons and links in the keyboard's Tab order, so
# on a phone or narrow window Tab walks through ~20 controls nobody can see (#161). Hiding the closed sidebar takes
# them out of the Tab order; the short delay lets the closing slide finish first. Opening the sidebar is unchanged.
CLOSED_SIDEBAR_CSS = (
    "<style>"
    # Streamlit 1.69 marks the closed sidebar data-collapsed="true"; some versions use aria-expanded="false" instead.
    # Everything inside too: some Streamlit elements (help icons, footer links) set their own visibility.
    'section[data-testid="stSidebar"]:is([data-collapsed="true"],[aria-expanded="false"]),'
    'section[data-testid="stSidebar"]:is([data-collapsed="true"],[aria-expanded="false"]) *'
    "{visibility:hidden !important;transition:visibility 0s linear .3s !important;}"
    'section[data-testid="stSidebar"]:is([data-collapsed="false"],[aria-expanded="true"]){visibility:visible;}'
    "</style>"
)


def hide_closed_sidebar() -> None:
    """Keep the closed sidebar out of the keyboard's Tab order (call once per page run)."""
    st.html(CLOSED_SIDEBAR_CSS)


# Streamlit fades the whole caption container with opacity: 0.6, dropping caption text, links, and inline badges
# (e.g. :orange-badge[Beta] in the module bar) below WCAG 2.2 AA 4.5:1 (#150). Keep container opacity at 1 and
# soften only caption text via color-mix so links and badges keep full contrast in light and dark themes.
CAPTION_CONTRAST_CSS = (
    "<style>"
    '[data-testid="stCaptionContainer"]{opacity:1 !important;}'
    '[data-testid="stCaptionContainer"] :is(p,li):not(li *){color:color-mix(in srgb,currentColor 75%,transparent);}'
    "</style>"
)


def improve_caption_contrast() -> None:
    """Keep captions, links, and inline badges at WCAG 2.2 AA contrast (call once per page run)."""
    st.html(CAPTION_CONTRAST_CSS)


def render_beta_banner() -> None:
    """The beta notice at the top of every page, until the visitor dismisses it for this session."""
    if st.session_state.get("beta_banner_dismissed"):
        return
    # A warm amber box with a thick left stripe: see-through, so it reads in light and dark themes alike.
    st.html("<style>.st-key-beta_banner{background:rgba(255,183,0,.16);border:1px solid rgba(214,140,0,.55);"
            "border-left:8px solid #d68c00;border-radius:.75rem;padding:1rem 1.25rem 1rem 1.25rem;}"
            ".st-key-beta_banner p{font-size:1.05rem;}</style>")
    with st.container(key="beta_banner"):
        st.markdown(BETA_NOTICE)
        # Under the text, so the button keeps its full label on every screen width
        if st.button("Got it", key="beta_banner_dismiss", help="Hide this notice for the rest of your visit"):
            st.session_state["beta_banner_dismissed"] = True
            st.rerun()


NO_CODING_ISSUES = {  # the "no coding needed" label in each repository
    "HuMeta": "https://github.com/stemedplus/HuMeta/issues?q=is%3Aopen+label%3A%22no+coding+needed%22",
    "HuMeta library catalogue": "https://github.com/stemedplus/humeta-library/issues?q=is%3Aopen+label%3A%22no+coding+needed%22",
}


def render_help_box() -> None:
    """In the sidebar, near the top: small ways to help that need no code, most with no GitHub account. Open when the
    visitor came from a link ending in ?help (for emails and the STEMEd+ website)."""
    opened = "help" in st.query_params
    if opened and not st.session_state.get("_help_counted"):
        st.session_state["_help_counted"] = True
        usage.count(usage.path("link", "help"), event=True)
    # A warm, tinted box so it reads as an invitation, not a fold-out among the module buttons (see-through colours,
    # for light and dark themes alike)
    st.html("<style>.st-key-help_box details{background:rgba(255,183,0,.14);border:1px solid rgba(214,140,0,.55);"
            "border-radius:.6rem;} .st-key-help_box summary p{font-weight:700;font-size:1rem;}"
            ".st-key-help_box summary:hover{background:rgba(255,183,0,.22);}</style>")
    with st.container(key="help_box"), st.expander("🙋 Help shape HuMeta: 10 minutes, no coding", expanded=opened):
        st.caption("For STEMEd+ members, and any education, social science, or arts & humanities researcher.")
        st.markdown("**Right here, no GitHub account needed**")
        st.button("🍦 Try the example, then tell us one confusing thing", key="help_example", on_click=navigate_to_module,
                  args=("1. Describe Your Study",), use_container_width=True)
        st.button("📚 Upload your data: HuMeta writes its metadata", key="help_m7", on_click=navigate_to_module,
                  args=("7. Describe Existing Data",), use_container_width=True)
        st.button("💡 Recommend a theory or survey your field uses", key="help_suggest", on_click=navigate_to_module,
                  args=("2. Theory and Measures",), use_container_width=True)
        st.caption("Tell us what you found with **Send feedback about this page**, at the bottom of any page. The "
                   "recommendation form is Module 2's **Suggest to the library** tab.")
        st.markdown("**With a free GitHub account, to comment**")
        st.markdown("- [Check one theory in your field](https://github.com/stemedplus/humeta-library/issues/28)\n"
                    "- [Check one fact against a paper](https://github.com/stemedplus/humeta-library/issues/29)\n"
                    "- [Improve the questions for education studies](https://github.com/stemedplus/HuMeta/issues/135)\n"
                    "- [Spot one design problem on a page](https://github.com/stemedplus/HuMeta/issues/138)\n"
                    f"- [Answer another user's question]({community.unanswered_url()})")
        st.markdown("All tasks: [HuMeta](" + NO_CODING_ISSUES["HuMeta"] + ") · [HuMeta library catalogue]("
                    + NO_CODING_ISSUES["HuMeta library catalogue"] + "). Everyone who helps is credited, if they like, on the "
                    "[Contributors page](https://stemedplus.github.io/humeta-library/contributors/).")


def render_ask_community(page: str) -> None:
    """Above the feedback box: ask other HuMeta users for help with this page, or look at questions already answered."""
    st.markdown("---")
    st.markdown(f"**Stuck?** [Ask other HuMeta users]({community.ask_url(page)}) · "
                f"[See answered questions about this page]({community.answered_url(page)})")
    st.caption("Researchers, students, and contributors answer each other in HuMeta's Discussions on GitHub. Anyone "
               "can read them; asking needs a free GitHub account. Discussions are public, so leave out participant "
               "data and unpublished study details.")


def render_module_bar() -> None:
    """The top of every module: the portal's name and a one-line beta note, in place of the full title and notice
    (those are on the About page)."""
    st.caption("🔬 **HuMeta Portal** · :orange-badge[Beta] Rough edges expected: tell us with **Send feedback about "
               "this page** at the bottom.")


def render_credit_fields(key: str, *, for_feedback: bool = False) -> dict:
    """'Credit me' fields for a contribution form: name, optional ORCID iD, and listing (on by default).

    Call inside the form. Returns the credit to keep with the contribution (see oem.credit)."""
    st.markdown("**Credit for your contribution**")
    label = ("If this leads to a fix, list me on the HuMeta Contributors page" if for_feedback
             else "List me on the HuMeta Contributors page")
    listed = st.checkbox(label, value=True, key=f"{key}_credit_listed", help=credit.LISTING_NOTE)
    c1, c2 = st.columns(2)
    default = researcher_display_name() if researcher_is_signed_in() else ""
    name = c1.text_input("Name to show", value=default, key=f"{key}_credit_name", max_chars=credit.MAX_NAME)
    orcid = c2.text_input("ORCID iD (optional)", value=researcher_orcid(), key=f"{key}_credit_orcid",
                          placeholder="0000-0000-0000-0000",
                          help="Links your name to your ORCID record.")
    st.caption(credit.LISTING_NOTE + f" Untick the box to stay unlisted. [See the Contributors page]({credit.CONTRIBUTORS_URL}).")
    return credit.credit_record(name, orcid, listed)


def render_stemedplus_profile_prompt(context: str = "") -> None:
    """Invite the researcher to join STEMEd+ Commons and fill in a profile with the Profile Helper.

    context: one sentence on why it helps at this point (for example, after a deposit)."""
    from oem import datasets as D  # local: keeps this module's imports light
    with st.container(border=True):
        st.markdown("👤 **Set up your STEMEd+ profile**")
        st.caption((context + " " if context else "")
                   + "A STEMEd+ Commons profile shows colleagues who you are and what you work on. The Profile Helper "
                   "fills it in from your CV in a few minutes and finds your deposits in the STEMEd+ Commons Library "
                   "to add; your CV is read in your browser and never uploaded. Joining is free.")
        c1, c2 = st.columns(2)
        c1.link_button("Fill in my profile from my CV", D.PROFILE_HELPER_URL, use_container_width=True)
        c2.link_button("Join STEMEd+ Commons", D.STEMEDPLUS_JOIN_URL, use_container_width=True)


def render_feedback_box(page: str, *, title: str = "💬 Send feedback about this page", divider: bool = True,
                        kind: str | None = None) -> None:
    """'Send feedback about this page': a short form that files a GitHub issue for the tester.

    The sidebar uses it with page=feedback.OVERALL for ideas about HuMeta as a whole."""
    if divider:
        st.markdown("---")
        st.markdown(
            "**Anything confusing, broken, or missing?** Tell us in 30 seconds below. Small things count: a confusing "
            "word, an unclear step, something that looks odd on your phone. If your feedback leads to a fix, we'll "
            "credit you on the [Contributors page](https://stemedplus.github.io/humeta-library/contributors/), if you'd like."
        )
    with st.expander(title, expanded=False):
        st.caption(
            "Tell us what is confusing, broken, missing for your field, or working well. No GitHub account is "
            "needed. Your message goes to the project's issue list on GitHub, where people who can view the "
            "repository can read it. Do not include participant data or anything confidential."
        )
        if _secret_flag("FEEDBACK_REQUIRES_SIGN_IN") and not researcher_is_signed_in():
            st.info("Please sign in first (sidebar) to send feedback.")
        with st.form(key=f"feedback_form_{safe_slug(page, 'page', 40)}", clear_on_submit=True):
            kind = st.radio("What kind of feedback?", list(feedback.KINDS), format_func=lambda k: feedback.KINDS[k][0],
                            index=list(feedback.KINDS).index(kind) if kind in feedback.KINDS else None,
                            key=f"feedback_kind_{page}")
            message = st.text_area("Your feedback", key=f"feedback_text_{page}", height=140,
                                   placeholder="What were you trying to do, and what happened? Suggestions welcome.")
            field = st.text_input("Your field (optional)", key=f"feedback_field_{page}",
                                  placeholder="e.g., sociology, art history, science education")
            given = render_credit_fields(f"feedback_{safe_slug(page, 'page', 40)}", for_feedback=True)
            name = None if researcher_is_signed_in() else given.get("name")
            sent = st.form_submit_button("Send feedback", type="primary")
        if sent:
            try:
                problems = credit.credit_problems(given)
                if problems:
                    raise ValueError(" ".join(problems))
                issue = feedback.build_issue(kind, page, message, name=name, field=field, credit=given,
                                             signed_in_as=researcher_display_name() if researcher_is_signed_in() else None)
            except ValueError as problem:
                st.error(str(problem))
                return
            result = open_feedback_issue(issue)
            (st.success if result.startswith("🎉") else st.error)(result)


def navigate_to_module(module: str) -> None:
    st.session_state["app_mode"] = module


def scroll_to_top_on_new_module(module: str) -> None:
    """Open each module at its top: Streamlit otherwise keeps the scroll position of the page you came from."""
    if st.session_state.get("_shown_module") == module:
        return
    st.session_state["_shown_module"] = module
    scroll_to_top()


def scroll_to_top(anchor: str = "") -> None:
    """Scroll the app's main area to the top now (after a new module appears), or, with ``anchor`` (a CSS selector),
    to that element (a module's progress bar, after a new step appears)."""
    st.session_state["_scroll_nonce"] = st.session_state.get("_scroll_nonce", 0) + 1
    # Runs in a hidden frame; scrolls the app's main area (the selectors cover recent Streamlit versions), and
    # repeats briefly while the new module finishes drawing. st.iframe is the supported replacement for the
    # deprecated components html helper; its HTML runs with same-origin access, so window.parent is the app
    # page. The nonce changes the frame's HTML on every call, so the script runs again on each navigation.
    st.iframe(
        "<script>/* " + str(st.session_state["_scroll_nonce"]) + " */\n"
        "function up() {\n"
        "  const d = window.parent.document;\n"
        "  for (const s of ['[data-testid=\"stMain\"]', 'section.main', '[data-testid=\"stAppViewContainer\"]',\n"
        "                   '[data-testid=\"stAppScrollToBottomContainer\"]']) {\n"
        "    const el = d.querySelector(s); if (el) el.scrollTop = 0;\n"
        "  }\n"
        "  if (d.scrollingElement) d.scrollingElement.scrollTop = 0;\n"
        "  window.parent.scrollTo(0, 0);\n"
        "}\n"
        + ("function up() { const el = window.parent.document.querySelector(" + json.dumps(anchor) + ");\n"
           "  if (el) el.scrollIntoView({block: 'start'}); }\n" if anchor else "")
        + "up(); [100, 300, 700].forEach(t => setTimeout(up, t));\n"
        "</script>",
        height=1,
        tab_index=-1,
    )


def render_value_card(
    card: tuple[str, str, str, str, list[str]],
    show_open_button: bool = False,
) -> None:
    module_title, solution_title, description, module, actions = card
    with st.container(border=True):
        card_label, card_content = st.columns([1.4, 3.6], vertical_alignment="center")
        with card_label:
            st.markdown(f"#### {module_title}")
        with card_content:
            st.markdown(f"**{solution_title}**")
            st.markdown(description)
            st.markdown("**What you'll do in this module:**")
            st.markdown("\n".join(f"- {action}" for action in actions))
            if show_open_button:
                st.button(
                    f"Open {module_title}",
                    key=f"open_{module.replace(' ', '_').replace('.', '')}",
                    on_click=navigate_to_module,
                    args=(module,),
                    type="primary"
                )
