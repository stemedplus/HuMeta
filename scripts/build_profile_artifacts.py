#!/usr/bin/env python3
# Copyright (C) 2026 Julie C. Libarkin
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generate the HuMeta profile's derived files from its two sources.

Sources (edit these):   standard/humeta/profile.json, vocabularies.json,
                        library/constructs.json
Generated (don't edit): schema/humeta-record.schema.json, elements.md,
                        crosswalks/datacite-4.7.csv, crosswalks/eric.csv,
                        crosswalks/alignments.csv, crosswalks/ddi.csv,
                        crosswalks/<file> for each standard with a "crosswalk" entry,
                        examples/*.datacite.json, examples/*.datacite.xml

The profile's source of truth is its own repository, https://github.com/stemedplus/humeta-profile;
standard/humeta/ here is a copy of a released version (see scripts/update_profile.py). To regenerate
the derived files in a checkout of humeta-profile, pass --profile-dir.

Usage:
    python scripts/build_profile_artifacts.py                               # write files in standard/humeta/
    python scripts/build_profile_artifacts.py --check                       # fail if any are out of date (CI)
    python scripts/build_profile_artifacts.py --profile-dir ../humeta-profile [--check]
"""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from oem import profile  # noqa: E402
from oem.library import Library  # noqa: E402

BASE = ROOT / "standard" / "humeta"


def csv_text(rows: list[list[str]]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerows(rows)
    return buffer.getvalue()


def build(base: Path = BASE) -> dict[Path, str]:
    p = profile.load(str(base))
    lib = Library.load()
    verified = p.verified_eric()
    files: dict[Path, str] = {}

    files[base / "schema" / "humeta-record.schema.json"] = json.dumps(profile.json_schema(p), indent=2, ensure_ascii=False) + "\n"

    rows = [["element", "module", "label", "obligation", "cardinality", "vocabulary", "datacite_4_7"]]
    for e in p.definition["elements"]:
        rows.append([e["id"], e["module"], e["label"], e["obligation"], e["cardinality"], e.get("vocabulary", ""), e["datacite"]])
    files[base / "crosswalks" / "datacite-4.7.csv"] = csv_text(rows)

    standards = p.definition["standards"]
    rows = [["element", "module", "label", "standard", "standard_name", "term", "match", "status", "note", "standard_url"]]
    for e in p.definition["elements"]:
        for a in e.get("alignments", []):
            std = standards[a["standard"]]
            rows.append([e["id"], e["module"], e["label"], std["short"], std["name"], a["term"], a["match"],
                         a.get("status", ""), a.get("note", ""), std["url"]])
    files[base / "crosswalks" / "alignments.csv"] = csv_text(rows)

    # A standard with a "crosswalk" entry gets its own two-way file: every HuMeta element, with its match in that
    # standard or "none", then the standard's own terms that no HuMeta element matches.
    for std_id, std in standards.items():
        crosswalk = std.get("crosswalk")
        if not crosswalk:
            continue
        rows = [["element", "module", "label", "obligation", "term", "match", "status", "note"]]
        for e in p.definition["elements"]:
            matches = [a for a in e.get("alignments", []) if a["standard"] == std_id]
            for a in matches or [{"term": "", "match": "none"}]:
                rows.append([e["id"], e["module"], e["label"], e["obligation"], a["term"], a["match"],
                             a.get("status", ""), a.get("note", "")])
        for t in crosswalk.get("unmatched", []):
            rows.append(["", "", "", "", t["term"], "none", "", t.get("note", "")])
        files[base / "crosswalks" / crosswalk["file"]] = csv_text(rows)

    rows = [["vocabulary", "term_id", "term_label", "ddi_vocabulary", "ddi_code", "ddi_match", "oecd_fos", "isced", "rights_statement"]]
    for vocab_id, vocab in p.vocabularies.items():
        for t in vocab["terms"]:
            ddi = t.get("ddi") or {}
            if ddi or t.get("fos") or t.get("isced") or t.get("rs"):
                rows.append([vocab_id, t["id"], t["label"], ddi.get("cv", ""), ddi.get("code", ""), ddi.get("match", ""),
                             t.get("fos", ""), t.get("isced", ""), t.get("rs", "")])
    files[base / "crosswalks" / "ddi.csv"] = csv_text(rows)

    rows = [["vocabulary", "term_id", "term_label", "eric_descriptor", "eric_status"]]
    for c in lib.constructs.values():
        for d in c.get("eric", []):
            rows.append(["construct", c["id"], c["label"], d, "verified" if d in verified else "unverified"])
    for vocab_id, vocab in p.vocabularies.items():
        for t in vocab["terms"]:
            for d in t.get("eric", []):
                rows.append([vocab_id, t["id"], t["label"], d, "verified" if d in verified else "unverified"])
    files[base / "crosswalks" / "eric.csv"] = csv_text(rows)

    lines = [
        f"# {p.definition['title']}: elements and vocabularies",
        "",
        f"*{p.definition['full_title']}*",
        "",
        f"Version {p.version} ({p.definition['status']}). Generated from `profile.json` and "
        "`vocabularies.json` by `scripts/build_profile_artifacts.py`; do not edit by hand.",
        "",
        "Obligations: " + "; ".join(f"**{k}** = {v}" for k, v in p.definition["obligations"].items()),
        "",
        "Alignments: each element lists the standards it corresponds to. No mark = exact match; "
        "**≈** = close match; **~** = related. `HuMeta` = defined by this profile, with no equivalent in a "
        "general-purpose standard. "
        f"*{profile.SEEKING_INPUT_BADGE}* = {p.definition['alignment_status']['seeking_input'].lower()} "
        "Full list, with notes, in [`crosswalks/alignments.csv`](crosswalks/alignments.csv).",
        "",
        "Standards: " + "; ".join(f"[{s['short']}]({s['url']}) = {s['name']}" for s in p.definition["standards"].values()),
        "",
        "Modules: the **core** applies to every record; a field module (such as **Education**) applies only "
        "when a record includes it, and its mandatory elements are mandatory only then.",
        "",
    ]
    for module_id, module in p.definition["modules"].items():
        lines += [f"## {'Core elements' if module_id == 'core' else module['label'] + ' module'}", "",
                  module["definition"], "",
                  "| Element | Obligation | Cardinality | Definition | Aligned with | DataCite 4.7 mapping |",
                  "|---|---|---|---|---|---|"]
        for e in p.definition["elements"]:
            if e["module"] != module_id:
                continue
            definition = e["definition"] + (f" *{e['condition']}*" if e.get("condition") else "")
            vocab = f" Vocabulary: [{e['vocabulary']}](#{e['vocabulary']})." if e.get("vocabulary") else ""
            lines.append(f"| <a id=\"{e['id']}\"></a>`{e['id']}` | {e['obligation']} | {e['cardinality']} | {definition}{vocab} | "
                     f"{profile.alignment_badges(e['id'], p).replace('` `', '`, `')} | {e['datacite']} |")
        lines.append("")
    lines += ["## Rules", "", "| Rule | Severity | Requirement |", "|---|---|---|"]
    for r in p.definition["rules"]:
        lines.append(f"| {r['id']} | {r['severity']} | {r['message']} |")
    lines += ["", "## Vocabularies", ""]
    for vocab_id, vocab in p.vocabularies.items():
        lines += [f"### <a id=\"{vocab_id}\"></a>{vocab['label']} (`{vocab_id}`)", "", vocab["definition"], "",
                  "| Code | Label | ERIC descriptors |", "|---|---|---|"]
        for t in vocab["terms"]:
            eric = ", ".join(d + ("" if d in verified else " (unverified)") for d in t.get("eric", []))
            lines.append(f"| `{t['id']}` | {t['label']} | {eric} |")
        lines.append("")
    lines += ["### <a id=\"constructs\"></a>Constructs", "",
              "Defined in the HuMeta Instrument Library's [`constructs.json`](https://github.com/stemedplus/humeta-library/blob/main/constructs.json).", "",
              "| Code | Label | Definition | ERIC descriptors |", "|---|---|---|---|"]
    for c in lib.constructs.values():
        eric = ", ".join(d + ("" if d in verified else " (unverified)") for d in c.get("eric", []))
        lines.append(f"| `{c['id']}` | {c['label']} | {c['definition']} | {eric} |")
    files[base / "elements.md"] = "\n".join(lines) + "\n"

    for example in sorted((base / "examples").glob("*.json")):
        if example.name.endswith(".datacite.json"):
            continue
        record = json.loads(example.read_text(encoding="utf-8"))
        stem = example.name[: -len(".json")]
        files[example.with_name(f"{stem}.datacite.json")] = json.dumps(profile.to_datacite_json(record, lib, p), indent=2, ensure_ascii=False) + "\n"
        if (record["resource"].get("identifier") or {}).get("type") == "DOI":
            files[example.with_name(f"{stem}.datacite.xml")] = profile.to_datacite_xml(record, lib, p) + "\n"
    return files


def main() -> int:
    check = "--check" in sys.argv
    base = BASE
    if "--profile-dir" in sys.argv:
        base = Path(sys.argv[sys.argv.index("--profile-dir") + 1]).resolve()
    stale = []
    for path, content in build(base).items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current != content:
            stale.append(path.relative_to(base))
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
    if check and stale:
        print("Out of date (run python scripts/build_profile_artifacts.py):")
        for p in stale:
            print(f"  - {p}")
        return 1
    print(("All profile artifacts up to date." if check else f"Wrote {len(stale)} file(s).") if not (check and stale) else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
