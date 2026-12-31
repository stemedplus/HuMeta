import csv
import importlib.util
import io
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_profile_artifacts", ROOT / "scripts" / "build_profile_artifacts.py")
build_profile_artifacts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_profile_artifacts)


def test_a_standard_with_a_crosswalk_entry_gets_a_two_way_file(tmp_path):
    base = tmp_path / "humeta"
    shutil.copytree(ROOT / "standard" / "humeta", base)
    definition = json.loads((base / "profile.json").read_text(encoding="utf-8"))
    definition["standards"]["demo"] = {"short": "Demo", "name": "Demo schema", "url": "https://example.org/",
                                       "crosswalk": {"file": "demo.csv",
                                                     "unmatched": [{"term": "Study Number", "note": "Set by the archive."}]}}
    first = definition["elements"][0]
    first["alignments"].append({"standard": "demo", "term": "Title", "match": "exact"})
    (base / "profile.json").write_text(json.dumps(definition, indent=2), encoding="utf-8")

    files = build_profile_artifacts.build(base)
    rows = list(csv.DictReader(io.StringIO(files[base / "crosswalks" / "demo.csv"])))
    assert rows[0]["element"] == first["id"] and rows[0]["term"] == "Title" and rows[0]["match"] == "exact"
    assert len([r for r in rows if r["element"]]) == len(definition["elements"])
    assert rows[1]["match"] == "none" and rows[1]["term"] == ""
    assert rows[-1] == {"element": "", "module": "", "label": "", "obligation": "", "term": "Study Number",
                        "match": "none", "status": "", "note": "Set by the archive."}


def test_only_standards_with_a_crosswalk_entry_get_a_file():
    files = build_profile_artifacts.build()
    names = {path.name for path in files if path.parent.name == "crosswalks"}
    assert names == {"datacite-4.7.csv", "alignments.csv", "ddi.csv", "eric.csv", "icpsr.csv"}


def test_icpsr_crosswalk_lists_both_directions():
    files = build_profile_artifacts.build()
    rows = list(csv.DictReader(io.StringIO(next(v for k, v in files.items() if k.name == "icpsr.csv"))))
    assert {"element": "resource.title", "term": "Title", "match": "exact"}.items() <= rows[0].items()
    assert any(r["element"] == "study.design.frameworks" and r["match"] == "none" for r in rows)
    assert any(r["element"] == "" and r["term"] == "Study Number" for r in rows)
