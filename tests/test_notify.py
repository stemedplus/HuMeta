# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Email updates: the address is encrypted for GitHub, and the workflow emails only when due."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from oem import feedback, notify

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("notify_submitter", ROOT / "scripts" / "notify_submitter.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


@pytest.fixture(scope="module")
def keys():
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                           serialization.NoEncryption()).decode()
    pub = k.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return pub, priv


def test_built_in_key_is_usable():
    assert notify.available()


def test_address_round_trips_and_never_appears(keys):
    pub, priv = keys
    token = notify.encrypt("ana@example.edu", pub)
    assert "ana@example.edu" not in token
    body = "Some recommendation" + notify.marker(token)
    assert notify.find_token(body) == token
    assert S.decrypt(S.MARKER.search(body).group(1), priv) == "ana@example.edu"


def test_bad_or_missing_addresses():
    assert notify.email_problems("") == []
    assert notify.email_problems("not an address")
    assert notify.encrypt("") == "" and notify.marker("") == ""
    with pytest.raises(ValueError):
        notify.encrypt("nope@")


def test_feedback_issue_carries_only_the_token(keys):
    token = notify.encrypt("ana@example.edu", keys[0])
    issue = feedback.build_issue("idea", feedback.OVERALL, "A longer idea about the whole app design.", notify_token=token)
    assert "ana@example.edu" not in issue.body and notify.find_token(issue.body) == token
    assert "page: overall" in issue.labels and "asked for email updates" in issue.body
    assert "humeta-notify" not in feedback.build_issue("design", "1. Describe Your Study", "Wording on this page is long.").body


def _no_api(monkeypatch, comments=(), state="open"):
    monkeypatch.setattr(S, "WAIT_BEFORE_COMMENT_MAIL", 0)
    monkeypatch.setattr(S, "api", lambda path: list(comments) if path.endswith("comments?per_page=100") else {"state": state})


def test_decisions(monkeypatch):
    _no_api(monkeypatch, comments=[{"author_association": "OWNER", "user": {"type": "User"}, "body": "Thanks, added."}])
    pr = {"number": 3, "title": "Instrument recommendation: GCI", "html_url": "u", "merged": True,
          "body": 'x <!-- humeta-credit {"name": "Ana"} -->'}
    _, subject, text = S.compose("pull_request_target", {"action": "closed", "pull_request": pr})
    assert "accepted" in subject and "Thanks, added." in text and "Contributors page" in text
    _, subject, text = S.compose("pull_request_target", {"action": "closed", "pull_request": dict(pr, merged=False, body="x")})
    assert "reviewed" in subject and "not be added" in text and "Contributors" not in text
    issue = {"number": 4, "title": "[Module 2] idea", "html_url": "u", "state_reason": "not_planned", "body": ""}
    _, subject, _ = S.compose("issues", {"action": "closed", "issue": issue})
    assert subject == "Your HuMeta feedback was reviewed"
    _, subject, _ = S.compose("issues", {"action": "closed", "issue": dict(issue, state_reason="completed")})
    assert "led to a change" in subject


def test_questions_only_from_maintainers_on_open_items(monkeypatch):
    _no_api(monkeypatch)
    item = {"number": 5, "title": "[Overall] idea", "html_url": "u", "state": "open", "body": ""}
    ask = {"action": "created", "issue": item, "comment": {"body": "Which page?", "user": {"type": "User"},
                                                          "author_association": "MEMBER"}}
    _, subject, text = S.compose("issue_comment", ask)
    assert subject == "A question about your HuMeta feedback" and "Which page?" in text and "reply to this email" in text
    stranger = json.loads(json.dumps(ask))
    stranger["comment"]["author_association"] = "NONE"
    assert S.compose("issue_comment", stranger) is None
    bot = json.loads(json.dumps(ask))
    bot["comment"]["user"]["type"] = "Bot"
    assert S.compose("issue_comment", bot) is None
    _no_api(monkeypatch, state="closed")  # closed while waiting: the decision email carries the note
    assert S.compose("issue_comment", ask) is None


def test_does_nothing_without_setup(monkeypatch, tmp_path, capsys):
    for name in ("NOTIFY_PRIVATE_KEY", "SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "MAIL_FROM"):
        monkeypatch.delenv(name, raising=False)
    assert S.main() == 0 and "not set up" in capsys.readouterr().out
