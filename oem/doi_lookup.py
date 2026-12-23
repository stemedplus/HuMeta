# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read a paper from its DOI: the record Crossref holds (title, authors and ORCID iDs, year, journal, abstract,
references) and, when the paper is open access, its text.

Crossref's public REST API is read once per DOI. The open-access copy comes from Unpaywall's API (when an email
address is configured, as Unpaywall asks) or from links Crossref lists; each address is fetched only if its site's
robots.txt allows it, and only if the file is a PDF. Nothing is stored.
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request
import urllib.robotparser

CROSSREF = "https://api.crossref.org/works/"
UNPAYWALL = "https://api.unpaywall.org/v2/"
AGENT = "HuMeta-Portal/1.0 (https://humeta.streamlit.app; mailto:{email})"
MAX_PDF = 25 * 1024 * 1024
# Words in the title of a work that a dataset draws on: an instrument, scale, or measure.
MEASURE_WORDS = re.compile(r"\b(scale|instrument|inventory|questionnaire|survey|measure|measuring|measurement|"
                           r"assessment|index|test|identity|protocol|rubric|coding)\b", re.I)


def clean_doi(text: str) -> str:
    text = (text or "").strip()
    text = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", text, flags=re.I)
    m = re.search(r"10\.\d{4,9}/\S+", text)
    return m.group(0).rstrip(".,;)") if m else ""


def _get(url: str, email: str = "", accept: str = "application/json", timeout: float = 20, limit: int = 5_000_000):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": AGENT.format(email=email or "none")})
    with urllib.request.urlopen(req, timeout=timeout) as response:  # noqa: S310 - https only, checked by callers
        return response.read(limit + 1), response.headers.get("Content-Type", "")


def crossref(doi: str, email: str = "", fetch=_get) -> dict:
    """The Crossref record for a DOI, as HuMeta uses it. Raises ValueError when the DOI isn't found."""
    doi = clean_doi(doi)
    if not doi:
        raise ValueError("That isn't a DOI (it starts with 10.).")
    url = CROSSREF + urllib.parse.quote(doi, safe="/") + (f"?mailto={urllib.parse.quote(email)}" if email else "")
    try:
        body, _ = fetch(url, email)
    except Exception as error:  # noqa: BLE001
        raise ValueError(f"Crossref doesn't know that DOI, or couldn't be reached ({type(error).__name__}).") from error
    return parse_crossref(json.loads(body)["message"], doi)


def _text(value) -> str:
    if isinstance(value, list):
        value = value[0] if value else ""
    return html.unescape(re.sub(r"<[^>]+>", " ", str(value or ""))).strip()


def parse_crossref(m: dict, doi: str = "") -> dict:
    authors = []
    for a in m.get("author") or []:
        orcid = re.sub(r"^https?://orcid\.org/", "", a.get("ORCID") or "")
        name = (f"{a['family']}, {a.get('given', '')}".strip(", ") if a.get("family") else a.get("name", ""))
        if name:
            authors.append({"name": name, "orcid": orcid})
    parts = ((m.get("published") or m.get("published-online") or m.get("published-print") or m.get("issued") or {})
             .get("date-parts") or [[None]])[0]
    refs = []
    for r in m.get("reference") or []:
        refs.append({"doi": (r.get("DOI") or "").strip(), "author": (r.get("author") or "").strip(),
                     "year": str(r.get("year") or "").strip()[:4],
                     "title": (r.get("article-title") or r.get("volume-title") or r.get("series-title") or "").strip(),
                     "unstructured": (r.get("unstructured") or "").strip()})
    licenses = [x.get("URL", "") for x in m.get("license") or []]
    links = [x.get("URL", "") for x in m.get("link") or []
             if "pdf" in (x.get("content-type") or "").lower() and x.get("URL", "").startswith("https://")]
    abstract = re.sub(r"\s+", " ", _text(re.sub(r"<jats:title>.*?</jats:title>", "", m.get("abstract") or ""))).strip()
    return {"doi": doi or m.get("DOI", ""), "title": re.sub(r"\s+", " ", _text(m.get("title"))),
            "authors": authors, "year": parts[0] if parts else None, "journal": _text(m.get("container-title")),
            "publisher": m.get("publisher", ""), "abstract": abstract, "subjects": m.get("subject") or [],
            "references": refs, "licenses": licenses, "pdf_links": links,
            "open_license": any(_is_cc(x) for x in licenses)}


