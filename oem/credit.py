# SPDX-License-Identifier: AGPL-3.0-or-later
"""Credit for contributors: who to name on the HuMeta Contributors page, and how.

A contribution made in the portal (a recommendation, a correction, or feedback that leads to a fix)
can carry a credit: the name to show, an optional ORCID iD, and whether the person agreed to be
listed publicly. A recommendation keeps it in its JSON file (``"credit"``); feedback keeps it in the
GitHub issue as a hidden marker. The HuMeta library catalogue website reads both to build its Contributors page.
Nobody is listed without saying yes, and an unlisted credit keeps no name.
"""
from __future__ import annotations

import json
import re

MAX_NAME = 120
ORCID = re.compile(r"(\d{4})-?(\d{4})-?(\d{4})-?(\d{3}[\dX])$", re.IGNORECASE)
MARKER = re.compile(r"<!--\s*humeta-credit\s+(\{.*?\})\s*-->", re.DOTALL)

#: The HuMeta library catalogue website's Contributors page, where listed credits appear
CONTRIBUTORS_URL = "https://stemedplus.github.io/humeta-library/contributors/"
LISTING_NOTE = ("The Contributors page on the HuMeta library catalogue website is public: it shows your name, your ORCID iD "
                "if you give one, and what you contributed.")


def normalize_orcid(value: str) -> str:
    """An ORCID iD as 0000-0000-0000-000X, from a bare iD or an orcid.org link; '' if none was given."""
    text = (value or "").strip()
    text = re.sub(r"^(https?://)?(www\.)?orcid\.org/", "", text, flags=re.IGNORECASE).strip("/ ")
    m = ORCID.match(text)
    return "-".join(m.groups()).upper() if m else text


def orcid_is_valid(orcid: str) -> bool:
    """True for a well-formed ORCID iD whose last character is the right check digit (ISO 7064 11,2)."""
    m = ORCID.match(orcid or "")
    if not m:
        return False
    digits = "".join(m.groups()).upper()
    total = 0
    for ch in digits[:-1]:
        total = (total + int(ch)) * 2
    check = (12 - total % 11) % 11
    return digits[-1] == ("X" if check == 10 else str(check))


def credit_record(name: str, orcid: str = "", listed: bool = True) -> dict:
    """The credit to keep with a contribution. Unlisted keeps no name or iD."""
    if not listed:
        return {"listed": False}
    out = {"listed": True, "name": re.sub(r"\s+", " ", name or "").strip()[:MAX_NAME]}
    iid = normalize_orcid(orcid)
    if iid:
        out["orcid"] = iid
    return out


def credit_problems(credit: dict) -> list[str]:
    if not credit.get("listed"):
        return []
    issues = []
    if not credit.get("name"):
        issues.append("Give the name to show on the Contributors page, or untick the box to stay unlisted.")
    if credit.get("orcid") and not orcid_is_valid(credit["orcid"]):
        issues.append("That ORCID iD doesn't look right. It has the form 0000-0002-1825-0097.")
    return issues


def credit_line(credit: dict) -> str:
    """One line for a pull request or issue: who to credit, and the hidden marker the website reads."""
    if not credit.get("listed") or not credit.get("name"):
        return "**Credit:** the contributor asked not to be listed."
    who = credit["name"] + (f" (https://orcid.org/{credit['orcid']})" if credit.get("orcid") else "")
    data = json.dumps({k: credit[k] for k in ("name", "orcid") if credit.get(k)}, ensure_ascii=False)
    return f"**Credit:** list {who} on the Contributors page.\n<!-- humeta-credit {data} -->"


def parse_marker(text: str) -> dict | None:
    """The credit in an issue or pull request body, or None if there is none (or it can't be read)."""
    m = MARKER.search(text or "")
    if not m:
        return None
    try:
        data = json.loads(m.group(1))
    except ValueError:
        return None
    if not isinstance(data, dict) or not str(data.get("name", "")).strip():
        return None
    credit = credit_record(str(data["name"]), str(data.get("orcid", "")), True)
    return credit if not credit_problems(credit) else None
