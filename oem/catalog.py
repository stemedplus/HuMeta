# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The HuMeta variable catalog: every described variable in the STEMEd+ Data collection, and data request lists.

The catalog holds **metadata only**: no data. The HuMeta library catalogue website builds it every day from the public
deposits in the STEMEd+ Commons Library's Data collection (``scripts/fetch_datasets.py`` there reads each deposit's
public ``data-dictionary.csv`` or ``codebook.csv`` and its ``humeta.json``), and publishes it as
``data/variables.json``. The Library's *Find variables* page and Module 6 of the HuMeta Portal read it.

A researcher picks the variables they want (say, every sense-of-belonging item, plus age) and gets a **data request
list**: which datasets to get, where (open download, or request from the authors), which columns to take from each
under their original names, how to cite each, and where the studies are not directly comparable (different
instruments, different response scales).

Where the data are restricted, the depositor can still put the metadata files (README, data dictionary, DDI codebook,
humeta.json) in a separate public record that links to the data record; the catalog then lists the variables and
says the data are available on request. Knowledge Commons restricts all of a record's files together, which is why
the metadata need their own record.
"""

from __future__ import annotations

import csv
import io
import re

from oem.library import Library

FORMAT = "humeta-variable-catalog"
#: Metadata files the catalog reads from a deposit, best first
DICTIONARY_FILE = re.compile(r"(^|[._ -])data[-_ ]dictionary\.csv$", re.I)
CODEBOOK_FILE = re.compile(r"(^|[._ -])codebook\.csv$", re.I)
#: Files that describe the data rather than hold it
METADATA_FILE = re.compile(r"(readme(\.\w+)?|data[-_ ]dictionary\.csv|codebook\.(csv|json)|ddi[-_ ]codebook\.xml|"
                           r"datacite\.(json|xml)|humeta\.json|variable[-_ ]plan\.json|crosswalk\.csv|start[-_ ]here\.md|"
                           r"[^/]*\.pdf)$", re.I)
MAX_VARIABLES = 3000  # per dataset
MAX_TEXT = 400

ACCESS = {
    "open": "Open: download from the record",
    "request": "Restricted: request access from the authors on the record's page",
    "unknown": "See the record: the data file isn't in this record or a linked one",
}


def is_metadata_file(name: str) -> bool:
    return bool(METADATA_FILE.search(name or ""))


def metadata_file(files: list[str]) -> str | None:
    """The file to read variables from: a data dictionary, else a HuMeta codebook."""
    return (next((f for f in files if DICTIONARY_FILE.search(f)), None)
            or next((f for f in files if CODEBOOK_FILE.search(f)), None))


def _clip(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()[:MAX_TEXT]


def read_metadata_csv(text: str) -> list[dict]:
    """Rows of a data dictionary (Module 7) or HuMeta codebook (Module 2), in one shape.

    Keys: column, variable, label, metadata_code, construct, construct_ids, instrument_id, type, values, item_wording, sensitivity,
    standard. Unknown columns are ignored; a file that is neither gives []."""
    reader = csv.DictReader(io.StringIO((text or "").lstrip("﻿")))
    fields = {f.strip().lower() for f in reader.fieldnames or []}
    out = []
    if "humeta_variable" in fields:  # data dictionary
        for r in reader:
            r = {k.strip().lower(): v for k, v in r.items() if k}
            out.append({"column": _clip(r.get("original_header") or r.get("humeta_variable")),
                        "variable": _clip(r.get("humeta_variable")), "label": _clip(r.get("label")),
                        "metadata_code": _clip(r.get("metadata_code")),
                        "construct": _clip(r.get("construct")), "construct_ids": [], "instrument_id": "",
                        "type": _clip(r.get("type")), "values": _clip(r.get("values")),
                        "item_wording": _clip(r.get("item_wording") or r.get("question_text")),
                        "instrument_name": _clip(r.get("instrument")),
                        "instrument_doi": _clip(r.get("instrument_doi")).lower(),
                        "sensitivity": _clip(r.get("sensitivity")), "standard": ""})
    elif {"name", "construct_ids"} <= fields:  # HuMeta codebook
        for r in reader:
            r = {k.strip().lower(): v for k, v in r.items() if k}
            out.append({"column": _clip(r.get("name")), "variable": _clip(r.get("name")), "label": _clip(r.get("label")),
                        "metadata_code": _clip(r.get("metadata_code")),
                        "construct": "", "construct_ids": [c for c in re.split(r"[;|, ]+", r.get("construct_ids") or "") if c],
                        "instrument_id": _clip(r.get("instrument_id")), "type": _clip(r.get("data_type")),
                        "values": _clip(r.get("values")), "item_wording": _clip(r.get("question")),
                        "sensitivity": _clip(r.get("sensitivity")), "standard": _clip(r.get("standard_variable"))})
    return [r for r in out if r["variable"]][:MAX_VARIABLES]


# ------------------------------------------------------------------ building the catalog
def _access(ds: dict, by_doi: dict[str, dict]) -> tuple[str, dict]:
    """(access, the dataset record that holds the data) for a deposit whose metadata the catalog read."""
    if any(not is_metadata_file(f) for f in ds.get("files") or []):
        return ("open" if ds.get("files_public") else "request"), ds
    for doi in ds.get("related") or []:
        other = by_doi.get(str(doi).lower())
        if other and other.get("id") != ds.get("id"):
            return ("open" if other.get("files_public") else "request"), other
    return "unknown", ds


def build_catalog(index: dict, lib: Library) -> dict:
    """The catalog from the Library website's dataset index (entries with ``variables`` read by fetch_datasets)."""
    entries = index.get("datasets") or []
    by_doi = {str(d.get("doi") or "").lower(): d for d in entries if d.get("doi")}
    doi_to_library = library_dois(lib)
    datasets, variables = {}, []
    for ds in entries:
        rows = ds.get("variables") or []
        if not rows:
            continue
        access, holder = _access(ds, by_doi)
        constructs = ds.get("humeta_constructs") or []
        by_label = {(c.get("label") or "").strip().lower(): c for c in constructs if c.get("label")}
        datasets[ds["id"]] = {
            "title": ds.get("title") or ds["id"], "doi": ds.get("doi") or "", "url": ds.get("url") or "",
            "creators": ds.get("creators") or [], "date": ds.get("date") or "", "licenses": ds.get("licenses") or [],
            "access": access, "data_url": holder.get("url") or ds.get("url") or "", "data_doi": holder.get("doi") or "",
            "data_files": [f for f in holder.get("files") or [] if not is_metadata_file(f)],
            "metadata_file": ds.get("metadata_file") or "", "sample_size": ds.get("sample_size"),
            "consent_for_sharing": ds.get("consent_for_sharing") or "", "fields": ds.get("fields") or [],
            "education_levels": ds.get("education_levels") or [],
        }
        for r in rows:
            link = by_label.get((r.get("construct") or "").strip().lower(), {})
            cid = link.get("construct_id") or next((c for c in r.get("construct_ids") or [] if c in lib.constructs), "")
            iid = r.get("instrument_id") or link.get("instrument_id") or ""
            if iid and iid not in lib.instruments:
                iid = ""
            idoi = "" if iid else (r.get("instrument_doi") or link.get("instrument_doi") or "").lower()
            if idoi and idoi in doi_to_library:  # added to the Library since: link to it
                iid, idoi = doi_to_library[idoi], ""
            construct = r.get("construct") or (lib.constructs[cid]["label"] if cid else "") or next(
                (c.split(".", 1)[-1].replace("_", " ") for c in r.get("construct_ids") or []), "")
            standard = r.get("standard") or (r["variable"] if r["variable"] in lib.standard_variables else "")
            if not standard and r["variable"].startswith("race_eth_"):
                standard = "race_eth"
            # Item wording is shown for a researcher's own items, or a Library instrument whose license allows it
            wording = r.get("item_wording", "") if (not iid or lib.item_text_allowed(iid)) else ""
            variables.append({
                "dataset": ds["id"], "column": r["column"], "variable": r["variable"], "label": r["label"],
                "metadata_code": r.get("metadata_code", ""),
                "instrument_doi": idoi,
                "instrument_name": (r.get("instrument_name") or link.get("instrument_name", "")) if idoi else "",
                "construct": construct if construct != "Standard variable" else "", "construct_id": cid,
                "instrument_id": iid, "standard": standard, "type": r.get("type", ""), "values": r.get("values", ""),
                "item_wording": wording, "sensitivity": r.get("sensitivity", ""),
            })
    return {"format": FORMAT, "fetched": index.get("fetched"), "datasets": datasets, "variables": variables}


