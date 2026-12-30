from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yaml

from oem import community as C

ROOT = Path(__file__).resolve().parent.parent


def test_page_tag():
    assert C.page_tag("5. Descriptive & Scale Analytics") == "[Module 5]"
    assert C.page_tag("About this app") == "[Portal]"
    assert C.page_tag("") == "[Portal]"


def test_ask_url_opens_a_tagged_question_in_the_qa_category():
    url = urlparse(C.ask_url("2. Theory and Measures"))
    assert url.path == "/stemedplus/HuMeta/discussions/new"
    assert parse_qs(url.query) == {"category": ["q-a"], "title": ["[Module 2] "]}


def test_answered_and_unanswered_urls():
    url = urlparse(C.answered_url("7. Describe Existing Data"))
    assert url.path == "/stemedplus/HuMeta/discussions/categories/q-a"
    assert parse_qs(url.query)["discussions_q"] == ['is:answered in:title "[Module 7]"']
    assert parse_qs(urlparse(C.unanswered_url()).query)["discussions_q"] == ["is:unanswered"]


def test_question_form_matches_the_category_and_requires_the_privacy_tick():
    form = yaml.safe_load((ROOT / ".github" / "DISCUSSION_TEMPLATE" / f"{C.QA_CATEGORY}.yml").read_text())
    privacy = next(field for field in form["body"] if field.get("id") == "privacy")
    assert all(option["required"] for option in privacy["attributes"]["options"])
    where = next(field for field in form["body"] if field.get("id") == "where")
    assert sum(option.startswith("Module ") for option in where["attributes"]["options"]) == 7
