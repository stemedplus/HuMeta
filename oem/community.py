# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Peer help: links from each page of the portal to the Q&A category of HuMeta's GitHub Discussions.

Users and contributors answer each other's questions there. A question asked from a page starts with that page's
tag in its title (for example "[Module 5] "), so others can find answered questions about the same module.
Reading needs no account; asking or answering needs a free GitHub account.

Nothing here imports Streamlit.
"""
from __future__ import annotations

import re
from urllib.parse import urlencode

from oem.vocab import DEFAULT_GITHUB_REPO

#: Slug of the Discussions category for questions. It must match .github/DISCUSSION_TEMPLATE/q-a.yml.
QA_CATEGORY = "q-a"


def discussions_url(repo: str = DEFAULT_GITHUB_REPO) -> str:
    return f"https://github.com/{repo}/discussions"


def page_tag(page: str) -> str:
    """The tag that starts a question's title: '[Module 5]' for '5. Descriptive & Scale Analytics', else '[Portal]'."""
    match = re.match(r"\s*(\d+)\.", page or "")
    return f"[Module {match.group(1)}]" if match else "[Portal]"


def ask_url(page: str, repo: str = DEFAULT_GITHUB_REPO) -> str:
    """A new question in the Q&A category, its title already tagged with the page it was asked from."""
    return f"{discussions_url(repo)}/new?" + urlencode({"category": QA_CATEGORY, "title": page_tag(page) + " "})


def answered_url(page: str, repo: str = DEFAULT_GITHUB_REPO) -> str:
    """Answered questions about this page (by its title tag), so people can look before they ask."""
    query = f'is:answered in:title "{page_tag(page)}"'
    return f"{discussions_url(repo)}/categories/{QA_CATEGORY}?" + urlencode({"discussions_q": query})


def unanswered_url(repo: str = DEFAULT_GITHUB_REPO) -> str:
    """Questions still waiting for an answer: where anyone can help another user."""
    return f"{discussions_url(repo)}/categories/{QA_CATEGORY}?" + urlencode({"discussions_q": "is:unanswered"})