def library_dois(lib: Library) -> dict[str, str]:
    """DOI of each Library instrument's original publication -> its id, so a study that linked a published
    instrument by DOI is linked to the Library record once the instrument is added."""
    out = {}
    for iid, inst in lib.instruments.items():
        doi = ((inst.get("original_citation") or {}).get("doi") or "").lower()
        if doi:
            out.setdefault(doi, iid)
    return out


def instrument_key(v: dict) -> str:
    """The instrument a variable came from: a Library id, or 'doi:<doi>' for a published one not in the Library."""
    return v.get("instrument_id") or (f"doi:{v['instrument_doi']}" if v.get("instrument_doi") else "")


def variable_key(v: dict) -> str:
    return f"{v['dataset']}::{v['variable']}"


def search(catalog: dict, *, text: str = "", construct_id: str = "", instrument_id: str = "",
           standard: bool | None = None) -> list[dict]:
    """Variables matching every filter given."""
    words = [w for w in (text or "").lower().split() if w]
    out = []
    for v in catalog.get("variables") or []:
        if construct_id and v["construct_id"] != construct_id:
            continue
        if instrument_id and instrument_key(v) != instrument_id:
            continue
        if standard is not None and bool(v["standard"]) != standard:
            continue
        hay = " ".join([v["variable"], v["label"], v["construct"], v["item_wording"], v["column"]]).lower()
        if all(w in hay for w in words):
            out.append(v)
    return out


