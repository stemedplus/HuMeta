# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contribute an instrument to the HuMeta library catalogue: the survey, protocol, or coding scheme a study used.

Module 7 already knows the instrument's structure from the researcher's review: its groups (questions, scales, code
groups), the wording, the response options, and which groups come from published instruments. This module turns that
into one Library suggestion, for maintainers to review:

* **Sections the team wrote** are contributed with their wording, licensed CC BY 4.0 by the contributor.
* **Sections from a published instrument** are recorded as links to it (which instrument, which items), never with
  its wording, so studies that used the same published instrument are linked through it. A published instrument not
  yet in the Library is named, so maintainers can add it.
* **Adapted sections** carry their adapted wording and the instrument they came from, for maintainers to check.

The suggestion includes a draft Library record (``instruments/<id>.json``) and item file, shaped by the Library's
schemas, with every unknown listed under ``review.needs_check``. Instrument types are the HuMeta profile's data
collection methods, the list Module 1 uses.

Only metadata and the team's own wording are sent: no data, and not the uploaded file itself (the researcher
deposits that in the HuMeta Instrument Library collection, which gives it a DOI).
"""

from __future__ import annotations

import re
import time

from oem import naming
from oem.library import Library

LICENSE = "CC BY 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
INSTRUMENT_COLLECTION_URL = "https://works.hcommons.org/collections/humetainstrumentlibrary/"
OWNERSHIP = {
    "own": "Our team wrote these",
    "published": "From a published instrument",
    "adapted": "Adapted from a published instrument",
}
#: Module 1's data collection methods -> the Library's instrument_type
METHOD_TO_TYPE = {
    "survey": "self_report_scale", "assessment": "concept_inventory", "interview": "interview_protocol",
    "focus_group": "interview_protocol", "observation": "observation_protocol", "ethnography": "observation_protocol",
    "artifacts": "rubric", "visual_methods": "rubric", "practice_based": "performance_task",
}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")


def _norm(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


# ------------------------------------------------------------------ linking published items by their wording
def match_library_items(rows: list[dict], lib: Library) -> dict[str, tuple[str, int]]:
    """Columns whose wording is an item of a Library instrument: original header -> (instrument id, item number).

    Only instruments whose item text the Library holds can be matched this way (others link by name or by the
    researcher's choice). The wording must match exactly, ignoring case and punctuation."""
    stems: dict[str, tuple[str, int]] = {}
    for (iid, _version), record in lib.item_files.items():
        for item in record.get("items") or []:
            key = _norm(item.get("stem"))
            number = re.sub(r"\D", "", str(item.get("number") or ""))
            if len(key.split()) >= 4 and number:
                stems.setdefault(key, (iid, int(number)))
    out = {}
    for r in rows:
        text = re.sub(r"\s*\[[^\]]*\]$", "", r.get("item_text") or "")  # drop a checklist option suffix
        hit = stems.get(_norm(text))
        if hit and r.get("include", True):
            out[r["original"]] = hit
    return out


def instrument_for_group(members: list[dict], matches: dict[str, tuple[str, int]]) -> str | None:
    """The Library instrument most of a group's matched columns belong to (at least two columns, or all of them)."""
    found = [matches[m["original"]][0] for m in members if m["original"] in matches]
    if not found:
        return None
    best = max(set(found), key=found.count)
    return best if found.count(best) >= min(2, len(members)) else None


# ------------------------------------------------------------------ the contribution
def sections(rows: list[dict], study: dict) -> list[dict]:
    """The instrument's sections, from the reviewed groups: name, question, columns, wording, response format."""
    out: dict[str, dict] = {}
    for r in rows:
        g = r.get("construct") or ""
        if not r.get("include") or not g or g == "Standard variable":
            continue
        sec = out.setdefault(g, {"group": g, "question": r.get("group_question", ""), "kind": r.get("kind"),
                                 "measure_kind": r.get("measure_kind", ""),
                                 "scale": r.get("scale", ""), "columns": [], "linked_instrument":
                                 (study.get("shared_instruments") or {}).get(g),
                                 "linked_doi": ((study.get("instrument_dois") or {}).get(g) or {}),
                                 "construct_id":
                                 (study.get("shared_constructs") or {}).get(g)})
        sec["columns"].append({"original": r["original"], "name": r["name"], "label": r["label"],
                               "text": r.get("item_text", ""), "item_number": (study.get("item_numbers") or {})
                               .get(r["original"]), "source": r.get("source", "")})
    return list(out.values())


def default_ownership(sec: dict) -> str:
    return "published" if sec.get("linked_instrument") or (sec.get("linked_doi") or {}).get("doi") or \
        any(c["source"] for c in sec["columns"]) else "own"


def privacy_flags(texts: list[str]) -> list[str]:
    """Emails and phone numbers in wording that would become public."""
    flags = []
    for t in texts:
        for m in EMAIL.findall(t or "") + [m.group(0) for m in PHONE.finditer(t or "")]:
            if m not in flags:
                flags.append(m)
    return flags


def _prefix(name: str, acronym: str, lib: Library) -> str:
    base = re.sub(r"[^a-z0-9]", "", (acronym or "").lower()) or "".join(w[0] for w in re.findall(r"[A-Za-z]+", name)).lower()
    base = (base if base[:1].isalpha() else "i" + base)[:8] or "inst"
    taken = {i.get("variable_prefix") for i in lib.instruments.values()}
    out, n = base, 2
    while out in taken or len(out) < 2:
        out, n = f"{base}{n}"[:10], n + 1
    return out


def _response(sec: dict) -> tuple[str, str]:
    """(Library item response_type, version response_format type) for a section."""
    if sec.get("measure_kind") == "Code":
        return "observation_code", "interval_coding" if sec["kind"] == "binary" else "mixed"
    if sec.get("measure_kind") == "Rubric criterion":
        return "single_response", "rating_scale"
    if sec["kind"] == "binary":
        return "multiple_response", "multiple_response"
    if sec["kind"] == "likert":
        return "likert", "likert"
    if sec["kind"] == "text":
        return "open_response", "open_response"
    return "single_response", "multiple_choice"


def contribution(rows: list[dict], study: dict, info: dict, ownership: dict[str, dict], lib: Library) -> dict:
    """The Library suggestion for an instrument.

    ``info``: name, acronym, method (Module 1 data collection method), description, participants, language.
    ``ownership``: group -> {"owner": own|published|adapted, "instrument_id", "instrument_name", "dois" (or "doi")}.
    A section can come from (or adapt) several published instruments, so it can carry several DOIs."""
    secs = sections(rows, study)
    name = (info.get("name") or "").strip()
    iid = naming.slugify(name, 60).replace("_", "-") or "instrument"
    prefix = _prefix(name, info.get("acronym", ""), lib)
    version = f"{iid}-v1"
    own_items, published, needs, adapted = [], [], [], []
    dimensions = []
    number = 0
    for sec in secs:
        o = ownership.get(sec["group"]) or {"owner": default_ownership(sec)}
        owner = o.get("owner", "own")
        dois = list(dict.fromkeys(d for d in (o.get("dois") or ([o["doi"]] if o.get("doi") else [])
                                              or ([sec["linked_doi"]["doi"]] if sec["linked_doi"].get("doi") else []))
                                  if d))
        if owner == "published":
            linked = o.get("instrument_id") or sec.get("linked_instrument")
            published.append({"section": sec["group"], "instrument_id": linked if linked in lib.instruments else None,
                              "instrument_name": (lib.instruments.get(linked) or {}).get("name") or o.get("instrument_name")
                              or sec["linked_doi"].get("name") or next((c["source"] for c in sec["columns"] if c["source"]), ""),
                              "doi": dois[0] if dois else "", "dois": dois, "columns": len(sec["columns"]),
                              "item_numbers": [c["item_number"] for c in sec["columns"] if c["item_number"]]})
            if not (linked in lib.instruments):
                needs.append(f"Section '{sec['group']}' is from a published instrument not in the Library "
                             f"({published[-1]['instrument_name'] or 'name not given'}): add it, then link this record.")
            continue
        dim_id = naming.slugify(sec["group"], 40).replace("_", "-") or f"section-{len(dimensions) + 1}"
        dimensions.append({"dimension_id": dim_id, "name": sec["group"], "basis": "design_category",
                           "construct_ids": [sec["construct_id"]] if sec.get("construct_id") else []})
        rtype, _ = _response(sec)
        extra = {"derived_from_instrument": o.get("instrument_id") or o.get("instrument_name")
                 or ", ".join(f"doi:{d}" for d in dois) or ""} if owner == "adapted" else {}
        if owner == "adapted":
            adapted.append({"section": sec["group"], "instrument_id": o.get("instrument_id") or None,
                            "instrument_name": o.get("instrument_name") or "", "dois": dois})
        if sec["kind"] == "binary" and sec.get("measure_kind") != "Code":  # a checklist: one question, its options
            number += 1
            own_items.append({"item_id": f"{prefix}-q{number:02d}", "number": str(number), "response_type": rtype,
                              "stem": sec["question"] or sec["group"],
                              "options": [{"label": c["label"]} for c in sec["columns"]],
                              "dimension_ids": [dim_id], **({"notes": f"Adapted from {extra['derived_from_instrument']}"}
                                                            if extra else {})})
        else:
            for c in sec["columns"]:
                number += 1
                own_items.append({"item_id": f"{prefix}-q{number:02d}", "number": str(number), "response_type": rtype,
                                  "stem": c["text"] or c["label"], "dimension_ids": [dim_id],
                                  **({"notes": f"Adapted from {extra['derived_from_instrument']}"} if extra else {})})
        if owner == "adapted":
            origin = (extra["derived_from_instrument"] or "a published instrument") + (
                f" ({', '.join(dois)})" if dois and not extra["derived_from_instrument"].startswith("doi:") else "")
            needs.append(f"Section '{sec['group']}' is adapted from {origin}: check that the original's license "
                         "allows sharing the adapted wording.")
    for item in own_items:  # the item schema has no notes: keep adaptation notes in the review list instead
        note = item.pop("notes", None)
        if note and note not in needs:
            needs.append(f"Item {item['number']}: {note}.")
    constructs = sorted({s["construct_id"] for s in secs if s.get("construct_id")})
    if not constructs:
        needs.append("No section is linked to a Library construct: the governance committee decides its constructs.")
    method = info.get("method") or "survey"
    creators = study.get("creators") or []
    citation = (f"{'; '.join(c['name'] for c in creators) or 'Unknown'} ({study.get('year') or 'n.d.'}). "
                f"{name} [Instrument]. Used in: {study.get('title', '').strip()}.")
    doi = study.get("dataset_doi") or next(iter(study.get("paper_dois") or []), "")
    flags = privacy_flags([i.get("stem", "") for i in own_items] + [o["label"] for i in own_items for o in i.get("options", [])])
    needs += ["Confirm settings, disciplines, and education levels.",
              "Deposit the instrument file in the HuMeta Instrument Library collection and add it under commons_records."]
    draft = {
        "id": iid, "name": name, **({"acronym": info["acronym"]} if info.get("acronym") else {}),
        "developers": [{"name": c["name"], **({"orcid": c["orcid"]} if c.get("orcid") else {})} for c in creators] or
                      [{"name": "To confirm"}],
        "variable_prefix": prefix, "instrument_type": METHOD_TO_TYPE.get(method, "other"),
        "data_collection_method": method,
        "participants": info.get("participants") or study.get("participant_roles") or ["students"],
        "description": (info.get("description") or "").strip() or f"{name}, as used in {study.get('title', '')}.",
        "construct_ids": constructs, "construct_mapping": {"status": "provisional"},
        "disciplines": ["discipline_general"], "settings": ["to_confirm"],
        "original_citation": {"text": citation, **({"doi": doi} if doi else {})},
        "access": {"access_type": "open_download", "item_text_shareable": bool(own_items),
                   **({"item_text_basis": {"basis": "open_license", "license": LICENSE, "evidence":
                       f"Contributor licensed the team-written items {LICENSE} ({LICENSE_URL}) through the HuMeta "
                       f"Portal on {time.strftime('%Y-%m-%d', time.gmtime())}."}} if own_items else {}),
                   "terms_summary": f"Team-written items are {LICENSE}. Items from published instruments are linked, "
                                    "not copied; their own terms apply."},
        "versions": [{"version_id": version, "label": f"Version used in {study.get('title', 'the study')}"[:120],
                      "language": info.get("language") or "en", "year": study.get("year"),
                      "item_count": len(own_items) or None,
                      "response_format": {"type": "mixed" if len({_response(s)[1] for s in secs}) > 1
                                          else (_response(secs[0])[1] if secs else "mixed")},
                      "scoring": {"method": "other", "notes": "To confirm."}}],
        "dimensions": dimensions,
        "related_instrument_ids": sorted({p["instrument_id"] for p in published if p["instrument_id"]}),
        "review": {"status": "community_submitted", "needs_check": needs},
        "info_sources": [f"https://doi.org/{doi}"] if doi else ["https://stemedplus.github.io/humeta-library/"],
    }
    items = {"instrument_id": iid, "version_id": version, "source": "Contributed through the HuMeta Portal, Module 7",
             "items": own_items}
    return {"recommendation": "instrument_contribution", "format_version": 1,
            "submitted_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "name": name, "data_collection_method": method, "license": LICENSE if own_items else "",
            "dataset_doi": study.get("dataset_doi", ""), "paper_dois": study.get("paper_dois", []),
            "published_instruments": published, "adapted_from": adapted, "privacy_flags": flags,
            "draft_instrument": draft, "draft_items": items if own_items else None}


def contribution_problems(rec: dict) -> list[str]:
    issues = []
    if len(rec["name"]) < 3:
        issues.append("Give the instrument a name.")
    if not rec["draft_items"] and not rec["published_instruments"]:
        issues.append("Nothing to add: no sections are included.")
    if rec["privacy_flags"]:
        issues.append("The wording contains contact details (" + ", ".join(rec["privacy_flags"][:3]) + "). Remove them "
                      "in Step 4 before contributing.")
    return issues
