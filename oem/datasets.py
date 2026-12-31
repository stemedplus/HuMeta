# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Datasets in the STEMEd+ Commons Library, and how a study connects to them.

Research data are deposited in the STEMEd+ Commons Library's Data collection, not in the portal. The HuMeta library catalogue website reads that
collection daily and publishes an index, ``data/datasets.json``, linking each
deposit to the instruments, constructs, and theories it used (built by
humeta-library's ``scripts/fetch_datasets.py``). This module:

* turns a study profile into the **HuMeta keywords** depositors add to their
  deposit (``humeta:instrument:<id>`` and so on), which is how deposits are
  linked even when their files are restricted; and
* reads the index and finds the datasets **related** to a study.

Nothing here imports Streamlit.
"""
from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, field

from oem.vocab import LIBRARY_SITE_URL

#: The STEMEd+ Commons Library's Data subcollection
DATA_COLLECTION = "stemedplus-data"
DATA_COLLECTION_URL = f"https://works.hcommons.org/collections/{DATA_COLLECTION}"
DATA_DEPOSIT_URL = f"https://works.hcommons.org/uploads/new?community={DATA_COLLECTION}"
#: The STEMEd+ Commons Library's Studies subcollection, where researchers register a study (its design) for a DOI
STUDIES_COLLECTION = "stemedplus-studies"
STUDIES_COLLECTION_URL = f"https://works.hcommons.org/collections/{STUDIES_COLLECTION}"
STUDIES_DEPOSIT_URL = f"https://works.hcommons.org/uploads/new?community={STUDIES_COLLECTION}"
#: How to join: one account for STEMEd+ Commons and its library
JOIN_URL = "https://support.hcommons.org/profiles/login-and-registration/"
#: STEMEd+ Commons' own sign-up page, and the Profile Helper that fills in a STEMEd+ profile from a CV
STEMEDPLUS_JOIN_URL = "https://stemedplus.org/join-stemed/"
PROFILE_HELPER_URL = "https://stemedplus.github.io/stemed-start-here/profile-helper/"
#: Publisher on STEMEd+ Commons Library DOIs (registered by Knowledge Commons, the platform STEMEd+ Commons runs
#: on), used when a registered study has none recorded
KC_PUBLISHER = "Knowledge Commons"
#: The index the HuMeta library catalogue website publishes
DATASET_INDEX_URL = LIBRARY_SITE_URL + "data/datasets.json"
#: Shown by Module 4 and in Module 7's START-HERE.md: how to restrict data and still keep the description public
RESTRICTED_DATA_TITLE = "Restricting your data? Keep the description public"
RESTRICTED_DATA_STEPS = (
    "The STEMEd+ Commons Library restricts all of a record's files together, so the description needs a public record of its own:",
    "Deposit the data in the STEMEd+ Data collection with its **files restricted**.",
    "Make a second, **public** deposit in the same collection, titled \u201cDocumentation for: <your dataset's title>\u201d, "
    "with the description files and no data: `README.md`, the data dictionary or `codebook.csv`, `ddi-codebook.xml`, and "
    "`humeta.json`. Give it the same HuMeta keywords.",
    "Link the two under **Related works**: in the documentation record, the data record's DOI as *Documents*; in the data "
    "record, the documentation's DOI as *Is documented by*.",
    "Your variables then appear in the HuMeta variable catalog, and researchers who want them are told to request access "
    "from you.",
)


def restricted_data_markdown() -> str:
    intro, *steps = RESTRICTED_DATA_STEPS
    return intro + "\n\n" + "\n".join(f"{n}. {step}" for n, step in enumerate(steps, 1))


#: Every described variable in the Data collection (metadata only; see oem/catalog.py)
VARIABLE_CATALOG_URL = LIBRARY_SITE_URL + "data/variables.json"
VARIABLES_PAGE_URL = LIBRARY_SITE_URL + "variables/"
DATASETS_PAGE_URL = LIBRARY_SITE_URL + "datasets/"

#: How much each kind of shared link counts when ranking related datasets
WEIGHTS = {"instruments": 3, "instrument_dois": 3, "constructs": 2, "frameworks": 2, "disciplines": 1, "education_levels": 1}
REASONS = {"instruments": "instrument", "instrument_dois": "published instrument (by DOI)", "constructs": "construct", "frameworks": "theory",
           "disciplines": "discipline", "education_levels": "education level"}


def study_links(record: dict | None) -> dict[str, list[str]]:
    """What a HuMeta study profile connects to: instruments, versions, constructs, theories, disciplines, levels."""
    record = record or {}
    study = record.get("study") or {}
    constructs = study.get("constructs") or []

    def unique(values):
        return list(dict.fromkeys(v for v in values if v))

    return {
        "instruments": unique(c.get("instrument_id") for c in constructs),
        # published instruments not in the Library: DOIs the record relates to as IsCollectedBy
        "instrument_dois": unique((r.get("identifier") or "").lower() for r in (record.get("resource") or {}).get("related") or []
                                  if r.get("identifier_type") == "DOI" and r.get("relation") == "IsCollectedBy"),
        "versions": unique(c.get("version_id") for c in constructs),
        "constructs": unique(c.get("construct_id") for c in constructs),
        "frameworks": unique((study.get("design") or {}).get("frameworks") or []),
        "disciplines": unique(study.get("discipline") or []),
        "education_levels": unique((record.get("education") or {}).get("education_levels") or []),
    }


def linking_keywords(record: dict | None) -> list[str]:
    """The HuMeta keywords to add to a deposit, e.g. ``humeta:instrument:gci``."""
    links = study_links(record)
    out = [f"humeta:instrument:{x}" for x in links["instruments"]]
    out += [f"humeta:instrument-doi:{x}" for x in links["instrument_dois"]]
    out += [f"humeta:version:{x}" for x in links["versions"]]
    out += [f"humeta:construct:{x}" for x in links["constructs"]]
    out += [f"humeta:framework:{x}" for x in links["frameworks"]]
    return out


def fetch_catalog(url: str = VARIABLE_CATALOG_URL, timeout: float = 20) -> dict:
    """The published variable catalog. Raises on a network or format problem."""
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "HuMeta-Portal"})
    with urllib.request.urlopen(req, timeout=timeout) as response:  # noqa: S310 (fixed https host)
        data = json.loads(response.read().decode("utf-8"))
    if data.get("format") != "humeta-variable-catalog":
        raise ValueError("not a HuMeta variable catalog")
    return data


def fetch_index(url: str = DATASET_INDEX_URL, timeout: float = 15) -> dict:
    """The published dataset index. Raises on a network or format problem."""
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "HuMeta-Portal"})
    with urllib.request.urlopen(req, timeout=timeout) as response:  # noqa: S310 (fixed https host)
        index = json.loads(response.read().decode("utf-8"))
    if index.get("format") != "humeta-dataset-index":
        raise ValueError("not a HuMeta dataset index")
    return index


@dataclass
class Match:
    dataset: dict
    score: int
    reasons: list[str] = field(default_factory=list)


def related(index: dict | None, record: dict | None, limit: int = 25) -> list[Match]:
    """Datasets sharing instruments, constructs, theories, disciplines, or education levels with a study, best first.

    A dataset that shares only a discipline or education level is left out: those alone are too broad.
    """
    mine = study_links(record)
    matches = []
    for ds in (index or {}).get("datasets") or []:
        score, reasons, specific = 0, [], False
        for kind, weight in WEIGHTS.items():
            shared = [x for x in mine[kind] if x in (ds.get(kind) or [])]
            if shared:
                score += weight * len(shared)
                reasons.append(f"{len(shared)} {REASONS[kind]}{'s' if len(shared) != 1 else ''}")
                specific = specific or kind in ("instruments", "instrument_dois", "constructs", "frameworks")
        if specific:
            matches.append(Match(ds, score, reasons))
    matches.sort(key=lambda m: (-m.score, (m.dataset.get("title") or "").lower()))
    return matches[:limit]


def dataset_page(dataset: dict) -> str:
    """The dataset's page on the HuMeta library catalogue website."""
    return f"{DATASETS_PAGE_URL}{dataset['id']}/"
