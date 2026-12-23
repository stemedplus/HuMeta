"""Twice-weekly maintainer digest for HuMeta.

Opens a "Maintainer digest" issue that mentions the maintainer, so GitHub emails it to them, listing:

* open pull requests, oldest first, with whether anyone has reviewed them yet;
* issues where someone outside the team has asked something (often to be assigned) and no maintainer
  has answered;
* assigned issues that are 14 or more days old: time to check in (CONTRIBUTING.md, "Picking up an issue").

The previous digest is closed when a new one opens. Nothing is posted when nothing is waiting.
Contributors are named without "@", so the digest never pings them. Uses only the workflow's own
GITHUB_TOKEN: no stored secrets.

Run by .github/workflows/maintainer-digest.yml. Locally: GITHUB_TOKEN=... python scripts/maintainer_digest.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

API = "https://api.github.com"
TEAM = {"OWNER", "MEMBER", "COLLABORATOR"}
LABEL = "maintainer digest"
CHECK_IN_DAYS = 14
ASKS_TO_WORK = re.compile(
    r"\b(assign|work on|take (this|it|on)|pick (this|it) up|claim|i('d| would) (like|love|be glad) to)\b", re.I
)


def api(path: str, method: str = "GET", body: dict | None = None):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or "null")


def days_since(stamp: str, now: datetime) -> int:
    return (now - datetime.fromisoformat(stamp.replace("Z", "+00:00"))).days


def ago(days: int) -> str:
    return "today" if days == 0 else "1 day ago" if days == 1 else f"{days} days ago"


# --- deciding what goes in (pure functions, tested in tests/test_maintainer_digest.py) ---


def waiting_reply(comments: list[dict]) -> dict | None:
    """The latest comment, if it is from outside the team (so no maintainer has answered it yet)."""
    people = [c for c in comments if (c.get("user") or {}).get("type") != "Bot"]
    if not people or people[-1].get("author_association") in TEAM:
        return None
    return people[-1]


def last_assigned(events: list[dict]) -> str | None:
    stamps = [e["created_at"] for e in events if e.get("event") == "assigned"]
    return max(stamps) if stamps else None


def render(prs: list[dict], requests: list[dict], check_ins: list[dict], to: str) -> str:
    out = [f"@{to}, here is what's waiting in HuMeta. Our aim: reply within 3 days, review within a week.", ""]
    out.append(f"### Open pull requests ({len(prs)})")
    if prs:
        out += [
            f"- [ ] #{p['number']} {p['title']}, by `{p['author']}`, opened {ago(p['days'])}: {p['status']}"
            for p in prs
        ]
    else:
        out.append("None.")
    out += ["", f"### Waiting for a reply ({len(requests)})"]
    if requests:
        out += [
            f"- [ ] #{r['number']} {r['title']}: `{r['author']}` {'asked to work on it' if r['asks'] else 'commented'}"
            f" {ago(r['days'])}"
            for r in requests
        ]
    else:
        out.append("None.")
    out += ["", f"### Check in: assigned {CHECK_IN_DAYS}+ days ago ({len(check_ins)})"]
    if check_ins:
        out += [
            f"- [ ] #{c['number']} {c['title']}: `{', '.join(c['assignees'])}`, assigned {ago(c['days'])},"
            f" {'has an open pull request' if c['has_pr'] else 'no pull request yet'}"
            for c in check_ins
        ]
    else:
        out.append("None.")
    out += [
        "",
        "Templates and steps: the HuMeta contributor playbook. This issue closes when the next digest opens.",
    ]
    return "\n".join(out)


# --- gathering ---


def gather(repo: str, now: datetime):
    prs = []
    open_prs = api(f"/repos/{repo}/pulls?state=open&per_page=100")
    pr_text = " ".join(f"{p['title']} {p.get('body') or ''}" for p in open_prs)
    for p in sorted(open_prs, key=lambda p: p["created_at"]):
        if p.get("draft"):
            status = "draft"
        elif api(f"/repos/{repo}/pulls/{p['number']}/reviews?per_page=100"):
            status = "reviewed, check for replies"
        else:
            runs = api(f"/repos/{repo}/commits/{p['head']['sha']}/check-runs?per_page=1")["total_count"]
            status = "**not reviewed yet**" + ("" if runs else "; checks not run (may need **Approve and run**)")
        prs.append({"number": p["number"], "title": p["title"], "author": p["user"]["login"],
                    "days": days_since(p["created_at"], now), "status": status})

    requests, check_ins = [], []
    for i in api(f"/repos/{repo}/issues?state=open&per_page=100"):
        if "pull_request" in i or any(lb["name"] == LABEL for lb in i["labels"]):
            continue
        if i["assignees"]:
            stamp = last_assigned(api(f"/repos/{repo}/issues/{i['number']}/events?per_page=100"))
            if stamp and days_since(stamp, now) >= CHECK_IN_DAYS:
                logins = [a["login"] for a in i["assignees"]]
                check_ins.append({"number": i["number"], "title": i["title"], "assignees": logins,
                                  "days": days_since(stamp, now), "has_pr": f"#{i['number']}" in pr_text})
        elif i["comments"]:
            c = waiting_reply(api(f"/repos/{repo}/issues/{i['number']}/comments?per_page=100"))
            if c:
                requests.append({"number": i["number"], "title": i["title"], "author": c["user"]["login"],
                                 "days": days_since(c["created_at"], now), "asks": bool(ASKS_TO_WORK.search(c["body"]))})
    requests.sort(key=lambda r: -r["days"])
    check_ins.sort(key=lambda c: -c["days"])
    return prs, requests, check_ins


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="print the digest instead of posting it")
    args = ap.parse_args()
    repo, to = os.environ.get("GITHUB_REPOSITORY", "stemedplus/HuMeta"), os.environ.get("DIGEST_TO", "JLib271")
    now = datetime.now(timezone.utc)
    prs, requests, check_ins = gather(repo, now)
    body = render(prs, requests, check_ins, to)
    if args.dry_run:
        print(body)
        return 0
    old = api(f"/repos/{repo}/issues?state=open&labels={LABEL.replace(' ', '%20')}&per_page=100")
    for o in old:
        api(f"/repos/{repo}/issues/{o['number']}", "PATCH", {"state": "closed", "state_reason": "completed"})
    if not (prs or requests or check_ins):
        print("Nothing waiting; no digest posted.")
        return 0
    new = api(f"/repos/{repo}/issues", "POST",
              {"title": f"Maintainer digest, {now:%a %d %b %Y}", "body": body, "labels": [LABEL]})
    print("Posted", new["html_url"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
