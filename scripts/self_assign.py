"""Self-assignment: comment /take on an issue to assign it to yourself, or /drop to give it back.

Follows "Picking up an issue" in CONTRIBUTING.md:
* only open issues labelled `good first issue` or `help wanted`, not already assigned to someone else;
* `no coding needed` issues aren't assigned (anyone can answer them);
* until your first pull request is merged here you hold one issue at a time, then up to three;
* maintainers (owners, members, collaborators) aren't limited.
Maintainers can always assign or unassign by hand.

Run by .github/workflows/self-assign.yml on new issue comments, with the workflow's own GITHUB_TOKEN (no stored
secrets). The rules are in decide(), which has no network access, so tests/test_self_assign.py can check them.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request

API = "https://api.github.com"
TEAM = {"OWNER", "MEMBER", "COLLABORATOR"}
OPEN_LABELS = {"good first issue", "help wanted"}
NO_CODING = "no coding needed"
COMMAND = re.compile(r"^\s*/(take|drop)\b", re.I)
GUIDE = "https://github.com/stemedplus/HuMeta/blob/main/CONTRIBUTING.md#picking-up-an-issue"
STARTERS = "https://github.com/stemedplus/HuMeta/issues?q=is%3Aopen+no%3Aassignee+label%3A%22good+first+issue%22"


def command_in(body: str) -> str:
    """'take', 'drop', or '' when the comment doesn't start with a command."""
    m = COMMAND.match(body or "")
    return m.group(1).lower() if m else ""


def limit_for(merged_prs: int, team: bool) -> int | None:
    """How many issues someone may hold at once: 1 until a first merged pull request here, then 3; no limit for the team."""
    if team:
        return None
    return 3 if merged_prs >= 1 else 1


def decide(command: str, *, login: str, team: bool, issue_open: bool, labels: list, assignees: list,
           held: list, merged_prs: int) -> dict:
    """What to do: {"action": "assign" | "unassign" | "none", "reply": text}.

    held: the numbers of other open issues this person is already assigned to in this repository.
    """
    labels = {lb.lower() for lb in labels}
    mine = login in assignees
    if command == "drop":
        if not mine:
            return {"action": "none", "reply": f"`{login}`, you're not assigned to this issue, so there's nothing to drop."}
        return {"action": "unassign", "reply": f"Thanks, `{login}`: you're no longer assigned, and this issue is open for "
                f"someone else. You're welcome to pick up another one ([starter issues]({STARTERS}))."}
    if not issue_open:
        return {"action": "none", "reply": "This issue is closed, so it can't be taken. "
                f"Have a look at the [open starter issues]({STARTERS})."}
    if mine:
        return {"action": "none", "reply": f"`{login}`, this issue is already yours. Have fun!"}
    if NO_CODING in labels:
        return {"action": "none", "reply": f"Thanks, `{login}`! `no coding needed` issues aren't assigned: anyone can "
                "help, and more than one answer is useful. Just reply here with your answer."}
    if not (labels & OPEN_LABELS):
        return {"action": "none", "reply": f"Thanks for offering, `{login}`! This issue isn't open for self-assignment "
                "(only `good first issue` and `help wanted` issues are). A maintainer will reply here; meanwhile, "
                f"the [open starter issues]({STARTERS}) are ready to pick up."}
    if assignees:
        return {"action": "none", "reply": f"Thanks, `{login}`! `{', '.join(assignees)}` is already working on this one. "
                f"The [open starter issues]({STARTERS}) are free to take."}
    cap = limit_for(merged_prs, team)
    if cap is not None and len(held) >= cap:
        listed = ", ".join(f"#{n}" for n in held)
        why = ("New contributors hold one issue at a time until their first pull request is merged here"
               if cap == 1 else f"Contributors hold up to {cap} issues at a time")
        return {"action": "none", "reply": f"Thanks, `{login}`! You're already assigned to {listed}. {why} "
                f"([how assignment works]({GUIDE})). Finish that one, or comment `/drop` on it, then come back and `/take` this."}
    return {"action": "assign", "reply": f"It's yours, `{login}`! A few things to know:\n"
            "- A draft pull request early is welcome if you'd like feedback. Put `Closes #<this issue's number>` in its description.\n"
            "- If there's no progress (a draft pull request or a short update) in 14 days, a maintainer will check in.\n"
            "- Changed your mind? Comment `/drop` and it goes back to the pool.\n\n"
            f"Setup is in **For developers** in the README, and the rules are in [CONTRIBUTING.md]({GUIDE})."}


# ---------- talking to GitHub ----------

def api(path: str, method: str = "GET", body: dict | None = None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                                          "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or "null")


def search_count(query: str) -> list:
    return api("/search/issues?per_page=50&q=" + urllib.parse.quote(query)).get("items", [])


def main() -> int:
    event = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf8"))
    comment, issue, repo = event["comment"], event["issue"], event["repository"]["full_name"]
    command = command_in(comment.get("body", ""))
    if not command or issue.get("pull_request") or comment["user"].get("type") == "Bot":
        return 0
    login = comment["user"]["login"]
    number = issue["number"]
    held = [i["number"] for i in search_count(f"repo:{repo} is:issue is:open assignee:{login}") if i["number"] != number]
    merged = len(search_count(f"repo:{repo} is:pr is:merged author:{login}"))
    result = decide(command, login=login, team=comment.get("author_association") in TEAM,
                    issue_open=issue.get("state") == "open", labels=[lb["name"] for lb in issue.get("labels", [])],
                    assignees=[a["login"] for a in issue.get("assignees", [])], held=held, merged_prs=merged)
    if result["action"] == "assign":
        api(f"/repos/{repo}/issues/{number}/assignees", "POST", {"assignees": [login]})
    elif result["action"] == "unassign":
        api(f"/repos/{repo}/issues/{number}/assignees", "DELETE", {"assignees": [login]})
    api(f"/repos/{repo}/issues/{number}/comments", "POST", {"body": result["reply"]})
    print(result["action"], login, number)
    return 0


if __name__ == "__main__":
    sys.exit(main())
