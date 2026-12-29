# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""App settings with no Streamlit dependency: file locations and file formats.

Study metadata vocabularies live in the HuMeta profile
(standard/humeta/vocabularies.json); theories and lenses for Module 2 live in
library/frameworks.json (a snapshot of the HuMeta library catalogue)."""

from __future__ import annotations

from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
PUBLISHED_DIR = APP_DIR / "published"
PUBLISHED_SUMMARIES_DIR = PUBLISHED_DIR / "study_summaries"
DEFAULT_GITHUB_REPO = "stemedplus/HuMeta"
#: The HuMeta library catalogue's repository: recommendations (suggestions/) go there
DEFAULT_LIBRARY_REPO = "stemedplus/humeta-library"
#: The HuMeta profile's repository: proposed changes to the standard go there as issues
DEFAULT_PROFILE_REPO = "stemedplus/humeta-profile"
#: The HuMeta library catalogue website, built by humeta-library's scripts/build_site.py
LIBRARY_SITE_URL = "https://stemedplus.github.io/humeta-library/"
#: The deployed HuMeta Portal (Streamlit) app; the Library website links to it
PORTAL_URL = "https://humeta.streamlit.app/"


def library_page_url(kind: str, record_id: str) -> str:
    """Address of a record's page on the Library website (kind: instruments, frameworks or constructs)."""
    return f"{LIBRARY_SITE_URL}{kind}/{record_id.replace('_', '-')}/"
PROJECT_FILE_FORMAT = "humeta-project"
#: earlier project-file format names that still load
LEGACY_PROJECT_FILE_FORMATS = ("openedmetadata-project",)