# ------------------------------------------------------------------ the data request list
def comparability(selected: list[dict], lib: Library | None = None) -> list[str]:
    """Where the chosen variables from different datasets are not directly comparable."""
    notes = []
    groups: dict[str, list[dict]] = {}
    for v in selected:
        key = v["construct_id"] or v["standard"] or (v["construct"] or "").lower()
        if key:
            groups.setdefault(key, []).append(v)
    for key, vs in groups.items():
        datasets = {v["dataset"] for v in vs}
        if len(datasets) < 2:
            continue
        name = (lib.constructs[key]["label"] if lib and key in lib.constructs else vs[0]["construct"] or key)
        instruments = {v["dataset"]: (lib.instruments[v["instrument_id"]].get("name", v["instrument_id"])
                                      if lib and v["instrument_id"] in lib.instruments else v["instrument_id"])
                       or (f"{v.get('instrument_name') or 'published instrument'} (doi:{v['instrument_doi']})"
                           if v.get("instrument_doi") else "") or "own items" for v in vs}
        if len(set(instruments.values())) > 1:
            notes.append(f"{name}: measured with different instruments ({', '.join(sorted(set(instruments.values())))}). "
                         "Scores are not on the same scale: compare within instrument, standardize, or model the "
                         "instrument as a factor.")
        scales = {v["dataset"]: _points(v["values"]) for v in vs if _points(v["values"])}
        if len(set(scales.values())) > 1:
            notes.append(f"{name}: response scales differ ({', '.join(sorted({f'{n} points' for n in scales.values()}))}). "
                         "Check the values in each data dictionary before combining.")
    return notes


def _points(values: str) -> int:
    return len([p for p in re.split(r";\s*", values or "") if "=" in p])