def _is_cc(url: str) -> bool:
    """A Creative Commons license address: its host is creativecommons.org (not just containing the name)."""
    host = (urllib.parse.urlparse(str(url or "")).hostname or "").lower()
    return host == "creativecommons.org" or host.endswith(".creativecommons.org")


def citation(paper: dict) -> str:
    names = [a["name"].split(",")[0] for a in paper["authors"]]
    who = names[0] if len(names) == 1 else f"{names[0]} & {names[1]}" if len(names) == 2 else \
        f"{names[0]} et al." if names else ""
    return f"{who} ({paper['year']})" if paper.get("year") else who


def ref_label(ref: dict) -> str:
    who = ref["author"].split(",")[0].split(" ")[-1] if ref["author"] else ""
    title = ref["title"] or ref["unstructured"][:90]
    return " ".join(x for x in (f"{who} {ref['year']}".strip(), "·" if title else "", title) if x).strip(" ·")


def methods_text(text: str) -> str:
    """The methods section of a paper's text ('' if it can't be found)."""
    low = text or ""
    start = re.search(r"\n\s*(materials and methods|methods?|methodology|data collection|instruments?|measures)\s*\n",
                      low, re.I)
    if not start:
        return ""
    end = re.search(r"\n\s*(results|findings|discussion)\s*\n", low[start.end():], re.I)
    return low[start.end(): start.end() + end.start()] if end else low[start.end(): start.end() + 20000]


def source_references(paper: dict, text: str = "") -> list[dict]:
    """References the data probably draw on: those cited in the methods whose titles name a scale, instrument, or
    measure (or all cited there, if none do), when the paper's text is at hand; else those whose titles name one.
    Only references with a DOI."""
    refs = [r for r in paper.get("references", []) if r["doi"]]
    methods = methods_text(text)
    if methods:
        cited = []
        for r in refs:
            family = re.sub(r"[^\w' -]", "", r["author"].split(",")[0].split(" ")[-1]) if r["author"] else ""
            if family and r["year"] and re.search(rf"\b{re.escape(family)}\b[\s\S]{{0,60}}?\b{r['year']}\b", methods):
                cited.append(r)
        measures = [r for r in cited if MEASURE_WORDS.search(r["title"] or r["unstructured"])]
        if measures or cited:  # works cited in the methods that name a scale or measure, else all cited there
            return measures or cited
    return [r for r in refs if MEASURE_WORDS.search(r["title"] or r["unstructured"])]


def _robots_allow(url: str, fetch=_get) -> bool:
    parts = urllib.parse.urlsplit(url)
    robots = urllib.robotparser.RobotFileParser()
    try:
        body, _ = fetch(f"{parts.scheme}://{parts.netloc}/robots.txt", "", "text/plain", 10, 500_000)
        robots.parse(body.decode("utf-8", errors="replace").splitlines())
    except Exception:  # noqa: BLE001 - no robots.txt: allowed
        return True
    return robots.can_fetch("HuMeta-Portal", url)


def open_access_pdf(paper: dict, email: str = "", fetch=_get) -> tuple[bytes, str]:
    """The paper's open-access PDF and where it came from, or (b'', reason)."""
    candidates = []
    if email:
        try:
            body, _ = fetch(UNPAYWALL + urllib.parse.quote(paper["doi"], safe="/") + "?email=" +
                            urllib.parse.quote(email), email)
            u = json.loads(body)
            for loc in [u.get("best_oa_location") or {}] + (u.get("oa_locations") or []):
                if loc.get("url_for_pdf"):
                    candidates.append(loc["url_for_pdf"])
        except Exception:  # noqa: BLE001
            pass
    if paper.get("open_license"):
        candidates += paper.get("pdf_links", [])
    if not candidates:
        return b"", "no open-access copy was found"
    reason = "the open-access copy couldn't be read"
    for url in dict.fromkeys(candidates):
        if not url.startswith("https://"):
            continue
        if not _robots_allow(url, fetch):
            reason = "the site holding the open-access copy asks tools not to download it"
            continue
        try:
            body, kind = fetch(url, email, "application/pdf", 30, MAX_PDF)
        except Exception:  # noqa: BLE001
            continue
        if body[:5] == b"%PDF-" and len(body) <= MAX_PDF:
            return body, url
    return b"", reason
