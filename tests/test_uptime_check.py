# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The portal uptime check: retries, and the issue it opens and closes."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import uptime_check as U  # noqa: E402


def test_a_brief_failure_is_tried_again():
    answers = iter([(False, "HTTP 503"), (True, "ok")])
    slept = []
    up, results = U.check(once=lambda url: next(answers), sleep=slept.append)
    assert up and results == ["HTTP 503", "ok"] and slept == [U.PAUSE]


def test_three_failures_mean_down():
    up, results = U.check(once=lambda url: (False, "URLError: timed out"), sleep=lambda s: None)
    assert not up and len(results) == U.TRIES


class FakeGitHub:
    def __init__(self, issues=()):
        self.issues = list(issues)
        self.calls = []

    def __call__(self, path, method, body):
        self.calls.append((method, path))
        if method == "GET":
            return self.issues
        if path == "/issues":
            self.created = body
            return {"number": 9}
        return {}


def test_down_opens_one_issue_then_comments():
    gh = FakeGitHub()
    assert U.report(False, ["HTTP 502"] * 3, gh, "JLib271", "2027-01-01 00:23 UTC") == "down; opened #9"
    assert gh.created["labels"] == [U.LABEL] and "@JLib271" in gh.created["body"] and U.MARKER in gh.created["body"]
    gh = FakeGitHub([{"number": 9, "body": U.MARKER}])
    assert U.report(False, ["HTTP 502"], gh, "JLib271", "now") == "down; commented on #9"
    assert ("POST", "/issues/9/comments") in gh.calls and ("POST", "/issues") not in gh.calls


def test_up_closes_the_issue_or_does_nothing():
    gh = FakeGitHub([{"number": 9, "body": U.MARKER}])
    assert U.report(True, ["ok"], gh, "JLib271", "now") == "up; closed #9"
    assert ("PATCH", "/issues/9") in gh.calls
    gh = FakeGitHub()
    assert U.report(True, ["ok"], gh, "JLib271", "now") == "up" and gh.calls == [("GET", gh.calls[0][1])]


def test_other_issues_with_the_label_are_left_alone():
    gh = FakeGitHub([{"number": 3, "body": "someone else's report"}])
    assert U.report(True, ["ok"], gh, "JLib271", "now") == "up"
