"""The maintainer digest's choices: who is waiting for a reply, and how assignments are dated."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "maintainer_digest", Path(__file__).resolve().parents[1] / "scripts" / "maintainer_digest.py"
)
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)


def c(assoc, body="hi", kind="User", login="someone"):
    return {"author_association": assoc, "body": body, "user": {"type": kind, "login": login},
            "created_at": "2026-12-22T21:23:00Z"}


def test_outsider_last_is_waiting():
    assert md.waiting_reply([c("OWNER"), c("NONE", login="new")])["user"]["login"] == "new"


def test_answered_by_team_is_not_waiting():
    assert md.waiting_reply([c("NONE"), c("OWNER")]) is None
    assert md.waiting_reply([c("NONE"), c("COLLABORATOR")]) is None


def test_bots_are_ignored():
    assert md.waiting_reply([c("NONE", login="new"), c("NONE", kind="Bot")])["user"]["login"] == "new"
    assert md.waiting_reply([c("NONE", kind="Bot")]) is None


def test_asks_to_work_is_recognised():
    assert md.ASKS_TO_WORK.search("Please assign this to me")
    assert md.ASKS_TO_WORK.search("I would like to work on this as a first time contributor")
    assert not md.ASKS_TO_WORK.search("The button is hard to see on my phone")


def test_last_assigned_uses_latest():
    ev = [{"event": "assigned", "created_at": "2026-12-01T00:00:00Z"},
          {"event": "labeled", "created_at": "2026-12-20T00:00:00Z"},
          {"event": "assigned", "created_at": "2026-12-10T00:00:00Z"}]
    assert md.last_assigned(ev) == "2026-12-10T00:00:00Z"
    assert md.last_assigned([]) is None


def test_render_never_pings_contributors():
    body = md.render(
        [{"number": 141, "title": "Fix", "author": "ShashankS1011", "days": 1, "status": "not reviewed yet"}],
        [{"number": 124, "title": "Docs", "author": "newperson", "days": 2, "asks": True}],
        [{"number": 125, "title": "Old", "assignees": ["slowperson"], "days": 15, "has_pr": False}],
        "JLib271",
    )
    assert body.startswith("@JLib271")
    assert body.count("@") == 1
    assert "asked to work on it" in body and "no pull request yet" in body
