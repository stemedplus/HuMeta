"""Self-assignment rules (scripts/self_assign.py), as in CONTRIBUTING.md "Picking up an issue"."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("self_assign", Path(__file__).resolve().parents[1] / "scripts" / "self_assign.py")
sa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sa)


def take(**kw):
    args = dict(login="newcomer", team=False, issue_open=True, labels=["good first issue"], assignees=[], held=[], merged_prs=0)
    args.update(kw)
    return sa.decide(kw.pop("command", "take"), **{k: v for k, v in args.items() if k != "command"})


def test_commands_are_recognised_only_at_the_start():
    assert sa.command_in("/take") == "take"
    assert sa.command_in("  /TAKE please") == "take"
    assert sa.command_in("/drop") == "drop"
    assert sa.command_in("I'd like to /take this") == ""
    assert sa.command_in("/taken") == ""


def test_a_newcomer_takes_a_free_starter_issue():
    r = take()
    assert r["action"] == "assign"
    assert "It's yours" in r["reply"] and "/drop" in r["reply"]


def test_help_wanted_counts_too():
    assert take(labels=["help wanted", "page: module 5"])["action"] == "assign"


def test_one_at_a_time_until_a_first_merge():
    r = take(held=[156])
    assert r["action"] == "none"
    assert "#156" in r["reply"] and "one issue at a time" in r["reply"]


def test_up_to_three_after_a_merged_pull_request():
    assert take(held=[156], merged_prs=1)["action"] == "assign"
    assert take(held=[156, 157], merged_prs=2)["action"] == "assign"
    r = take(held=[155, 156, 157], merged_prs=2)
    assert r["action"] == "none" and "up to 3" in r["reply"]


def test_the_team_is_not_limited():
    assert take(team=True, held=[1, 2, 3, 4])["action"] == "assign"


def test_someone_else_already_has_it():
    r = take(assignees=["ShashankS1011"])
    assert r["action"] == "none" and "ShashankS1011" in r["reply"]
    assert "@" not in r["reply"], "replies name people without pinging them"


def test_already_yours():
    assert "already yours" in take(assignees=["newcomer"])["reply"]


def test_no_coding_issues_are_not_assigned():
    r = take(labels=["no coding needed", "good first issue"])
    assert r["action"] == "none" and "reply here with your answer" in r["reply"]


def test_other_issues_are_not_open_for_self_assignment():
    r = take(labels=["accessibility"])
    assert r["action"] == "none" and "isn't open for self-assignment" in r["reply"]


def test_closed_issues_cannot_be_taken():
    assert take(issue_open=False)["action"] == "none"


def test_drop():
    assert sa.decide("drop", login="newcomer", team=False, issue_open=True, labels=[], assignees=["newcomer"], held=[],
                     merged_prs=0)["action"] == "unassign"
    assert sa.decide("drop", login="newcomer", team=False, issue_open=True, labels=[], assignees=[], held=[],
                     merged_prs=0)["action"] == "none"


def test_limits():
    assert sa.limit_for(0, False) == 1
    assert sa.limit_for(1, False) == 3
    assert sa.limit_for(0, True) is None