def request_list(catalog: dict, keys: list[str], lib: Library | None = None) -> dict:
    """What to get, from where, for the chosen variables (keys from :func:`variable_key`)."""
    wanted = set(keys)
    chosen = [v for v in catalog.get("variables") or [] if variable_key(v) in wanted]
    per: dict[str, list[dict]] = {}
    for v in chosen:
        per.setdefault(v["dataset"], []).append(v)
    datasets = []
    for did, vs in per.items():
        d = catalog["datasets"][did]
        datasets.append({"id": did, **d, "access_note": ACCESS[d["access"]],
                         "citation": citation(d), "columns": [{"column": v["column"], "variable": v["variable"],
                                                               "label": v["label"]} for v in vs]})
    datasets.sort(key=lambda d: ({"open": 0, "request": 1, "unknown": 2}[d["access"]], d["title"].lower()))
    return {"variables": len(chosen), "datasets": datasets, "comparability": comparability(chosen, lib)}


def citation(d: dict) -> str:
    authors = "; ".join(d.get("creators") or []) or "Unknown authors"
    year = (d.get("date") or "")[:4]
    doi = d.get("data_doi") or d.get("doi")
    return f"{authors} ({year or 'n.d.'}). {d['title']} [Data set]. STEMEd+ Commons Library." + (
        f" https://doi.org/{doi}" if doi else f" {d.get('url', '')}")


def request_csv(req: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["dataset", "doi", "access", "where_to_get_it", "data_files", "column_in_file", "humeta_variable", "label",
                "license", "cite_as"])
    for d in req["datasets"]:
        for c in d["columns"]:
            w.writerow([d["title"], d["data_doi"] or d["doi"], d["access_note"], d["data_url"], "; ".join(d["data_files"]),
                        c["column"], c["variable"], c["label"], "; ".join(d["licenses"]), d["citation"]])
    return out.getvalue()


def _r_string(text: str) -> str:
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def request_r_script(req: dict) -> str:
    """An R script that reads each downloaded file, keeps the chosen columns under their HuMeta names, and stacks them."""
    lines = ["# HuMeta data request: read each downloaded file, keep the chosen columns, and stack them.",
             "# 1. Download each data file into this folder (open files: from the record; restricted: after the",
             "#    authors grant access). 2. Set each file name below. 3. Run.", "",
             "library(dplyr)", "library(readr)  # use readxl::read_excel() for .xlsx files", "", "parts <- list()"]
    for d in req["datasets"]:
        file = d["data_files"][0] if d["data_files"] else "DATA-FILE.csv"
        mapping = ", ".join(f"{c['variable']} = {_r_string(c['column'])}" for c in d["columns"])
        lines += ["", f"# {d['title']} ({d['access_note']})", f"# Cite: {d['citation']}",
                  f"x <- read_csv({_r_string(file)}, col_types = cols(.default = 'c'))",
                  f"parts[[{_r_string(d['data_doi'] or d['doi'] or d['id'])}]] <- x |> select(any_of(c({mapping})))"]
    lines += ["", "combined <- bind_rows(parts, .id = 'dataset')",
              "# Columns are read as text: convert types after checking each data dictionary.",
              "write_csv(combined, 'humeta-combined.csv')"]
    if req["comparability"]:
        lines += ["", "# Before analyzing, note:"] + [f"# - {n}" for n in req["comparability"]]
    return "\n".join(lines) + "\n"


def request_markdown(req: dict) -> str:
    """The request list as instructions to read."""
    lines = [f"# Your HuMeta data request: {req['variables']} variables from {len(req['datasets'])} datasets", ""]
    if req["comparability"]:
        lines += ["## Before you combine", ""] + [f"* {n}" for n in req["comparability"]] + [""]
    lines += ["## Datasets to get", ""]
    for n, d in enumerate(req["datasets"], 1):
        lines += [f"### {n}. {d['title']}", "", f"* **Access:** {d['access_note']}.",
                  f"* **Where:** {d['data_url']}" + (f" (file: {', '.join(d['data_files'])})" if d["data_files"] else ""),
                  f"* **License:** {'; '.join(d['licenses']) or 'see the record'}",
                  f"* **Cite:** {d['citation']}", "* **Columns:** " + "; ".join(
                      f"`{c['column']}` → `{c['variable']}`" for c in d["columns"]), ""]
    lines += ["Use each dataset only as its license and the participants' consent allow. The HuMeta variable "
              "catalog holds descriptions only; the data stay in the STEMEd+ Commons Library."]
    return "\n".join(lines) + "\n"
