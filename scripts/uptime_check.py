# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Is the HuMeta Portal up? Checked every few hours by .github/workflows/uptime.yml.

Asks the portal's health address (Streamlit answers "ok" when the app is running). A failed check is tried again
after a pause, so a brief hiccup or an app waking up from sleep is not reported. If it still fails, an issue labeled
"portal down" is opened (or commented on) and the maintainer is mentioned, so GitHub emails them; when the portal
answers again, the issue is closed with a note. Uses only the workflow's own token: no stored secrets.

    python scripts/uptime_check.py             # check and print the result
    python scripts/uptime_check.py --report    # also open or close the issue (GITHUB_TOKEN, GITHUB_REPOSITORY)
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

PORTAL = os.environ.get("PORTAL_URL", "https://humeta.streamlit.app")
HEALTH_PATH = "/~/+/_stcore/health"
LABEL = "portal down"
TITLE = "The HuMeta Portal is not responding"
MARKER = "<!-- uptime-check -->"
TRIES, PAUSE = 3, 60  # three tries, a minute apart


def check_once(url: str, timeout: float = 30) -> tuple[bool, str]:
    """(up, what happened) for one request to the health address."""
    req = urllib.request.Request(url, headers={"User-Agent": "HuMeta-uptime-check"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (fixed https host)
            body = resp.read(200).decode("utf-8", errors="replace").strip()
            if resp.status == 200 and body.lower() == "ok":
                return True, "ok"
            return False, f"HTTP {resp.status}, answered {body[:60]!r} instead of 'ok'"
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except Exception as e:  # noqa: BLE001 - any failure to connect is a failed check
        return False, f"{type(e).__name__}: {e}"[:200]


def check(url: str = PORTAL + HEALTH_PATH, tries: int = TRIES, pause: float = PAUSE, once=check_once,
          sleep=time.sleep) -> tuple[bool, list[str]]:
    results = []
    for n in range(tries):
        up, what = once(url)
        results.append(what)
        if up:
            return True, results
        if n < tries - 1:
            sleep(pause)
    return False, results


# ---------------------------------------------------------------- the issue
def api(repo: str, token: str, path: str, method: str = "GET", body: dict | None = None):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}{path}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "HuMeta-uptime-check"})
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 (fixed https host)
        return json.load(r)


def report(up: bool, results: list[str], call, to: str, now: str) -> str:
    """Open, comment on or close the issue. ``call(path, method, body)`` talks to GitHub."""
    open_issues = [i for i in call(f"/issues?labels={LABEL.replace(' ', '%20')}&state=open", "GET", None)
                   if "pull_request" not in i and MARKER in (i.get("body") or "")]
    issue = open_issues[0] if open_issues else None
    tried = "; ".join(results)
    if up:
        if issue:
            call(f"/issues/{issue['number']}/comments", "POST", {"body": f"Back up: the portal answered at {now}."})
            call(f"/issues/{issue['number']}", "PATCH", {"state": "closed", "state_reason": "completed"})
            return f"up; closed #{issue['number']}"
        return "up"
    if issue:
        call(f"/issues/{issue['number']}/comments", "POST",
             {"body": f"Still not responding at {now} ({tried})."})
        return f"down; commented on #{issue['number']}"
    body = (f"{MARKER}\n@{to}: the HuMeta Portal ({PORTAL}) did not answer its health check at {now}, "
            f"after {len(results)} tries a minute apart.\n\nWhat happened: {tried}\n\n"
            "### What to check\n"
            "1. Open the portal. If Streamlit says the app is asleep, wake it; this issue closes at the next "
            "successful check.\n"
            "2. Otherwise, look at the app's logs in Streamlit Community Cloud (Manage app), and at the last change "
            "merged to `main`.\n"
            "3. If the hosting itself is down, the portal can run anywhere Docker runs; see the Dockerfile and "
            "SECURITY.md, \"Backups and continuity\".\n\n"
            "This issue is opened and closed by the uptime check (`.github/workflows/uptime.yml`).")
    try:
        call("/labels", "POST", {"name": LABEL, "color": "b60205"})
    except urllib.error.HTTPError as e:
        if e.code != 422:  # 422: the label exists
            raise
    created = call("/issues", "POST", {"title": TITLE, "body": body, "labels": [LABEL]})
    return f"down; opened #{created.get('number')}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--report", action="store_true", help="open or close the GitHub issue")
    args = ap.parse_args(argv)
    up, results = check()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if args.report:
        repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
        print(report(up, results, lambda path, method, body: api(repo, token, path, method, body),
                     os.environ.get("UPTIME_TO", "JLib271"), now))
    else:
        print(("up: " if up else "down: ") + "; ".join(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
